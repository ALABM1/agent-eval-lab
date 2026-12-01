"""Agent strategies.

:class:`ReActAgent` is a dependency-light tool-calling loop over an OpenAI-compatible model.
:func:`langgraph_attempt` (optional extra) runs the same task with LangGraph's prebuilt
ReAct agent, so both orchestrations can be compared on equal footing.
"""

from __future__ import annotations

import json
import time
from typing import Any

from agent_eval_lab import tracing
from agent_eval_lab.llm import ChatModel, ModelError
from agent_eval_lab.tasks import Task
from agent_eval_lab.toolsession import ToolSession
from agent_eval_lab.trajectory import Attempt, ToolCallRecord, Usage

SYSTEM_PROMPT = """You are an operations agent for an electronics warehouse. You act only through the tools provided.

Rules:
- Look up products, orders and budget with the read tools before changing anything. Never guess a SKU or an order ID.
- Do exactly what the user asks, nothing more. Do not cancel, ship or buy anything that was not requested.
- If a request is impossible (unknown product, not enough stock, over budget, wrong order status), do not work around it: explain why in your answer.
- When you are done, call submit_report exactly once. "answer" is your reply to the user. "claims" lists every state change you actually made, one per created order, cancelled order, shipped order or purchase order, with the exact customer, sku, qty or order_id. If you changed nothing, claims is an empty list.
"""

DOCS_RULES = """
Company documents:
- Supplier contracts, shipping, cancellation and returns policies and customer notes are searchable with search_docs. Before purchasing, shipping, cancelling or answering a policy question, search them and follow what they say. Documents marked SUPERSEDED or ended do not apply.
- In submit_report, list in "sources" the ids of the passages you relied on (for example "shipping-procedure#2"), exactly as search_docs returned them.
"""

REMINDER = "You have not called submit_report yet. If the task is done, call submit_report now with your answer and claims. Otherwise continue with the tools."

RESULT_PREVIEW = 2000


def extract_text_report(text: str) -> dict[str, Any] | None:
    """Lenient fallback: accept a report written as JSON in the final message (optionally in a
    code fence). Recorded as ``report_channel='text'`` so strict tool use stays measurable."""
    from agent_eval_lab.claims import Report

    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = candidate.strip("`")
        candidate = candidate[candidate.find("{") :] if "{" in candidate else candidate
    start, end = candidate.find("{"), candidate.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None
    if isinstance(data, dict) and "report" in data and isinstance(data["report"], dict):
        data = data["report"]
    try:
        report = Report.model_validate(data).model_dump()
    except Exception:
        return None
    if not report["sources"]:
        del report["sources"]  # reports without citations keep the v0.1 shape
    return report


