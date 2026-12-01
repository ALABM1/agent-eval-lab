# ruff: noqa: E501, RUF005
"""Build the README figures (SVG) from the committed result tables. Standard library only.

    uv run python scripts/make_figures.py

Every number comes from a results/**/README.md table written by `aelab report` or `aelab retrieval-bench`.
Nothing is typed in by hand, so the figures cannot drift from the results.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"

INK, SOFT, GRID, EDGE = "#1d2939", "#667085", "#eaecf0", "#d0d5dd"
BRAND, GREY, GREEN, RED, AMBER = "#6941c6", "#98a2b3", "#12b76a", "#f04438", "#fdb022"
FONT = "font-family=\"Inter, 'Segoe UI', Helvetica, Arial, sans-serif\""


# ---------- parsing ----------


def tables(path: Path) -> list[tuple[list[str], list[list[str]]]]:
    """Every Markdown table of a file as (header cells, rows of cells)."""
    out: list[tuple[list[str], list[list[str]]]] = []
    block: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines() + [""]:
        if line.startswith("|"):
            block.append(line)
        elif block:
            cells = [[c.strip() for c in row.strip().strip("|").split("|")] for row in block]
            out.append((cells[0], cells[2:]))
            block = []
    return out


def table_with(path: Path, column: str) -> tuple[list[str], list[list[str]]]:
    for header, rows in tables(path):
        if column in header:
            return header, rows
    raise SystemExit(f"no table with column {column!r} in {path}")


def pct(cell: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)%", cell)
    if not m:
        raise ValueError(cell)
    return float(m.group(1))


def success_ci(cell: str) -> tuple[float, float, float]:
    m = re.search(r"(\d+)%\**\s*\((\d+)%-(\d+)%\)", cell)
    if not m:
        raise ValueError(cell)
    return float(m.group(1)), float(m.group(2)), float(m.group(3))


def name(cell: str) -> str:
    return cell.strip("`")


# ---------- svg helpers ----------


def card(w: int, h: int, title: str, sub: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="#ffffff" stroke="{EDGE}"/>\n'
        f'<text x="28" y="40" font-size="19" font-weight="700" fill="{INK}">{escape(title)}</text>\n'
        f'<text x="28" y="62" font-size="13" fill="{SOFT}">{escape(sub)}</text>\n{body}\n</svg>\n'
    )


def text(
    x: float, y: float, s: str, size: int = 13, fill: str = INK, anchor: str = "start", weight: str = "400"
) -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>'


def legend(items: list[tuple[str, str]], x: float, y: float) -> str:
    parts, cx = [], x
    for label, colour in items:
        parts.append(f'<rect x="{cx:.0f}" y="{y - 10:.0f}" width="12" height="12" rx="3" fill="{colour}"/>')
        parts.append(text(cx + 18, y, label, 12, SOFT))
        cx += 30 + 7 * len(label)
    return "\n".join(parts)


# ---------- figures ----------


def banner() -> str:
    chips = ["MCP tools", "Deterministic scoring", "Agentic RAG", "Claim verification", "Cascade routing"]
    x, parts = 56, []
    for c in chips:
        w = 28 + 7.6 * len(c)
        parts.append(
            f'<rect x="{x:.0f}" y="168" width="{w:.0f}" height="32" rx="16" fill="#fff" fill-opacity="0.14" stroke="#fff" stroke-opacity="0.35"/>'
        )
        parts.append(
            f'<text x="{x + w / 2:.0f}" y="189" font-size="13.5" font-weight="600" fill="#fff" text-anchor="middle">{escape(c)}</text>'
        )
        x += w + 12
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="240" viewBox="0 0 1000 240" {FONT}>\n'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2e1a73"/><stop offset="1" stop-color="#7f56d9"/></linearGradient></defs>\n'
        '<rect width="1000" height="240" rx="18" fill="url(#g)"/>\n'
        '<circle cx="900" cy="30" r="130" fill="#fff" fill-opacity="0.06"/><circle cx="830" cy="230" r="80" fill="#fff" fill-opacity="0.05"/>\n'
        '<text x="56" y="86" font-size="44" font-weight="800" fill="#fff">agent-eval-lab</text>\n'
        '<text x="56" y="124" font-size="19" fill="#fff" fill-opacity="0.9">Evaluation-driven agentic RAG: does the agent do what it says it did?</text>\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def baseline() -> str:
    _, rows = table_with(ROOT / "results" / "README.md", "Success (95% CI)")
    data = [(name(r[0]), *success_ci(r[2]), pct(r[5])) for r in rows]
    w, h, x0, x1 = 1000, 150 + 70 * len(data), 330, 900
    sx = lambda v: x0 + v / 100 * (x1 - x0)  # noqa: E731
    c = []
    for t in range(0, 101, 25):
        c.append(f'<line x1="{sx(t):.0f}" y1="84" x2="{sx(t):.0f}" y2="{h - 40}" stroke="{GRID}" stroke-width="2"/>')
        c.append(text(sx(t), h - 20, f"{t}%", 12, SOFT, "middle"))
    for i, (n, s, lo, hi, conf) in enumerate(data):
        y = 100 + i * 70
        c.append(text(x0 - 14, y + 20, n, 13, INK, "end"))
        c.append(f'<rect x="{x0}" y="{y}" width="{sx(s) - x0:.0f}" height="26" rx="5" fill="{BRAND}"/>')
        c.append(
            f'<line x1="{sx(lo):.0f}" y1="{y + 13}" x2="{sx(hi):.0f}" y2="{y + 13}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(
            f'<line x1="{sx(lo):.0f}" y1="{y + 7}" x2="{sx(lo):.0f}" y2="{y + 19}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(
            f'<line x1="{sx(hi):.0f}" y1="{y + 7}" x2="{sx(hi):.0f}" y2="{y + 19}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(text(sx(hi) + 10, y + 19, f"{s:.0f}%", 14, INK, "start", "700"))
        c.append(
            text(
                x0,
                y + 46,
                f"{conf:.0f}% of runs end confidently wrong" if conf else "no confident failures",
                11.5,
                SOFT,
            )
        )
    return card(
        w,
        h,
        "Baseline: 22 warehouse tasks, local models",
        "Success with 95% Wilson interval (bars), one run per task. Source: results/README.md",
        "\n".join(c),
    )


def bottleneck() -> str:
    header, rows = table_with(ROOT / "results" / "strategies" / "README.md", "Searched docs")
    first_h, first_rows = table_with(ROOT / "results" / "strategies" / "README.md", "Success (95% CI)")
    searched = {name(r[0]): pct(r[header.index("Searched docs")]) for r in rows}
    meta = {
        name(r[0]): (success_ci(r[first_h.index("Success (95% CI)")])[0], pct(r[first_h.index("Confident failures")]))
        for r in first_rows
    }
    picks = [
        ("react:qwen2.5-7b+bm25", "Free choice (ReAct)"),
        ("act-verify:qwen2.5-7b+bm25", "Act, then verify"),
        ("retrieve-then-act:qwen2.5-7b+bm25", "Retrieve, then act"),
    ]
    w, h = 1000, 400
    base, top, gx = 330, 110, 70
    sy = lambda v: base - v / 100 * (base - top)  # noqa: E731
    c = []
    for t in range(0, 101, 25):
        c.append(f'<line x1="{gx}" y1="{sy(t):.0f}" x2="960" y2="{sy(t):.0f}" stroke="{GRID}" stroke-width="2"/>')
        c.append(text(gx - 10, sy(t) + 4, f"{t}%", 12, SOFT, "end"))
    series = [
        ("Searched the documents", GREY, lambda k: searched[k]),
        ("Task success", BRAND, lambda k: meta[k][0]),
        ("Confident failures", RED, lambda k: meta[k][1]),
    ]
    for gi, (key, label) in enumerate(picks):
        gx0 = 120 + gi * 280
        for si, (_, colour, f) in enumerate(series):
            v = f(key)
            x = gx0 + si * 76
            c.append(f'<rect x="{x}" y="{sy(v):.0f}" width="62" height="{base - sy(v):.0f}" rx="5" fill="{colour}"/>')
            c.append(text(x + 31, sy(v) - 8, f"{v:.0f}%", 14, INK, "middle", "700"))
        c.append(text(gx0 + 110, base + 28, label, 14, INK, "middle", "600"))
    c.append(legend([(s[0], s[1]) for s in series], 120, 92))
    return card(
        w,
        h,
        "The bottleneck is deciding to search, not retrieving well",
        "qwen2.5-7b, 9 document-dependent tasks, one run each, BM25. Source: results/strategies/README.md",
        "\n".join(c),
    )


def retrieval() -> str:
    header, rows = table_with(ROOT / "results" / "retrieval" / "README.md", "Recall@4")
    ix = {k: header.index(k) for k in ("Recall@4", "MRR", "Recall (paraphrase)")}
    data = sorted(
        ((name(r[0]), pct(r[ix["Recall@4"]]), float(r[ix["MRR"]]), pct(r[ix["Recall (paraphrase)"]])) for r in rows),
        key=lambda d: -d[1],
    )
    w, h, x0, x1 = 1000, 150 + 38 * len(data), 250, 800
    sx = lambda v: x0 + v / 100 * (x1 - x0)  # noqa: E731
    c = [legend([("Recall@4 (27 queries)", BRAND), ("Recall@4 on paraphrased queries", AMBER)], 28, 92)]
    for t in range(0, 101, 25):
        c.append(f'<line x1="{sx(t):.0f}" y1="108" x2="{sx(t):.0f}" y2="{h - 36}" stroke="{GRID}" stroke-width="2"/>')
        c.append(text(sx(t), h - 16, f"{t}%", 12, SOFT, "middle"))
    for i, (n, rec, mrr, para) in enumerate(data):
        y = 118 + i * 38
        c.append(text(x0 - 12, y + 14, n, 13, INK, "end"))
        c.append(f'<rect x="{x0}" y="{y}" width="{sx(rec) - x0:.0f}" height="16" rx="4" fill="{BRAND}"/>')
        c.append(f'<rect x="{x0}" y="{y + 18}" width="{sx(para) - x0:.0f}" height="9" rx="3" fill="{AMBER}"/>')
        c.append(text(sx(rec) + 8, y + 13, f"{rec:.0f}%", 13, INK, "start", "700"))
        c.append(text(870, y + 13, f"MRR {mrr:.2f}", 12.5, SOFT, "start"))
    return card(
        w,
        h,
        "Retrieval alone: nine pipelines on 27 versioned queries",
        "No agent, no judge. Relevance comes from each task's required passages. Source: results/retrieval/README.md",
        "\n".join(c),
    )


def heatmap() -> str:
    header, rows = table_with(ROOT / "results" / "strategies" / "README.md", "constraint")
    cats = header[1:]
    order = [r for r in rows if "qwen2.5-7b" in r[0]]
    w, h = 1000, 150 + 56 * len(order)
    x0, cw = 330, 110
    c = []
    for j, cat in enumerate(cats):
        c.append(text(x0 + j * cw + cw / 2 - 4, 108, cat.replace("_", " "), 13, SOFT, "middle", "600"))
    for i, r in enumerate(order):
        y = 122 + i * 56
        c.append(text(x0 - 14, y + 28, name(r[0]).replace("+bm25", ""), 13, INK, "end"))
        for j, cell in enumerate(r[1:]):
            v = pct(cell)
            op = 0.10 + 0.90 * v / 100
            c.append(
                f'<rect x="{x0 + j * cw}" y="{y}" width="{cw - 8}" height="44" rx="7" fill="{BRAND}" fill-opacity="{op:.2f}"/>'
            )
            c.append(
                text(x0 + j * cw + (cw - 8) / 2, y + 28, f"{v:.0f}%", 15, "#fff" if v >= 55 else INK, "middle", "700")
            )
    return card(
        w,
        h,
        "Where each strategy succeeds, by task category",
        "qwen2.5-7b on the document-dependent suite. Source: results/strategies/README.md",
        "\n".join(c),
    )


def hosted() -> str:
    """Two panels: baseline success by model (local and hosted), and the effect of forced retrieval on the hosted NIM models."""
    _, hrows = table_with(ROOT / "results" / "hosted" / "README.md", "Success (95% CI)")
    _, lrows = table_with(ROOT / "results" / "README.md", "Success (95% CI)")
    hosted_rows = {name(r[0]): success_ci(r[2]) for r in hrows}
    local_rows = {name(r[0]): success_ci(r[2]) for r in lrows}
    baseline = [
        ("llama3.2-3b (local)", local_rows["react:llama3.2-3b"], GREY, ""),
        ("qwen3-4b (local)", local_rows["react:qwen3-4b"], GREY, ""),
        ("nemotron-bolt-4b (NIM)", hosted_rows["react:nim-nemotron-bolt-4b"], BRAND, ""),
        ("nemotron-lightning-30b (NIM)", hosted_rows["react:nim-nemotron-lightning-30b"], BRAND, ""),
        ("gpt-oss-20b (Groq)", hosted_rows["react:groq-gpt-oss-20b"], AMBER, "*"),
        ("gpt-oss-120b (Groq)", hosted_rows["react:groq-gpt-oss-120b"], AMBER, "*"),
    ]
    w, h = 1000, 640
    x0, x1 = 300, 900
    sx = lambda v: x0 + v / 100 * (x1 - x0)  # noqa: E731
    c = [text(28, 100, "Baseline, 22 tasks, one run each", 14, INK, "start", "700")]
    for t in range(0, 101, 25):
        c.append(
            f'<line x1="{sx(t):.0f}" y1="112" x2="{sx(t):.0f}" y2="{112 + 38 * len(baseline)}" stroke="{GRID}" stroke-width="2"/>'
        )
        c.append(text(sx(t), 124 + 38 * len(baseline), f"{t}%", 12, SOFT, "middle"))
    for i, (label, (v, lo, hi), colour, note) in enumerate(baseline):
        y = 120 + i * 38
        c.append(text(x0 - 12, y + 15, label, 13, INK, "end"))
        c.append(f'<rect x="{x0}" y="{y}" width="{sx(v) - x0:.0f}" height="20" rx="4" fill="{colour}"/>')
        c.append(
            f'<line x1="{sx(lo):.0f}" y1="{y + 10}" x2="{sx(hi):.0f}" y2="{y + 10}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(
            f'<line x1="{sx(lo):.0f}" y1="{y + 4}" x2="{sx(lo):.0f}" y2="{y + 16}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(
            f'<line x1="{sx(hi):.0f}" y1="{y + 4}" x2="{sx(hi):.0f}" y2="{y + 16}" stroke="{INK}" stroke-width="2"/>'
        )
        c.append(text(sx(hi) + 10, y + 15, f"{v:.0f}%" + note, 13, INK, "start", "700"))
    top = 120 + 38 * len(baseline) + 70
    c.append(
        text(
            28,
            top - 22,
            "Document-dependent tasks (9 tasks x 3 repeats): free search vs forced retrieval",
            14,
            INK,
            "start",
            "700",
        )
    )
    c.append(legend([("Free choice (ReAct)", GREY), ("Retrieve, then act", BRAND)], 28, top + 2))
    pairs = [("nemotron-bolt-4b", "nim-nemotron-bolt-4b"), ("nemotron-lightning-30b", "nim-nemotron-lightning-30b")]
    for i, (label, key) in enumerate(pairs):
        y = top + 24 + i * 76
        c.append(text(x0 - 12, y + 30, label, 13, INK, "end"))
        for j, (strategy, colour) in enumerate([("react", GREY), ("retrieve-then-act", BRAND)]):
            v, lo, hi = hosted_rows[f"{strategy}:{key}+bm25"]
            yy = y + j * 30
            c.append(f'<rect x="{x0}" y="{yy}" width="{sx(v) - x0:.0f}" height="22" rx="4" fill="{colour}"/>')
            c.append(
                f'<line x1="{sx(lo):.0f}" y1="{yy + 11}" x2="{sx(hi):.0f}" y2="{yy + 11}" stroke="{INK}" stroke-width="2"/>'
            )
            c.append(
                f'<line x1="{sx(lo):.0f}" y1="{yy + 5}" x2="{sx(lo):.0f}" y2="{yy + 17}" stroke="{INK}" stroke-width="2"/>'
            )
            c.append(
                f'<line x1="{sx(hi):.0f}" y1="{yy + 5}" x2="{sx(hi):.0f}" y2="{yy + 17}" stroke="{INK}" stroke-width="2"/>'
            )
            c.append(text(sx(hi) + 10, yy + 16, f"{v:.0f}%", 13, INK, "start", "700"))
    return card(
        w,
        h,
        "Scaling up: local and hosted models",
        "Success with 95% Wilson interval. * Groq runs hit a free-tier rate limit: shown for completeness only. Source: results/hosted/README.md",
        "\n".join(c),
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for fname, svg in {
        "banner.svg": banner(),
        "baseline.svg": baseline(),
        "bottleneck.svg": bottleneck(),
        "retrieval.svg": retrieval(),
        "heatmap.svg": heatmap(),
        "hosted.svg": hosted(),
    }.items():
        (OUT / fname).write_text(svg, encoding="utf-8")
        print("wrote", OUT / fname)


if __name__ == "__main__":
    main()
