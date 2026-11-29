"""What happened during one agent run. Serialised as one JSON line per run."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StopReason = Literal["report_submitted", "final_text", "max_steps", "model_error", "timeout", "crashed"]


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model_calls: int = 0

    def add(self, other: Usage) -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.model_calls += other.model_calls

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ToolCallRecord(BaseModel):
    step: int
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    ok: bool
    result: str = Field(description="Tool output or error text, truncated")
    latency_ms: float = 0.0
    malformed_args: bool = False


class Attempt(BaseModel):
    """One agent attempt. A cascade strategy can produce several attempts per task."""

    model: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    final_text: str = ""
    report: dict[str, Any] | None = None
    report_channel: Literal["tool", "text"] | None = Field(
        default=None, description="How the report arrived: the submit_report tool, or JSON in the final message"
    )
    reminders: int = Field(default=0, description="Times the agent was reminded to submit its report")
    stop_reason: StopReason = "final_text"
    error: str | None = None
    steps: int = 0
    usage: Usage = Field(default_factory=Usage)
    wall_ms: float = 0.0
