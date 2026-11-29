"""Bridge between an MCP client session and OpenAI-style tool definitions."""

from __future__ import annotations

import copy
import time
from typing import Any

from mcp.client.client import Client

MAX_RESULT_CHARS = 4000


def inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve local ``$ref``/``$defs`` so small models see a flat, self-contained schema.
    Recursive references are cut after one level to keep the schema finite."""
    defs = schema.get("$defs", {})

    def resolve(node: Any, seen: frozenset[str]) -> Any:
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                key = ref.split("/")[-1]
                if key in seen or key not in defs:
                    return {"type": "object"}
                merged = {**copy.deepcopy(defs[key]), **{k: v for k, v in node.items() if k != "$ref"}}
                return resolve(merged, seen | {key})
            return {k: resolve(v, seen) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(v, seen) for v in node]
        return node

    out: dict[str, Any] = resolve(schema, frozenset())
    out.pop("title", None)
    return out


class ToolSession:
    """Lists tools once and executes calls, measuring latency and normalising errors."""

    def __init__(self, client: Client) -> None:
        self._client = client
        self._tools: list[dict[str, Any]] | None = None
        self._names: set[str] = set()

    async def openai_tools(self) -> list[dict[str, Any]]:
        if self._tools is None:
            listed = await self._client.list_tools()
            self._tools = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": (t.description or "").strip(),
                        "parameters": inline_refs(dict(t.input_schema)),
                    },
                }
                for t in listed.tools
            ]
            self._names = {t.name for t in listed.tools}
        return self._tools

    def has_tool(self, name: str) -> bool:
        return name in self._names

    async def call(self, name: str, args: dict[str, Any]) -> tuple[bool, str, float]:
        """Return ``(ok, text, latency_ms)``. Never raises for tool-level failures."""
        start = time.perf_counter()
        try:
            result = await self._client.call_tool(name, args)
        except Exception as exc:  # transport or protocol error: surface it to the agent
            return False, f"Tool call failed: {type(exc).__name__}: {exc}", (time.perf_counter() - start) * 1000
        latency = (time.perf_counter() - start) * 1000
        parts = [getattr(c, "text", "") for c in getattr(result, "content", []) or []]
        text = "\n".join(p for p in parts if p) or "(empty result)"
        ok = not bool(getattr(result, "is_error", False))
        return ok, text[:MAX_RESULT_CHARS], latency
