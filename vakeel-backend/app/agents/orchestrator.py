"""LangGraph state machine wiring Planner -> Retriever -> Validator, with a
conditional loop back to Retriever when the Validator isn't confident enough.

`build_agent_graph()` returns a compiled graph that is reusable across
requests — it holds no request-scoped state itself. Everything specific to
one request (the session's live ContextGraphManager, the shared
knowledge-base graph, the built tool list, the Chroma collection, the
embeddings client, the Langfuse client) is request-scoped and gets threaded
through via LangGraph's `config` argument at invoke time, not baked into the
graph:

    graph = build_agent_graph()
    result = await graph.ainvoke(
        initial_state,
        config={
            "configurable": {
                "thread_id": session_id,  # required by the MemorySaver checkpointer
                "context_graph": context_graph,   # ContextGraphManager(firm_id, session_id)
                "kb_graph": kb_graph,             # ContextGraphManager("global", "knowledge_base")
                "tools": build_tools(context_graph=..., kb_graph=..., chroma_collection=..., embeddings=...),
                "langfuse_client": langfuse_client,  # optional
            }
        },
    )

See app/agents/state.py for why these live objects are kept out of
AgentState itself (state is checkpointed data; these are live connections).
"""

from app.agents.planner import planner_node
from app.agents.retriever import retriever_node
from app.agents.state import AgentState
from app.agents.validator import validator_node
from app.config import get_settings


def should_retrieve_more(state: AgentState) -> str:
    """Route back to the Retriever if confidence is low and there's loop
    budget left; otherwise finish. Guardrails.check_loop_budget() (called at
    the top of planner_node/retriever_node) is what actually enforces the
    hard ceiling — this just decides whether it's worth looping again."""
    settings = get_settings()
    if state["confidence"] < 0.6 and state["loop_count"] < settings.AGENT_LOOP_BUDGET:
        return "retrieve_more"
    return "finalize"


def build_agent_graph():
    # Imported lazily so a langgraph version without MemorySaver at this
    # import path (it moved package once already upstream) doesn't break
    # importing this module before it's actually needed.
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, StateGraph

    workflow = StateGraph(AgentState)

    workflow.add_node("planner", planner_node)
    workflow.add_node("retriever", retriever_node)
    workflow.add_node("validator", validator_node)

    workflow.set_entry_point("planner")
    workflow.add_edge("planner", "retriever")
    workflow.add_edge("retriever", "validator")

    workflow.add_conditional_edges(
        "validator", should_retrieve_more, {"retrieve_more": "retriever", "finalize": END}
    )

    return workflow.compile(checkpointer=MemorySaver())
