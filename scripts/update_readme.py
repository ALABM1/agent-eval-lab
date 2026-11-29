"""Insert the benchmark table into README.md between the RESULTS markers.

Usage: uv run python scripts/update_readme.py [result dirs...]
Default: every directory under results/ that contains a results.jsonl.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from agent_eval_lab.report import summarise, to_markdown
from agent_eval_lab.runner import load_results

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"


def main() -> None:
    dirs = [Path(a) for a in sys.argv[1:]] or sorted(
        p.parent for p in (ROOT / "results").glob("*/results.jsonl") if not p.parent.name.startswith("_")
    )
    if not dirs:
        raise SystemExit("no results found")
    results = [r for d in dirs for r in load_results(d)]
    metas = [json.loads((d / "run.json").read_text(encoding="utf-8")) for d in dirs]
    suites = {f"{m['suite']} v{m['suite_version']}" for m in metas}
    runs = ", ".join(f"[`{d.name}`](results/{d.name}/summary.md)" for d in dirs)
    body = (
        f"Suite {', '.join(sorted(suites))}, one run per task, temperature 0, local inference with Ollama on a "
        f"4 GB laptop GPU (CPU/GPU split). Raw trajectories and failure details: {runs}.\n\n"
        + to_markdown(summarise(results))
    )
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise SystemExit("README markers not found")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    readme.write_text(f"{head}{START}\n{body}\n{END}{tail}", encoding="utf-8")
    print(f"README updated from {len(results)} runs in {len(dirs)} directories")


if __name__ == "__main__":
    main()