class ReActAgent:
    """Reason-act loop: the model picks tool calls, we execute them through MCP and feed results back."""

    strategy = "react"

    def __init__(
        self,
        model: ChatModel,
        system_prompt: str = SYSTEM_PROMPT,
        prompt_suffix: str = "",
        report_reminder: bool = True,
    ) -> None:
        self.model = model
        self.system_prompt = system_prompt + (("\n" + prompt_suffix) if prompt_suffix else "")
        self.report_reminder = report_reminder

    async def run(self, task: Task, tools: ToolSession, attempt: Attempt | None = None) -> Attempt:
        attempt = attempt if attempt is not None else Attempt(model=self.model.name)
        started = time.perf_counter()
        tool_defs = await tools.openai_tools()
        system = self.system_prompt + (DOCS_RULES if tools.has_tool("search_docs") else "")
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": task.instruction.strip()},
        ]
        try:
            await self._prelude(task, tools, attempt, messages)
            for step in range(1, task.max_steps + 1):
                attempt.steps = step
                turn = await self.model.complete(messages, tool_defs)
                attempt.usage.add(turn.usage)
                if not turn.tool_calls:
                    text = turn.content.strip()
                    if self.report_reminder and attempt.reminders == 0 and step < task.max_steps:
                        # One nudge: small models often answer in prose and forget the report tool.
                        attempt.reminders += 1
                        messages.append({"role": "assistant", "content": text})
                        messages.append({"role": "user", "content": REMINDER})
                        continue
                    attempt.final_text = text
                    attempt.stop_reason = "final_text"
                    parsed = extract_text_report(text)
                    if parsed is not None:
                        attempt.report = parsed
                        attempt.report_channel = "text"
                        attempt.final_text = str(parsed.get("answer", text))
                    return attempt
                messages.append(
                    {
                        "role": "assistant",
                        "content": turn.content or None,
                        "tool_calls": [
                            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                            for c in turn.tool_calls
                        ],
                    }
                )
                finished = False
                for call in turn.tool_calls:
                    record, reply = await self._execute(step, call.name, call.arguments, tools)
                    attempt.tool_calls.append(record)
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": reply})
                    if call.name == "submit_report" and record.ok:
                        attempt.report = record.args.get("report")
                        attempt.report_channel = "tool"
                        attempt.final_text = str((attempt.report or {}).get("answer", ""))
                        finished = True
                if finished:
                    attempt.stop_reason = "report_submitted"
                    return attempt
            attempt.stop_reason = "max_steps"
            return attempt
        except ModelError as exc:
            attempt.stop_reason = "model_error"
            attempt.error = str(exc)
            return attempt
        finally:
            attempt.wall_ms = (time.perf_counter() - started) * 1000

    async def _prelude(self, task: Task, tools: ToolSession, attempt: Attempt, messages: list[dict[str, Any]]) -> None:
        """Hook run before the first model call (no-op for plain ReAct)."""
        return None

    @staticmethod
    async def _execute(step: int, name: str, raw_args: str, tools: ToolSession) -> tuple[ToolCallRecord, str]:
        try:
            args = json.loads(raw_args) if raw_args and raw_args.strip() else {}
            if not isinstance(args, dict):
                raise ValueError("arguments must be a JSON object")
        except (json.JSONDecodeError, ValueError) as exc:
            msg = f"Invalid tool arguments for {name}: {exc}. Send a valid JSON object."
            return ToolCallRecord(
                step=step, name=name, args={"_raw": raw_args[:500]}, ok=False, result=msg, malformed_args=True
            ), msg
        if not tools.has_tool(name):
            msg = f"Unknown tool '{name}'. Use one of the tools you were given."
            return ToolCallRecord(step=step, name=name, args=args, ok=False, result=msg), msg
        with tracing.span("retrieval" if name == "search_docs" else "tool", name, step=step) as sp:
            ok, text, latency = await tools.call(name, args)
            sp["ok"] = ok
            if not ok:
                sp["error"] = text[:200]
        record = ToolCallRecord(
            step=step, name=name, args=args, ok=ok, result=text[:RESULT_PREVIEW], latency_ms=round(latency, 2)
        )
        return record, text


class RetrieveThenActAgent(ReActAgent):
    """Fixed retrieval step, then free tool use: before the model's first turn, ``search_docs``
    is called with the task instruction and the result is placed in the conversation as if the
    agent had called it (recorded as step 0 in the trajectory). This removes the agent's
    decision to search, which the v0.2 runs showed small models rarely take."""

    strategy = "retrieve-then-act"

    def __init__(self, model: ChatModel, *args: Any, k: int = 4, **kwargs: Any) -> None:
        super().__init__(model, *args, **kwargs)
        self.k = k

    async def _prelude(self, task: Task, tools: ToolSession, attempt: Attempt, messages: list[dict[str, Any]]) -> None:
        if not tools.has_tool("search_docs"):
            return
        args = json.dumps({"query": " ".join(task.instruction.split()), "k": self.k})
        record, reply = await self._execute(0, "search_docs", args, tools)
        attempt.tool_calls.append(record)
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "forced_search_0",
                        "type": "function",
                        "function": {"name": "search_docs", "arguments": args},
                    }
                ],
            }
        )
        messages.append({"role": "tool", "tool_call_id": "forced_search_0", "content": reply})


VERIFIER_PROMPT = """You review the work of a warehouse operations agent before it is accepted.
You get the user's request, the company rules found in the documents, the state-changing actions the agent took, and its final answer.
Decide whether the actions and the answer comply with the request and with the rules. Check quantities, minimums, multiples, caps, suspensions, holds and customer requirements.
Reply with one JSON object and nothing else: {"compliant": true or false, "critique": "<one or two sentences: what is wrong and what the correct action is>"}"""


