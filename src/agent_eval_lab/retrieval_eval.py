"""Retrieval-only evaluation: no agent, no LLM judge, binary relevance from a versioned query set.

Metrics, for one query with relevant set R and the top-k retrieved list L:

- ``recall@k`` = |R ∩ L| / |R| (the "context recall" of a RAG system, from passage ids);
- ``precision@k`` = |R ∩ L| / k (the "context precision", without a judge);
- ``hit@k`` = 1 if R ∩ L is not empty;
- ``MRR`` = 1 / rank of the first relevant passage (0 if none in the top k);
- ``nDCG@k`` with binary gains, normalised by the ideal ranking of |R| relevant passages.

Every number is averaged over queries, and can be split by query style.
"""

from __future__ import annotations

import math
import statistics
import time
from collections import defaultdict
from collections.abc import Sequence
from importlib import resources
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from agent_eval_lab.pipeline import RetrievalPipeline

DEFAULT_EVALSET = "warehouse-docs-queries-v1"


class EvalQuery(BaseModel):
    id: str
    task: str
    style: str
    query: str
    relevant: list[str] = Field(min_length=1)


class EvalSet(BaseModel):
    name: str
    version: str
    corpus: str
    description: str = ""
    queries: list[EvalQuery]

    def unknown_ids(self, corpus_ids: set[str]) -> dict[str, list[str]]:
        bad = {q.id: [p for p in q.relevant if p not in corpus_ids] for q in self.queries}
        return {k: v for k, v in bad.items() if v}


def load_evalset(name_or_path: str = DEFAULT_EVALSET) -> EvalSet:
    path = Path(name_or_path)
    if path.suffix in (".yaml", ".yml") and path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        ref = resources.files("agent_eval_lab.evalsets") / f"{name_or_path}.yaml"
        if not ref.is_file():
            raise FileNotFoundError(f"No evaluation set named {name_or_path!r}")
        text = ref.read_text(encoding="utf-8")
    return EvalSet.model_validate(yaml.safe_load(text))


# ----------------------------------------------------------------------------- per-query metrics
def recall_at_k(relevant: Sequence[str], got: Sequence[str]) -> float:
    return sum(1 for r in relevant if r in got) / len(relevant)


def precision_at_k(relevant: Sequence[str], got: Sequence[str], k: int) -> float:
    return sum(1 for g in got[:k] if g in relevant) / k


def reciprocal_rank(relevant: Sequence[str], got: Sequence[str]) -> float:
    for i, g in enumerate(got, start=1):
        if g in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(relevant: Sequence[str], got: Sequence[str], k: int) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, g in enumerate(got[:k], start=1) if g in relevant)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return dcg / ideal if ideal else 0.0


class QueryResult(BaseModel):
    query_id: str
    style: str
    retrieved: list[str]
    recall: float
    precision: float
    hit: float
    rr: float
    ndcg: float


class ConfigResult(BaseModel):
    config: str
    k: int
    queries: int
    recall: float
    precision: float
    hit_rate: float
    mrr: float
    ndcg: float
    by_style: dict[str, float] = Field(description="Mean recall@k per query style")
    mean_latency_ms: float
    per_query: list[QueryResult]


async def evaluate(pipeline: RetrievalPipeline, evalset: EvalSet, k: int = 4) -> ConfigResult:
    await pipeline.prepare()
    rows: list[QueryResult] = []
    latencies: list[float] = []
    for q in evalset.queries:
        started = time.perf_counter()
        hits = await pipeline.search(q.query, k)
        latencies.append((time.perf_counter() - started) * 1000)
        got = [h.passage.id for h in hits]
        rows.append(
            QueryResult(
                query_id=q.id,
                style=q.style,
                retrieved=got,
                recall=recall_at_k(q.relevant, got),
                precision=precision_at_k(q.relevant, got, k),
                hit=1.0 if recall_at_k(q.relevant, got) > 0 else 0.0,
                rr=reciprocal_rank(q.relevant, got),
                ndcg=ndcg_at_k(q.relevant, got, k),
            )
        )
    styles: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        styles[r.style].append(r.recall)
    return ConfigResult(
        config=pipeline.name,
        k=k,
        queries=len(rows),
        recall=statistics.fmean(r.recall for r in rows),
        precision=statistics.fmean(r.precision for r in rows),
        hit_rate=statistics.fmean(r.hit for r in rows),
        mrr=statistics.fmean(r.rr for r in rows),
        ndcg=statistics.fmean(r.ndcg for r in rows),
        by_style={s: statistics.fmean(v) for s, v in sorted(styles.items())},
        mean_latency_ms=statistics.fmean(latencies),
        per_query=rows,
    )


def to_markdown(results: Sequence[ConfigResult], evalset: EvalSet, embedder: str | None) -> str:
    if not results:
        return "_No results._\n"
    k = results[0].k
    styles = sorted({s for r in results for s in r.by_style})
    lines = [
        f"Evaluation set {evalset.name} v{evalset.version} ({results[0].queries} queries, corpus {evalset.corpus}), "
        f"k = {k}" + (f", embedder {embedder}" if embedder else "") + ".",
        "",
        f"| Pipeline | Recall@{k} | Precision@{k} | Hit@{k} | MRR | nDCG@{k} | "
        + " | ".join(f"Recall ({s})" for s in styles)
        + " | Latency |",
        "|---|---:|---:|---:|---:|---:|" + "---:|" * len(styles) + "---:|",
    ]
    for r in results:
        lines.append(
            f"| `{r.config}` | {100 * r.recall:.0f}% | {100 * r.precision:.0f}% | {100 * r.hit_rate:.0f}% "
            f"| {r.mrr:.2f} | {r.ndcg:.2f} | "
            + " | ".join(f"{100 * r.by_style.get(s, 0.0):.0f}%" for s in styles)
            + f" | {r.mean_latency_ms:.0f} ms |"
        )
    return "\n".join(lines) + "\n"
