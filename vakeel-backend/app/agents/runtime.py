"""Wires the LangGraph agent (Section 3) to the live Neo4j/ChromaDB/
embeddings/Langfuse connections held on app.state, so the API layer
(Section 4) doesn't duplicate this setup in every endpoint.

The compiled graph is built once per process and reused — it holds no
request-scoped state (see orchestrator.py's docstring); only the
`configurable` dict passed at invoke time is request-scoped.
"""

import uuid
from typing import Any, Awaitable, Callable, Dict, Optional

from app.agents.orchestrator import build_agent_graph
from app.agents.state import AgentState, new_agent_state
from app.agents.tools import build_tools
from app.config import Settings, get_settings
from app.graph.context_graph import ContextGraphManager

KB_FIRM_ID = "global"
KB_SESSION_ID = "knowledge_base"
CHROMA_COLLECTION_NAME = "immigration_legal_corpus"
_EMBEDDING_MODEL = "all-MiniLM-L6-v2"

EventSink = Callable[[Dict[str, Any]], Awaitable[None]]

_compiled_graph = None


def get_compiled_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_agent_graph()
    return _compiled_graph


async def run_research_agent(
    *,
    query: str,
    firm_id: str,
    user_id: str,
    session_id: str,
    visa_category: Optional[str],
    neo4j_driver: Any,
    chroma_client: Any,
    langfuse_client: Optional[Any] = None,
    settings: Optional[Settings] = None,
    event_sink: Optional[EventSink] = None,
    embeddings: Optional[Any] = None,
) -> AgentState:
    """Run one research query through Planner -> Retriever -> Validator.

    If `event_sink` is given, it's awaited with an event dict after every
    node completes (see _emit_node_events) — the WebSocket endpoint uses
    this to stream progress; the plain POST endpoint omits it and just gets
    the final state back from a single ainvoke().

    `embeddings` defaults to the real Google embedding client (must match
    the corpus embedding space from Section 2's ingestion — see
    app/agents/tools.py's module docstring for why that's Google and not
    DeepSeek). Overridable so callers (tests, or a future embedding-provider
    swap) aren't stuck constructing a real API client.
    """
    settings = settings or get_settings()

    context_graph = ContextGraphManager(neo4j_driver, firm_id=firm_id, session_id=session_id)
    kb_graph = ContextGraphManager(neo4j_driver, firm_id=KB_FIRM_ID, session_id=KB_SESSION_ID)
    await context_graph.initialize_session(query)

    if embeddings is None:
        from app.ingestion.embeddings import OnnxEmbeddings

        embeddings = OnnxEmbeddings()

    collection = await chroma_client.get_or_create_collection(CHROMA_COLLECTION_NAME)

    tools = build_tools(
        context_graph=context_graph, kb_graph=kb_graph, chroma_collection=collection, embeddings=embeddings
    )

    initial_state = new_agent_state(
        query=query,
        firm_id=firm_id,
        user_id=user_id,
        session_id=session_id,
        langfuse_trace_id=str(uuid.uuid4()),
        visa_category=visa_category,
    )

    graph = get_compiled_graph()
    config = {
        "configurable": {
            "thread_id": session_id,
            "context_graph": context_graph,
            "kb_graph": kb_graph,
            "tools": tools,
            "langfuse_client": langfuse_client,
            "embeddings": embeddings,
        }
    }

    if event_sink is None:
        return await graph.ainvoke(initial_state, config=config)

    return await _run_streaming(graph, initial_state, config, event_sink)


async def _run_streaming(graph, initial_state: AgentState, config: dict, event_sink: EventSink) -> AgentState:
    final_state: Dict[str, Any] = dict(initial_state)
    emitted_tool_calls = 0

    async for update in graph.astream(initial_state, config=config, stream_mode="updates"):
        for node_name, partial_state in update.items():
            final_state.update(partial_state)
            emitted_tool_calls = await _emit_node_events(node_name, partial_state, emitted_tool_calls, event_sink)

    return final_state  # type: ignore[return-value]


async def _emit_node_events(
    node_name: str, partial_state: Dict[str, Any], emitted_tool_calls: int, event_sink: EventSink
) -> int:
    if node_name == "planner":
        await event_sink({
            "type": "status",
            "message": f"Classified as {partial_state.get('query_type', 'general')} — planning research...",
        })
        # Out-of-scope early exit: the planner wrote final_answer directly,
        # the graph will route to END without running retriever/validator,
        # so we must stream the answer here.
        final_answer = partial_state.get("final_answer")
        if final_answer:
            await event_sink({"type": "clear_stream"})
            for chunk in _chunk_words(final_answer):
                await event_sink({"type": "stream", "token": chunk})

    elif node_name == "retriever":
        await event_sink({"type": "status", "message": "Searching legal sources..."})

        all_calls = partial_state.get("tool_calls", [])
        for call in all_calls[emitted_tool_calls:]:
            await event_sink({"type": "tool_call", "tool": call["tool"], "args": call["args"]})
        emitted_tool_calls = len(all_calls)

        circuit_split = partial_state.get("circuit_split")
        if circuit_split and circuit_split.get("split_exists"):
            await event_sink({"type": "circuit_split", "data": circuit_split})

    elif node_name == "validator":
        await event_sink({"type": "status", "message": "Drafting answer..."})
        final_answer = partial_state.get("final_answer")
        if final_answer:
            await event_sink({"type": "clear_stream"})
            # call_llm() is non-streaming (see llm_client.py), so this
            # chunks the completed answer into word groups to give the
            # client a token-stream-like experience rather than one giant
            # payload. True incremental token streaming would need a
            # streaming variant of call_llm — a reasonable future upgrade,
            # not implemented here to avoid reopening Section 3.
            for chunk in _chunk_words(final_answer):
                await event_sink({"type": "stream", "token": chunk})
        if partial_state.get("citations"):
            await event_sink({"type": "citations", "data": partial_state["citations"]})

    for step in partial_state.get("reasoning_chain", [])[-1:]:
        await event_sink({"type": "reasoning", "step": step["step"], "text": step["finding"]})

    return emitted_tool_calls


def _chunk_words(text: str, words_per_chunk: int = 6):
    words = text.split(" ")
    for i in range(0, len(words), words_per_chunk):
        chunk = " ".join(words[i : i + words_per_chunk])
        yield chunk + (" " if i + words_per_chunk < len(words) else "")
