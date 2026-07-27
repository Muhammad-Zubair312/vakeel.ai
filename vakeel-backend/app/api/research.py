"""POST /research, GET /research/{id}, GET /research/{id}/graph.

The Planner/Retriever/Validator agent (Section 3) runs synchronously within
the request — bounded by AGENT_TIMEOUT_SECONDS via the guardrails, so this
is a long-but-bounded HTTP call. For a live-progress UX, see
app/api/websocket.py, which streams the same run's intermediate events.
"""

import logging
import time
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.guardrails import AgentGuardrailError, TimeBudgetExceeded
from app.agents.runtime import run_research_agent
from app.api.research_common import mark_completed, mark_failed, sanitize_query, to_research_response
from app.config import Settings, get_settings
from app.dependencies import check_query_limit, get_current_firm, get_current_user, get_langfuse_safe
from app.graph.context_graph import ContextGraphManager
from app.llm.cache import ResearchCache
from app.models.database import Firm, QueryStatus, ResearchQuery, User, get_db
from app.models.request import ResearchRequest
from app.models.response import ContextGraphResponse, GraphEdgeResponse, GraphNodeResponse, ResearchResponse

logger = logging.getLogger("vakeel.api.research")

router = APIRouter(prefix="/research", tags=["research"])


async def _load_query_or_404(db: AsyncSession, query_id: str, firm_id: uuid.UUID) -> ResearchQuery:
    try:
        query_uuid = uuid.UUID(query_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research query not found") from exc

    result = await db.execute(
        select(ResearchQuery).where(ResearchQuery.id == query_uuid, ResearchQuery.firm_id == firm_id)
    )
    query_row = result.scalar_one_or_none()
    if query_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research query not found")
    return query_row


@router.post("/", response_model=ResearchResponse, status_code=status.HTTP_201_CREATED)
async def create_research(
    payload: ResearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    firm: Firm = Depends(get_current_firm),
    _: None = Depends(check_query_limit),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    langfuse_client: Optional[Any] = Depends(get_langfuse_safe),
) -> ResearchResponse:
    """
    1. Sanitize input (SafetyMiddleware already ran a prompt-injection check
       ahead of this — see app/middleware/safety.py; this is defense in depth).
    2. Check the research cache — return the cached response on a hit.
    3. Save the query to the DB with status=planning.
    4. Run the agent.
    5. Save the result to the DB.
    6. Update the cache.
    7. Return the result.
    """
    query_text = sanitize_query(payload.query)
    session_id = payload.session_id or str(uuid.uuid4())

    cache = ResearchCache(request.app.state.redis_client, settings)
    cached = await cache.get(firm_id=str(firm.id), query=query_text, visa_category=payload.visa_category)
    if cached is not None:
        return ResearchResponse.model_validate(cached)

    query_row = ResearchQuery(
        firm_id=firm.id,
        user_id=current_user.id,
        query_text=query_text,
        visa_category=payload.visa_category,
        status=QueryStatus.PLANNING,
    )
    db.add(query_row)
    await db.commit()
    await db.refresh(query_row)

    start = time.monotonic()

    try:
        final_state = await run_research_agent(
            query=query_text,
            firm_id=str(firm.id),
            user_id=str(current_user.id),
            session_id=session_id,
            visa_category=payload.visa_category,
            neo4j_driver=request.app.state.neo4j_driver,
            chroma_client=request.app.state.chroma_client,
            langfuse_client=langfuse_client,
            settings=settings,
            embeddings=getattr(request.app.state, "embeddings", None),
        )
    except AgentGuardrailError as exc:
        await mark_failed(db, query_row, str(exc))
        code = (
            status.HTTP_504_GATEWAY_TIMEOUT
            if isinstance(exc, TimeBudgetExceeded)
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        raise HTTPException(status_code=code, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — surface as a clean 500, never leak internals
        logger.exception("research.agent_failed", extra={"query_id": str(query_row.id)})
        await mark_failed(db, query_row, "internal error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Research agent failed"
        ) from exc

    latency_ms = int((time.monotonic() - start) * 1000)
    await mark_completed(db, query_row, firm, final_state, session_id, latency_ms)

    response = to_research_response(query_row)
    await cache.set(firm_id=str(firm.id), query=query_text, visa_category=payload.visa_category, payload=response)
    return response


@router.get("/{query_id}", response_model=ResearchResponse)
async def get_research(
    query_id: str,
    current_user: User = Depends(get_current_user),
    firm: Firm = Depends(get_current_firm),
    db: AsyncSession = Depends(get_db),
) -> ResearchResponse:
    query_row = await _load_query_or_404(db, query_id, firm.id)
    return to_research_response(query_row)


@router.get("/{query_id}/graph", response_model=ContextGraphResponse)
async def get_context_graph(
    query_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    firm: Firm = Depends(get_current_firm),
    db: AsyncSession = Depends(get_db),
) -> ContextGraphResponse:
    query_row = await _load_query_or_404(db, query_id, firm.id)
    session_id = (query_row.result_json or {}).get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No context graph available for this query"
        )

    context_graph = ContextGraphManager(request.app.state.neo4j_driver, firm_id=str(firm.id), session_id=session_id)
    graph_data = await context_graph.export_graph_for_viz()

    return ContextGraphResponse(
        nodes=[GraphNodeResponse(**n) for n in graph_data["nodes"]],
        edges=[GraphEdgeResponse(**e) for e in graph_data["edges"]],
    )
