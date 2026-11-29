"""LangGraph strategy, exercised end to end with a fake LangChain chat model (no network)."""

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("langgraph")

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

from agent_eval_lab.agents import SYSTEM_PROMPT, langgraph_attempt  # noqa: E402
from agent_eval_lab.runner import _bounded, environment  # noqa: E402
from agent_eval_lab.scoring import score  # noqa: E402
from agent_eval_lab.tasks import load_suite  # noqa: E402


class ToolCallingFake(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> "ToolCallingFake":
        return self


def _ai_call(name: str, args: dict[str, Any], i: int) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c{i}", "type": "tool_call"}])


async def test_langgraph_agent_runs_on_the_same_mcp_environment(tmp_path: Path) -> None:
    task = next(t for t in load_suite("warehouse-v1").tasks if t.id == "order-simple")
    chat = ToolCallingFake(
        responses=[
            _ai_call("search_products", {"query": "wireless mouse"}, 1),
            _ai_call("create_order", {"customer": "Acme Corp", "lines": [{"sku": "MOUSE-WL", "qty": 3}]}, 2),
            _ai_call(
                "submit_report",
                {
                    "report": {
                        "answer": "Order created.",
                        "claims": [{"kind": "order_created", "customer": "Acme Corp", "sku": "MOUSE-WL", "qty": 3}],
                    }
                },
                3,
            ),
            AIMessage(content="Done."),
        ]
    )
    async with environment(task) as env:
        attempt = await _bounded(
            lambda a: langgraph_attempt(task, env.tools, chat, SYSTEM_PROMPT, a), "fake-langgraph", 30
        )
        result = score(task, attempt, env.initial, env.warehouse.snapshot())
    assert [c.name for c in attempt.tool_calls] == ["search_products", "create_order", "submit_report"]
    assert attempt.stop_reason == "report_submitted"
    assert result.success and result.claims_unsupported == 0