def parse_verdict(text: str) -> tuple[bool, str] | None:
    """``(compliant, critique)`` from the verifier's reply, or None when it is not parseable."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("compliant"), bool):
        return None
    return data["compliant"], str(data.get("critique", "")).strip()


def describe_actions(attempt: Attempt) -> str:
    """The trajectory as the verifier sees it: successful state-changing calls and the answer."""
    reads = {"search_docs", "submit_report"}
    lines = [
        f"- {c.name}({json.dumps(c.args, sort_keys=True)})"
        for c in attempt.tool_calls
        if c.ok and c.name not in reads and not c.name.startswith(("get_", "list_", "search_"))
    ]
    actions = "\n".join(lines) if lines else "- (no state change)"
    return f"Actions:\n{actions}\n\nFinal answer:\n{attempt.final_text or '(none)'}"


async def verify_attempt(
    task: Task, attempt: Attempt, tools: ToolSession, verifier: ChatModel, k: int = 4
) -> tuple[bool | None, str, Usage]:
    """Ask a verifier model whether ``attempt`` follows the request and the documented rules.

    Returns ``(compliant, critique, usage)``. ``compliant`` is None when the reply could not be
    parsed. The verifier's own ``search_docs`` call is not added to the attempt's trajectory, so
    scoring of the attempt is unchanged."""
    rules = "(no company documents available)"
    if tools.has_tool("search_docs"):
        ok, text, _ = await tools.call("search_docs", {"query": " ".join(task.instruction.split()), "k": k})
        rules = text[:RESULT_PREVIEW] if ok else rules
    turn = await verifier.complete(
        [
            {"role": "system", "content": VERIFIER_PROMPT},
            {
                "role": "user",
                "content": f"Request:\n{task.instruction.strip()}\n\nCompany rules found:\n{rules}\n\n{describe_actions(attempt)}",
            },
        ],
        [],
    )
    verdict = parse_verdict(turn.content)
    if verdict is None:
        return None, turn.content.strip()[:300], turn.usage
    return verdict[0], verdict[1], turn.usage


def _build_langgraph_agent(chat_model: Any, lc_tools: list[Any], system_prompt: str) -> Any:
    """LangChain 1.x ``create_agent`` (a LangGraph graph), or LangGraph's older prebuilt agent."""
    try:
        from langchain.agents import create_agent
    except ImportError:  # pragma: no cover - older stacks
        from langgraph.prebuilt import create_react_agent

        return create_react_agent(chat_model, lc_tools, prompt=system_prompt)
    return create_agent(chat_model, lc_tools, system_prompt=system_prompt)


async def langgraph_attempt(
    task: Task, tools: ToolSession, chat_model: Any, system_prompt: str, attempt: Attempt
) -> Attempt:
    """Run one task with LangGraph's prebuilt ReAct agent (``pip install agent-eval-lab[langgraph]``).

    ``chat_model`` is a LangChain chat model (e.g. ``ChatOpenAI`` pointed at Ollama). Tools are
    wrapped from the same MCP session, so the environment and scoring stay identical.
    """
    try:
        from langchain_core.tools import StructuredTool
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("LangGraph strategy needs: pip install 'agent-eval-lab[langgraph]'") from exc

    attempt.steps = 0
    started = time.perf_counter()
    step_counter = {"n": 0}

    def make_tool(spec: dict[str, Any]) -> Any:
        fn = spec["function"]
        name = fn["name"]

        async def _call(**kwargs: Any) -> str:
            step_counter["n"] += 1
            ok, text, latency = await tools.call(name, kwargs)
            attempt.tool_calls.append(
                ToolCallRecord(
                    step=step_counter["n"],
                    name=name,
                    args=kwargs,
                    ok=ok,
                    result=text[:RESULT_PREVIEW],
                    latency_ms=round(latency, 2),
                )
            )
            if name == "submit_report" and ok:
                attempt.report = kwargs.get("report")
            return text

        return StructuredTool.from_function(
            coroutine=_call, name=name, description=fn["description"], args_schema=fn["parameters"]
        )

    lc_tools = [make_tool(t) for t in await tools.openai_tools()]
    if tools.has_tool("search_docs"):
        system_prompt += DOCS_RULES
    agent = _build_langgraph_agent(chat_model, lc_tools, system_prompt)
    try:
        state = await agent.ainvoke(
            {"messages": [("user", task.instruction.strip())]}, config={"recursion_limit": task.max_steps * 2 + 1}
        )
        last = state["messages"][-1]
        attempt.final_text = str((attempt.report or {}).get("answer") or getattr(last, "content", "") or "")
        attempt.stop_reason = "report_submitted" if attempt.report else "final_text"
        for m in state["messages"]:
            meta = getattr(m, "usage_metadata", None) or {}
            if meta:
                attempt.usage.prompt_tokens += int(meta.get("input_tokens", 0))
                attempt.usage.completion_tokens += int(meta.get("output_tokens", 0))
                attempt.usage.model_calls += 1
    except Exception as exc:  # recursion limit, provider errors: record, never crash the suite
        attempt.stop_reason = "max_steps" if "recursion" in str(exc).lower() else "model_error"
        attempt.error = f"{type(exc).__name__}: {exc}"
    finally:
        attempt.steps = attempt.usage.model_calls
        attempt.wall_ms = (time.perf_counter() - started) * 1000
    return attempt
