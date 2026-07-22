"""Reusable fixture `call_llm` builders for tests that exercise the agent
without a real DEEPSEEK_API_KEY. Patch onto the *module* that imported
call_llm (e.g. `app.agents.planner.call_llm = fixture`), not
`app.agents.llm_client.call_llm` — Python binds the name at import time, so
patching the source module doesn't affect names already imported elsewhere.
"""

import json
from typing import Any, Callable, Dict, List, Optional


def make_fixture_call_llm(
    planner_response: Optional[Dict[str, Any]] = None,
    validator_response: Optional[Dict[str, Any]] = None,
    validator_sequence: Optional[List[Dict[str, Any]]] = None,
) -> Callable:
    """Build an async call_llm(...) replacement.

    - planner_response: dict returned (as JSON) whenever `system_prompt`
      identifies a planner call (contains "query planner").
    - validator_response: dict returned for validator calls (contains
      "drafting a final answer"). Ignored if validator_sequence is given.
    - validator_sequence: dicts popped in order on successive validator
      calls — for testing a retrieve_more loop where confidence is
      deliberately low on the first pass and higher on the second.
    """
    planner_response = planner_response or {
        "query_type": "general",
        "sub_tasks": ["General immigration research"],
        "model_tier": "deepseek-chat",
        "estimated_hops": 1,
    }
    validator_response = validator_response or {
        "answer": "Fixture answer.",
        "citations": [],
        "confidence": 0.5,
        "caveats": [],
    }
    sequence = list(validator_sequence) if validator_sequence else None

    async def fixture_call_llm(
        prompt: str,
        model_tier: str,
        system_prompt: Optional[str] = None,
        response_format: Optional[Dict[str, Any]] = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
        settings: Any = None,
    ) -> Dict[str, Any]:
        if system_prompt and "query planner" in system_prompt:
            content = json.dumps(planner_response)
            return {"content": content, "input_tokens": 150, "output_tokens": 40, "model": "deepseek-chat"}

        if system_prompt and "drafting a final answer" in system_prompt:
            payload = sequence.pop(0) if sequence else validator_response
            content = json.dumps(payload)
            return {"content": content, "input_tokens": 700, "output_tokens": 150, "model": model_tier}

        raise AssertionError(f"fixture_call_llm: unrecognized system_prompt {system_prompt!r}")

    return fixture_call_llm
