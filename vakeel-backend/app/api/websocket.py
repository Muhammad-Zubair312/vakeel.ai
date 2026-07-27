"""WS /ws/research/{session_id} — real-time streaming of agent reasoning.

Auth is via a `token` query param (a WebSocket handshake can't carry a
custom Authorization header from a browser client) rather than the usual
OAuth2PasswordBearer flow — decoded manually here with the same JWT claims
auth.py issues.

Message types sent to the client:
- {type: "status", message: "..."}
- {type: "tool_call", tool: "search_bia_decisions", args: {...}}
- {type: "reasoning", step: 1, text: "..."}
- {type: "stream", token: "Under AC21..."}       (answer chunks)
- {type: "citations", data: [...]}
- {type: "circuit_split", data: {...}}
- {type: "complete", result: {...ResearchResponse-shaped dict...}}
- {type: "error", message: "..."}

One connection can carry multiple queries in the same session: after a
"complete"/"error", the socket keeps listening for the next
`{"query": "...", "visa_category": "..."}` message until the client
disconnects.
"""

import json
import logging
import time
import uuid
from typing import Optional, Tuple

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.guardrails import AgentGuardrailError
from app.agents.runtime import run_research_agent
from app.api.research_common import mark_completed, mark_failed, sanitize_query, to_research_response
from app.config import Settings, get_settings
from app.dependencies import get_langfuse_safe
from app.models.database import Firm, QueryStatus, ResearchQuery, SubscriptionTier, User, get_db

logger = logging.getLogger("vakeel.api.websocket")

router = APIRouter(tags=["websocket"])


async def _authenticate(token: str, db: AsyncSession, settings: Settings) -> Optional[Tuple[User, Firm]]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            logger.warning("websocket.auth_rejected", extra={"reason": "no_sub_claim"})
            return None
        user_uuid = uuid.UUID(user_id)
    except JWTError as exc:
        # Covers expired tokens too — jose raises ExpiredSignatureError (a
        # JWTError subclass) once `exp` has passed, which given
        # ACCESS_TOKEN_EXPIRE_MINUTES=15 is an easy way for a token grabbed
        # earlier in a browser session to go stale by the time you retest.
        logger.warning("websocket.auth_rejected", extra={"reason": "jwt_error", "detail": str(exc)})
        return None
    except ValueError as exc:
        logger.warning("websocket.auth_rejected", extra={"reason": "bad_sub_uuid", "detail": str(exc)})
        return None

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        logger.warning("websocket.auth_rejected", extra={"reason": "user_missing_or_inactive", "user_id": user_id})
        return None

    firm_result = await db.execute(select(Firm).where(Firm.id == user.firm_id))
    firm = firm_result.scalar_one_or_none()
    if firm is None:
        logger.warning("websocket.auth_rejected", extra={"reason": "firm_missing", "user_id": user_id})
        return None

    return user, firm


def _monthly_limit(firm: Firm, settings: Settings) -> int:
    if firm.subscription_tier in (SubscriptionTier.FIRM, SubscriptionTier.ENTERPRISE):
        return settings.QUERIES_PER_MONTH_FIRM
    return settings.QUERIES_PER_MONTH_SOLO


@router.websocket("/ws/research/{session_id}")
async def research_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    auth = await _authenticate(token, db, settings)
    if auth is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user, firm = auth

    await websocket.accept()
    langfuse_client = get_langfuse_safe()

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                message = json.loads(raw)
                query_text = sanitize_query(str(message.get("query", "")))
                visa_category = message.get("visa_category")
            except (json.JSONDecodeError, AttributeError):
                await websocket.send_json({"type": "error", "message": 'Expected JSON: {"query": "..."}'})
                continue

            if len(query_text) < 3:
                await websocket.send_json({"type": "error", "message": "Query must be at least 3 characters"})
                continue

            if firm.queries_this_month >= _monthly_limit(firm, settings):
                await websocket.send_json({"type": "error", "message": "Monthly query limit reached"})
                continue

            await _run_one_query(
                websocket, db, user, firm, session_id, query_text, visa_category, settings, langfuse_client,
                embeddings=getattr(websocket.app.state, "embeddings", None),
            )

    except WebSocketDisconnect:
        logger.info("websocket.disconnected", extra={"session_id": session_id, "user_id": str(user.id)})


async def _run_one_query(
    websocket: WebSocket,
    db: AsyncSession,
    user: User,
    firm: Firm,
    session_id: str,
    query_text: str,
    visa_category: Optional[str],
    settings: Settings,
    langfuse_client,
    embeddings=None,
) -> None:
    query_row = ResearchQuery(
        firm_id=firm.id,
        user_id=user.id,
        query_text=query_text,
        visa_category=visa_category,
        status=QueryStatus.PLANNING,
    )
    db.add(query_row)
    await db.commit()
    await db.refresh(query_row)

    async def event_sink(event: dict) -> None:
        await websocket.send_json(event)

    start = time.monotonic()
    try:
        final_state = await run_research_agent(
            query=query_text,
            firm_id=str(firm.id),
            user_id=str(user.id),
            session_id=session_id,
            visa_category=visa_category,
            neo4j_driver=websocket.app.state.neo4j_driver,
            chroma_client=websocket.app.state.chroma_client,
            langfuse_client=langfuse_client,
            settings=settings,
            event_sink=event_sink,
            embeddings=embeddings,
        )
    except AgentGuardrailError as exc:
        await mark_failed(db, query_row, str(exc))
        await websocket.send_json({"type": "error", "message": str(exc)})
        return
    except Exception:  # noqa: BLE001 — never let one bad query kill the socket
        logger.exception("websocket.agent_failed", extra={"query_id": str(query_row.id)})
        await mark_failed(db, query_row, "internal error")
        await websocket.send_json({"type": "error", "message": "Research agent failed"})
        return

    latency_ms = int((time.monotonic() - start) * 1000)
    await mark_completed(db, query_row, firm, final_state, session_id, latency_ms)

    response = to_research_response(query_row)
    await websocket.send_json({"type": "complete", "result": response.model_dump(mode="json")})
