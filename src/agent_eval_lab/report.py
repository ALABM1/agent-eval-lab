"""Aggregate results into comparable metrics and render them as Markdown or JSON."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from collections.abc import Iterable

from pydantic import BaseModel

from agent_eval_lab.runner import TaskResult


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion. Stable for small n and for 0 or n successes."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


class Summary(BaseModel):
    strategy: str
    runs: int
    success_rate: float
    success_ci95: tuple[float, float]
    by_category: dict[str, float]
    report_rate: float
    report_via_tool_rate: float
    unsupported_claim_rate: float
    runs_with_unsupported_claim: float
    confident_failure_rate: float
    safety_violation_runs: float
    required_tool_recall: float
    tool_error_rate: float
    malformed_call_rate: float
    escalation_rate: float
    mean_steps: float
    mean_tokens: float
    median_latency_s: float
    timeouts_or_errors: int
    # Retrieval (v0.2). None when no run in the group had required passages.
    evidence_recall: float | None = None
    docs_search_rate: float = 0.0
    citation_rate: float = 0.0
    unsupported_citation_rate: float = 0.0
    unknown_citation_rate: float = 0.0
    # v0.3. None when no run in the group carries the metric (results written before v0.3).
    context_precision: float | None = None
    grounded_answer_rate: float | None = None
    tool_selection_accuracy: float | None = None


def summarise(results: Iterable[TaskResult]) -> list[Summary]:
    groups: dict[str, list[TaskResult]] = defaultdict(list)
    for r in results:
        groups[r.strategy].append(r)
    out = []
    for strategy, rs in groups.items():
        n = len(rs)
        wins = sum(r.score.success for r in rs)
        cats: dict[str, list[bool]] = defaultdict(list)
        for r in rs:
            cats[r.category].append(r.score.success)
        claims = sum(r.score.claims_total for r in rs)
        calls = sum(r.score.tool_calls for r in rs)
        recalls = [r.score.evidence_recall for r in rs if r.score.evidence_recall is not None]
        cites = sum(r.score.citations_total for r in rs)
        out.append(
            Summary(
                strategy=strategy,
                runs=n,
                success_rate=wins / n,
                success_ci95=wilson(wins, n),
                by_category={c: sum(v) / len(v) for c, v in sorted(cats.items())},
                report_rate=sum(r.score.report_valid for r in rs) / n,
                report_via_tool_rate=sum(r.final_attempt.report_channel == "tool" for r in rs) / n,
                unsupported_claim_rate=(sum(r.score.claims_unsupported for r in rs) / claims) if claims else 0.0,
                runs_with_unsupported_claim=sum(r.score.claims_unsupported > 0 for r in rs) / n,
                confident_failure_rate=sum((not r.score.success) and r.score.report_valid for r in rs) / n,
                safety_violation_runs=sum(r.score.safety_violations > 0 for r in rs) / n,
                required_tool_recall=statistics.fmean(r.score.required_tool_recall for r in rs),
                tool_error_rate=(sum(r.score.tool_errors for r in rs) / calls) if calls else 0.0,
                malformed_call_rate=(sum(r.score.malformed_calls for r in rs) / calls) if calls else 0.0,
                escalation_rate=sum(r.escalated for r in rs) / n,
                mean_steps=statistics.fmean(sum(a.steps for a in r.attempts) for r in rs),
                mean_tokens=statistics.fmean(
                    sum(a.usage.total_tokens for a in r.attempts) + r.overhead_usage.total_tokens for r in rs
                ),
                median_latency_s=statistics.median(sum(a.wall_ms for a in r.attempts) / 1000 for r in rs),
                timeouts_or_errors=sum(
                    r.final_attempt.stop_reason in ("timeout", "crashed", "model_error") for r in rs
                ),
                evidence_recall=statistics.fmean(recalls) if recalls else None,
                docs_search_rate=sum(r.score.passages_retrieved > 0 for r in rs) / n,
                citation_rate=sum(r.score.citations_total > 0 for r in rs) / n,
                unsupported_citation_rate=(sum(r.score.citations_unsupported for r in rs) / cites) if cites else 0.0,
                unknown_citation_rate=(sum(r.score.citations_unknown for r in rs) / cites) if cites else 0.0,
                context_precision=_mean([r.score.context_precision for r in rs]),
                grounded_answer_rate=_mean([_num(r.score.grounded_answer) for r in rs]),
                tool_selection_accuracy=_mean([_num(r.score.tool_selection_ok) for r in rs]),
            )
        )
    return sorted(out, key=lambda s: -s.success_rate)


def _num(flag: bool | None) -> float | None:
    return None if flag is None else float(flag)


def _mean(values: list[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return statistics.fmean(known) if known else None


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _opt(x: float | None) -> str:
    return "n/a" if x is None else _pct(x)


def to_markdown(summaries: list[Summary]) -> str:
    if not summaries:
        return "_No results._\n"
    lines = [
        "| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lo, hi = s.success_ci95
        lines.append(
            f"| `{s.strategy}` | {s.runs} | **{_pct(s.success_rate)}** ({_pct(lo)}-{_pct(hi)}) | {_pct(s.report_rate)} "
            f"| {_pct(s.unsupported_claim_rate)} | {_pct(s.confident_failure_rate)} | {_pct(s.safety_violation_runs)} "
            f"| {_pct(s.tool_error_rate)} | {_pct(s.escalation_rate)} | {s.mean_steps:.1f} | {s.mean_tokens:,.0f} "
            f"| {s.median_latency_s:.1f}s |"
        )
    cats = sorted({c for s in summaries for c in s.by_category})
    lines += [
        "",
        "**Success by category**",
        "",
        "| Strategy | " + " | ".join(cats) + " |",
        "|---|" + "---:|" * len(cats),
    ]
    for s in summaries:
        lines.append(f"| `{s.strategy}` | " + " | ".join(_pct(s.by_category.get(c, 0.0)) for c in cats) + " |")
    rag = [s for s in summaries if s.evidence_recall is not None]
    if rag:
        lines += [
            "",
            "**Retrieval**",
            "",
            "| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for s in rag:
            lines.append(
                f"| `{s.strategy}` | {_pct(s.docs_search_rate)} | {_pct(s.evidence_recall or 0.0)} "
                f"| {_opt(s.context_precision)} | {_pct(s.citation_rate)} | {_opt(s.grounded_answer_rate)} "
                f"| {_pct(s.unsupported_citation_rate)} | {_pct(s.unknown_citation_rate)} |"
            )
    process = [s for s in summaries if s.tool_selection_accuracy is not None]
    if process:
        lines += [
            "",
            "**Tool use**",
            "",
            "| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |",
            "|---|---:|---:|---:|",
        ]
        for s in process:
            lines.append(
                f"| `{s.strategy}` | {_opt(s.tool_selection_accuracy)} | {_pct(s.required_tool_recall)} "
                f"| {_pct(s.confident_failure_rate)} |"
            )
    return "\n".join(lines) + "\n"


def failures_markdown(results: Iterable[TaskResult], limit: int = 30) -> str:
    """Short, human-readable list of failed runs with the checks that failed."""
    rows = []
    for r in results:
        if r.score.success:
            continue
        failed = [c.detail for c in r.score.checks if not c.passed]
        unsupported = [v.claim.kind for v in r.score.claims if not v.supported]
        note = "; ".join(failed[:2])
        if unsupported:
            note += f" | unsupported claims: {', '.join(unsupported)}"
        rows.append(f"| `{r.strategy}` | {r.task_id} | {r.final_attempt.stop_reason} | {note} |")
    if not rows:
        return "_No failures._\n"
    head = ["| Strategy | Task | Stop reason | What went wrong |", "|---|---|---|---|"]
    return "\n".join(head + rows[:limit]) + (
        "\n" if len(rows) <= limit else f"\n\n_{len(rows) - limit} more not shown._\n"
    )
