"""Command-line interface: ``aelab --help``."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

from agent_eval_lab import __version__
from agent_eval_lab.agents import ReActAgent
from agent_eval_lab.config import ModelEntry, load_registry
from agent_eval_lab.domain import Warehouse
from agent_eval_lab.fixtures import build_state
from agent_eval_lab.llm import ModelError, OpenAICompatibleModel
from agent_eval_lab.report import failures_markdown, summarise, to_markdown
from agent_eval_lab.runner import Cascade, LangGraphAgent, SingleAgent, Strategy, TaskResult, load_results, run_suite
from agent_eval_lab.tasks import apply_gold, builtin_suites, load_suite, run_checks

app = typer.Typer(
    add_completion=False, no_args_is_help=True, help="Evaluate tool-calling AI agents on verifiable tasks over MCP."
)
console = Console()
DEFAULT_CONFIG = Path("configs/models.yaml")


@app.callback()
def _main(verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Debug logging")] = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(message)s",
        handlers=[RichHandler(console=console, show_path=False)],
    )


@app.command()
def version() -> None:
    """Print the version."""
    console.print(f"agent-eval-lab {__version__}")


@app.command()
def tasks(suite: Annotated[str, typer.Option(help="Suite name or YAML path")] = "warehouse-v1") -> None:
    """List the tasks of a suite."""
    s = load_suite(suite)
    table = Table(title=f"{s.name} v{s.version} ({len(s.tasks)} tasks)")
    for col in ("id", "category", "max steps", "instruction"):
        table.add_column(col)
    for t in s.tasks:
        table.add_row(t.id, t.category, str(t.max_steps), " ".join(t.instruction.split())[:90])
    console.print(table)
    console.print(f"Built-in suites: {', '.join(builtin_suites())}")


@app.command()
def validate(suite: Annotated[str, typer.Option(help="Suite name or YAML path")] = "warehouse-v1") -> None:
    """Replay every task's reference solution and check that all its checks pass."""
    s = load_suite(suite)
    bad = 0
    for t in s.tasks:
        initial = build_state(t.seed)
        wh = Warehouse(initial.model_copy(deep=True))
        apply_gold(t, wh)
        failed = [c.detail for c in run_checks(t, initial, wh.snapshot(), t.gold_answer) if not c.passed]
        if failed:
            bad += 1
            console.print(f"[red]FAIL[/] {t.id}: {failed}")
    if bad:
        raise typer.Exit(code=1)
    console.print(f"[green]OK[/] all {len(s.tasks)} tasks in {s.name} are solvable by their reference solution")


def _agent(entry: ModelEntry) -> ReActAgent:
    return ReActAgent(OpenAICompatibleModel(entry), prompt_suffix=entry.prompt_suffix)


@app.command()
def doctor(
    model: Annotated[str, typer.Option(help="Model name from the config")],
    config: Annotated[Path, typer.Option(help="Model registry YAML")] = DEFAULT_CONFIG,
) -> None:
    """Check that a model endpoint is reachable and returns tool calls."""
    entry = load_registry(config).get(model)
    tool = {
        "type": "function",
        "function": {
            "name": "get_stock",
            "description": "Get stock for a SKU",
            "parameters": {"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]},
        },
    }

    async def probe() -> None:
        turn = await OpenAICompatibleModel(entry).complete(
            [{"role": "user", "content": "What is the stock of SKU MOUSE-WL? Use the tool."}], [tool]
        )
        if not turn.tool_calls:
            console.print(f"[yellow]Reachable, but no tool call returned.[/] Reply: {turn.content[:200]!r}")
            raise typer.Exit(code=2)
        console.print(
            f"[green]OK[/] {entry.name} ({entry.model} @ {entry.base_url}) called "
            f"{turn.tool_calls[0].name}({turn.tool_calls[0].arguments})"
        )

    try:
        asyncio.run(probe())
    except ModelError as exc:
        console.print(f"[red]Model error:[/] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def run(
    model: Annotated[str, typer.Option(help="Model name from the config (the primary model for cascade)")],
    strategy: Annotated[str, typer.Option(help="react | cascade | langgraph")] = "react",
    fallback: Annotated[str | None, typer.Option(help="Fallback model for --strategy cascade")] = None,
    suite: Annotated[str, typer.Option(help="Suite name or YAML path")] = "warehouse-v1",
    repeats: Annotated[int, typer.Option(min=1, help="Runs per task")] = 1,
    task: Annotated[list[str] | None, typer.Option("--task", help="Only these task ids (repeatable)")] = None,
    timeout: Annotated[float, typer.Option(help="Seconds per attempt")] = 300.0,
    out: Annotated[Path | None, typer.Option(help="Output directory")] = None,
    config: Annotated[Path, typer.Option(help="Model registry YAML")] = DEFAULT_CONFIG,
) -> None:
    """Run a suite and write results.jsonl, run.json and summary.md."""
    registry = load_registry(config)
    s = load_suite(suite)
    entry = registry.get(model)
    strat: Strategy
    if strategy == "react":
        strat = SingleAgent(_agent(entry))
    elif strategy == "cascade":
        if not fallback:
            raise typer.BadParameter("--fallback is required with --strategy cascade")
        strat = Cascade(_agent(entry), _agent(registry.get(fallback)))
    elif strategy == "langgraph":
        strat = LangGraphAgent(entry, entry.prompt_suffix)
    else:
        raise typer.BadParameter("strategy must be react, cascade or langgraph")
    out_dir = out or Path("results") / f"{s.name}__{strat.label.replace(':', '_').replace('->', '_to_')}"

    def show(r: TaskResult) -> None:
        mark = "[green]PASS[/]" if r.score.success else "[red]FAIL[/]"
        extra = " (escalated)" if r.escalated else ""
        bad = f", {r.score.claims_unsupported} unsupported claim(s)" if r.score.claims_unsupported else ""
        console.print(
            f"{mark} {r.task_id:<28} {r.final_attempt.stop_reason:<17}"
            f"{sum(a.wall_ms for a in r.attempts) / 1000:6.1f}s{extra}{bad}"
        )

    console.print(f"Running [bold]{s.name}[/] ({len(task or s.tasks)} tasks x {repeats}) with [bold]{strat.label}[/]")
    results = asyncio.run(
        run_suite(
            s,
            strat,
            out_dir,
            repeats=repeats,
            timeout_s=timeout,
            task_ids=task,
            on_result=show,
            extra_meta={"models": [m.model_dump(exclude={"api_key_env"}) for m in registry.models]},
        )
    )
    md = to_markdown(summarise(results))
    (out_dir / "summary.md").write_text(md + "\n" + failures_markdown(results), encoding="utf-8")
    console.print(md)
    console.print(f"Results in {out_dir}")


@app.command()
def report(
    paths: Annotated[list[Path], typer.Argument(help="Result directories or results.jsonl files")],
    output: Annotated[Path | None, typer.Option(help="Write Markdown here")] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Print JSON instead of Markdown")] = False,
) -> None:
    """Compare one or more runs."""
    results = [r for p in paths for r in load_results(p)]
    summaries = summarise(results)
    if as_json:
        console.print_json(json.dumps([s.model_dump() for s in summaries]))
        return
    md = to_markdown(summaries) + "\n**Failures**\n\n" + failures_markdown(results)
    if output:
        output.write_text(md, encoding="utf-8")
        console.print(f"Wrote {output}")
    else:
        console.print(md)


@app.command()
def serve() -> None:
    """Serve the warehouse MCP server over stdio (default catalog), for any MCP client."""
    from agent_eval_lab.mcp_server import main

    main()


if __name__ == "__main__":
    app()
