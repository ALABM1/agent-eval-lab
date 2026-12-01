"""Composable retrieval pipeline (v0.3).

The v0.2 :class:`~agent_eval_lab.retrieval.Retriever` hard-codes three modes. This module splits
retrieval into small typed stages so that each one can be swapped and measured on its own:

    query --> QueryTransformer --> [CandidateSource ...] --> Fusion --> Reranker --> top k

- ``CandidateSource``: BM25 (sparse) or embeddings (dense), each over either the passage body
  alone or the body prefixed with its document title and section ("contextual" indexing).
- ``Fusion``: Reciprocal Rank Fusion over every (query variant x source) ranking.
- ``Reranker``: identity, or Maximal Marginal Relevance (MMR) over embeddings.
- ``QueryTransformer``: identity, or an LLM that rewrites the request into short search queries.

A :class:`PipelineConfig` names one combination. The presets ``bm25`` and ``hybrid`` reproduce
the v0.2 modes exactly (a test checks it), so results stay comparable across versions.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from agent_eval_lab.llm import ChatModel
from agent_eval_lab.retrieval import (
    BM25Index,
    Embedder,
    EmbeddingCache,
    Hit,
    Passage,
    cosine,
    rrf,
)

SourceKind = Literal["bm25", "dense"]


def index_text(p: Passage, contextual: bool) -> str:
    """Text a source indexes: the body alone, or the body with its document title and section
    heading in front ("contextual retrieval": a passage that says "the minimum is 10 units" is
    findable by the supplier and product it belongs to)."""
    return p.indexed_text if contextual else p.text


# ----------------------------------------------------------------------------- stage protocols
class CandidateSource(Protocol):
    name: str

    async def prepare(self) -> None: ...

    async def retrieve(self, query: str, n: int) -> list[str]:
        """Passage ids, best first, at most ``n``."""
        ...


class Reranker(Protocol):
    name: str

    async def rerank(self, query: str, ids: Sequence[str], k: int) -> list[str]: ...


class QueryTransformer(Protocol):
    name: str

    async def transform(self, query: str) -> list[str]:
        """Query variants to search. The first one is always the original query."""
        ...


# ----------------------------------------------------------------------------- sources
class BM25Source:
    def __init__(self, passages: Sequence[Passage], contextual: bool = True) -> None:
        self.name = "bm25" if contextual else "bm25-plain"
        self._ids = [p.id for p in passages]
        self._index = BM25Index([_with_text(p, index_text(p, contextual)) for p in passages])

    async def prepare(self) -> None:
        return None

    async def retrieve(self, query: str, n: int) -> list[str]:
        return [self._ids[i] for i, _ in self._index.rank(query, n)]


class DenseSource:
    """Cosine similarity between the query embedding and every passage embedding."""

    def __init__(
        self, passages: Sequence[Passage], embedder: Embedder, cache: EmbeddingCache, contextual: bool = True
    ) -> None:
        self.name = "dense" if contextual else "dense-plain"
        self._passages = list(passages)
        self._texts = [index_text(p, contextual) for p in passages]
        self.embedder, self.cache = embedder, cache
        self._vectors: list[list[float]] | None = None

    async def prepare(self) -> None:
        if self._vectors is None:
            self._vectors = await self.cache.embed(self.embedder, self._texts, "document")

    async def vectors(self) -> dict[str, list[float]]:
        await self.prepare()
        assert self._vectors is not None
        return {p.id: v for p, v in zip(self._passages, self._vectors, strict=True)}

    async def retrieve(self, query: str, n: int) -> list[str]:
        await self.prepare()
        assert self._vectors is not None
        (q,) = await self.cache.embed(self.embedder, [query], "query")
        ranked = sorted(((i, cosine(q, v)) for i, v in enumerate(self._vectors)), key=lambda x: (-x[1], x[0]))
        return [self._passages[i].id for i, _ in ranked[:n]]


def _with_text(p: Passage, text: str) -> Passage:
    """A passage whose ``indexed_text`` is exactly ``text`` (BM25Index indexes ``indexed_text``)."""
    return Passage(id=p.id, doc_id=p.doc_id, title="", section="", text=text) if text != p.indexed_text else p


# ----------------------------------------------------------------------------- rerankers
class IdentityReranker:
    name = "none"

    async def rerank(self, query: str, ids: Sequence[str], k: int) -> list[str]:
        return list(ids[:k])


class MMRReranker:
    """Maximal Marginal Relevance: pick, one at a time, the candidate that maximises
    ``lam * sim(query, d) - (1 - lam) * max sim(d, already picked)``. It trades a little
    relevance for less redundancy (two near-identical contract clauses take one slot)."""

    def __init__(self, dense: DenseSource, lam: float = 0.7) -> None:
        if not 0.0 <= lam <= 1.0:
            raise ValueError("MMR lambda must be in [0, 1]")
        self.name = f"mmr{lam:g}"
        self.dense, self.lam = dense, lam

    async def rerank(self, query: str, ids: Sequence[str], k: int) -> list[str]:
        vectors = await self.dense.vectors()
        (q,) = await self.dense.cache.embed(self.dense.embedder, [query], "query")
        pool = [i for i in ids if i in vectors]
        picked: list[str] = []
        while pool and len(picked) < k:
            best = max(
                pool,
                key=lambda d: (
                    self.lam * cosine(q, vectors[d])
                    - (1 - self.lam) * max((cosine(vectors[d], vectors[p]) for p in picked), default=0.0),
                    -ids.index(d),
                ),
            )
            picked.append(best)
            pool.remove(best)
        return picked


# ----------------------------------------------------------------------------- query transformers
class IdentityQuery:
    name = "none"

    async def transform(self, query: str) -> list[str]:
        return [query]


REWRITE_PROMPT = """You turn a request made to a warehouse operations agent into short search queries for the company's documents (supplier contracts, purchasing, shipping, cancellation and returns policies, customer accounts).
Write up to {n} queries, one per line, no numbering, no explanation. Each query names the product, supplier, customer or policy that a rule about this request would mention."""


class LLMQueryRewriter:
    """Query rewriting / decomposition with a chat model. The original query is always kept,
    so a rewriter that returns nothing useful degrades to the plain pipeline."""

    def __init__(self, model: ChatModel, n: int = 3) -> None:
        self.model, self.n = model, n
        self.name = f"rewrite:{model.name}"
        self._memo: dict[str, list[str]] = {}

    async def transform(self, query: str) -> list[str]:
        if query not in self._memo:
            turn = await self.model.complete(
                [
                    {"role": "system", "content": REWRITE_PROMPT.format(n=self.n)},
                    {"role": "user", "content": query},
                ],
                [],
            )
            self._memo[query] = parse_rewrites(turn.content, query, self.n)
        return self._memo[query]


def parse_rewrites(text: str, original: str, n: int) -> list[str]:
    """Original query first, then up to ``n`` distinct non-empty lines (bullets and numbers stripped)."""
    out = [original]
    for line in text.splitlines():
        q = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip('"')
        if q and q.lower() not in {o.lower() for o in out}:
            out.append(q)
        if len(out) > n:
            break
    return out


# ----------------------------------------------------------------------------- pipeline
class PipelineConfig(BaseModel):
    """One retrieval configuration. Presets in :data:`PRESETS`."""

    name: str
    sources: list[SourceKind] = Field(default=["bm25"], min_length=1)
    contextual: bool = Field(default=True, description="Prefix document title and section before indexing")
    candidates: int = Field(default=20, ge=1, description="Ranked ids taken from each source before fusion")
    rrf_k: int = Field(default=60, ge=1)
    mmr: bool = False
    mmr_lambda: float = 0.7
    rewrite: bool = Field(default=False, description="LLM query rewriting (needs a rewrite model)")

    @property
    def needs_embedder(self) -> bool:
        return "dense" in self.sources or self.mmr


PRESETS: dict[str, PipelineConfig] = {
    c.name: c
    for c in [
        PipelineConfig(name="bm25", sources=["bm25"]),
        PipelineConfig(name="bm25-plain", sources=["bm25"], contextual=False),
        PipelineConfig(name="dense", sources=["dense"]),
        PipelineConfig(name="dense-plain", sources=["dense"], contextual=False),
        PipelineConfig(name="hybrid", sources=["bm25", "dense"]),
        PipelineConfig(name="hybrid-plain", sources=["bm25", "dense"], contextual=False),
        PipelineConfig(name="hybrid-mmr", sources=["bm25", "dense"], mmr=True),
        PipelineConfig(name="bm25-rewrite", sources=["bm25"], rewrite=True),
        PipelineConfig(name="hybrid-rewrite", sources=["bm25", "dense"], rewrite=True),
    ]
}


class RetrievalPipeline:
    def __init__(
        self,
        config: PipelineConfig,
        passages: Sequence[Passage],
        sources: Sequence[CandidateSource],
        reranker: Reranker | None = None,
        transformer: QueryTransformer | None = None,
    ) -> None:
        self.config = config
        self.name = config.name
        self.sources = list(sources)
        self.reranker: Reranker = reranker or IdentityReranker()
        self.transformer: QueryTransformer = transformer or IdentityQuery()
        self._by_id = {p.id: p for p in passages}

    async def prepare(self) -> None:
        for s in self.sources:
            await s.prepare()

    async def search(self, query: str, k: int = 4) -> list[Hit]:
        if not query.strip():
            raise ValueError("query must not be empty")
        k = max(1, k)
        rankings = [
            await s.retrieve(q, self.config.candidates)
            for q in await self.transformer.transform(query)
            for s in self.sources
        ]
        if len(rankings) == 1:
            # Single ranking: keep its order (no fusion), as the v0.2 bm25 mode does.
            ordered = rankings[0]
            scores = {pid: 1.0 / (self.config.rrf_k + r) for r, pid in enumerate(ordered, start=1)}
        else:
            fused = rrf(rankings, k=self.config.rrf_k)
            ordered = [pid for pid, _ in fused]
            scores = dict(fused)
        top = await self.reranker.rerank(query, ordered, k)
        return [Hit(self._by_id[pid], round(scores.get(pid, 0.0), 6)) for pid in top]


def build_pipeline(
    config: PipelineConfig,
    passages: Sequence[Passage],
    embedder: Embedder | None = None,
    cache: EmbeddingCache | None = None,
    rewrite_model: ChatModel | None = None,
) -> RetrievalPipeline:
    """Assemble a pipeline from its config. Raises ValueError when a stage lacks its dependency."""
    if config.needs_embedder and embedder is None:
        raise ValueError(f"pipeline {config.name!r} needs an embedder")
    if config.rewrite and rewrite_model is None:
        raise ValueError(f"pipeline {config.name!r} needs a rewrite model")
    cache = cache or EmbeddingCache()
    dense: DenseSource | None = None
    sources: list[CandidateSource] = []
    for kind in config.sources:
        if kind == "bm25":
            sources.append(BM25Source(passages, config.contextual))
        else:
            assert embedder is not None
            dense = DenseSource(passages, embedder, cache, config.contextual)
            sources.append(dense)
    reranker: Reranker | None = None
    if config.mmr:
        assert embedder is not None
        reranker = MMRReranker(dense or DenseSource(passages, embedder, cache, config.contextual), config.mmr_lambda)
    transformer = LLMQueryRewriter(rewrite_model) if config.rewrite and rewrite_model is not None else None
    return RetrievalPipeline(config, passages, sources, reranker, transformer)
