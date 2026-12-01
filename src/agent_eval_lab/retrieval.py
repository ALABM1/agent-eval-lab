"""Retrieval over a document corpus: chunking, BM25, dense embeddings and Reciprocal Rank Fusion.

The agent reaches this module through the ``search_docs`` MCP tool. Three modes are compared on
identical tasks:

- ``none``: no document tool at all (the baseline: the agent must act without the policies);
- ``bm25``: lexical search, pure Python, deterministic;
- ``hybrid``: BM25 and dense embeddings fused with Reciprocal Rank Fusion (RRF).

Passages have stable ids (``<doc_id>#<n>``) so that tasks can name the passages a correct
solution needs (``required_passages``) and agents can cite them in their report. Retrieval
quality and citation faithfulness are then scored from the tool log, with no LLM judge.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from agent_eval_lab.trajectory import ToolCallRecord

RetrievalMode = Literal["none", "bm25", "hybrid"]
EmbedKind = Literal["query", "document"]

DEFAULT_CORPUS = "warehouse-docs"
DEFAULT_CACHE_DIR = Path(".cache/embeddings")
SEARCH_TOOL = "search_docs"
PASSAGE_ID = re.compile(r"[a-z0-9][a-z0-9-]*#\d+")


class RetrievalError(RuntimeError):
    """The corpus or the embedding endpoint could not be used."""


# ----------------------------------------------------------------------------- passages
@dataclass(frozen=True)
class Passage:
    id: str
    doc_id: str
    title: str
    section: str
    text: str

    @property
    def indexed_text(self) -> str:
        """What the index sees: the body with its document title and section heading."""
        return f"{self.title}. {self.section}. {self.text}"


def chunk_markdown(doc_id: str, markdown: str, max_words: int = 180) -> list[Passage]:
    """Split one Markdown document into passages, one per ``## `` section (plus the intro).

    Ids are ``<doc_id>#1``, ``<doc_id>#2``... in document order, so they stay stable as long as
    the document's sections do not move. A section longer than ``max_words`` is split on
    paragraph boundaries.
    """
    title = doc_id
    sections: list[tuple[str, list[str]]] = [("Overview", [])]
    for line in markdown.splitlines():
        if line.startswith("# ") and title == doc_id and not any(body for _, body in sections):
            title = line[2:].strip()
        elif line.startswith("## "):
            sections.append((line[3:].strip(), []))
        else:
            sections[-1][1].append(line)
    passages: list[Passage] = []
    for heading, lines in sections:
        paragraphs = [" ".join(p.split()) for p in "\n".join(lines).split("\n\n")]
        paragraphs = [p for p in paragraphs if p]
        for body in _pack(paragraphs, max_words):
            passages.append(
                Passage(
                    id=f"{doc_id}#{len(passages) + 1}",
                    doc_id=doc_id,
                    title=title,
                    section=heading,
                    text=body,
                )
            )
    return passages


def _pack(paragraphs: list[str], max_words: int) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    for p in paragraphs:
        if current and len(" ".join([*current, p]).split()) > max_words:
            chunks.append(" ".join(current))
            current = []
        current.append(p)
    if current:
        chunks.append(" ".join(current))
    return chunks


def corpus_dir(name_or_path: str) -> Path:
    path = Path(name_or_path)
    if path.is_dir():
        return path
    ref = resources.files("agent_eval_lab.corpora") / name_or_path
    if not ref.is_dir():
        raise RetrievalError(f"No built-in corpus named {name_or_path!r} and no such directory")
    return Path(str(ref))


def load_corpus(name_or_path: str = DEFAULT_CORPUS) -> list[Passage]:
    """Load every ``*.md`` file of a corpus (built-in name or directory), sorted by file name."""
    folder = corpus_dir(name_or_path)
    files = sorted(folder.glob("*.md"))
    if not files:
        raise RetrievalError(f"Corpus {name_or_path!r} has no Markdown documents")
    passages: list[Passage] = []
    for f in files:
        passages.extend(chunk_markdown(f.stem, f.read_text(encoding="utf-8")))
    return passages


def builtin_corpora() -> list[str]:
    root = resources.files("agent_eval_lab.corpora")
    return sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))


# ----------------------------------------------------------------------------- BM25
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "its",
        "may",
        "must",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "so",
        "such",
        "that",
        "the",
        "their",
        "them",
        "they",
        "this",
        "to",
        "us",
        "was",
        "we",
        "what",
        "when",
        "which",
        "who",
        "will",
        "with",
        "you",
        "your",
    ]
)


def tokenize(text: str) -> list[str]:
    """Lower-case tokens without stop words. Hyphenated codes keep both forms
    ('MON-24-FHD' -> 'mon-24-fhd', 'mon', '24', 'fhd'), and a light plural stem maps
    'packs' to 'pack'."""
    out: list[str] = []
    for raw in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()):
        parts = raw.split("-")
        for tok in [raw, *parts] if len(parts) > 1 else [raw]:
            if tok in _STOP:
                continue
            if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
                tok = tok[:-1]
            out.append(tok)
    return out


class BM25Index:
    """Okapi BM25 over passages (k1=1.5, b=0.75 by default)."""

    def __init__(self, passages: Sequence[Passage], k1: float = 1.5, b: float = 0.75) -> None:
        self.passages = list(passages)
        self.k1, self.b = k1, b
        self._tf = [Counter(tokenize(p.indexed_text)) for p in self.passages]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = (sum(self._len) / len(self._len)) if self._len else 0.0
        df: Counter[str] = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(self.passages)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = tokenize(query)
        out = []
        for tf, length in zip(self._tf, self._len, strict=True):
            s = 0.0
            for t in terms:
                f = tf.get(t, 0)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * length / (self._avg or 1.0))
                    s += self._idf[t] * f * (self.k1 + 1) / norm
            out.append(s)
        return out

    def rank(self, query: str, limit: int) -> list[tuple[int, float]]:
        """Indices of the best passages with a positive score, best first (ties by corpus order)."""
        scored = [(i, s) for i, s in enumerate(self.scores(query)) if s > 0]
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored[:limit]


# ----------------------------------------------------------------------------- embeddings
class Embedder(Protocol):
    name: str

    async def embed(self, texts: Sequence[str], kind: EmbedKind) -> list[list[float]]: ...


def _normalise(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


class HashingEmbedder:
    """Deterministic bag-of-features embedder (tokens and character trigrams hashed into a
    fixed-size signed vector). No model, no network: it keeps the hybrid path testable in CI.
    It is a stand-in for tests, not a semantic model."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        feats: list[str] = []
        for tok in tokenize(text):
            feats.append(tok)
            padded = f"#{tok}#"
            feats.extend(padded[i : i + 3] for i in range(len(padded) - 2))
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        return _normalise(vec)

    async def embed(self, texts: Sequence[str], kind: EmbedKind) -> list[list[float]]:
        return [self._vector(t) for t in texts]


class EmbeddingSpec(BaseModel):
    """How to reach an OpenAI-compatible ``/v1/embeddings`` endpoint (e.g. Ollama)."""

    name: str = Field(default="nomic-embed-text", description="Label used in results and in the cache file name")
    model: str = "nomic-embed-text"
    base_url: str = "http://localhost:11434/v1"
    api_key_env: str | None = None
    query_prefix: str = Field(default="search_query: ", description="nomic-embed-text expects task prefixes")
    document_prefix: str = "search_document: "
    batch_size: int = Field(default=32, ge=1)
    timeout_s: float = 60.0
    max_retries: int = 2


class OpenAICompatibleEmbedder:
    def __init__(self, spec: EmbeddingSpec) -> None:
        from openai import AsyncOpenAI

        api_key = os.environ.get(spec.api_key_env, "") if spec.api_key_env else ""
        if spec.api_key_env and not api_key:
            raise RetrievalError(f"Environment variable {spec.api_key_env} is not set for embedder {spec.name}")
        self.name = spec.name
        self._spec = spec
        self._client = AsyncOpenAI(
            base_url=spec.base_url,
            api_key=api_key or "not-needed",
            timeout=spec.timeout_s,
            max_retries=spec.max_retries,
        )

    async def embed(self, texts: Sequence[str], kind: EmbedKind) -> list[list[float]]:
        from openai import OpenAIError

        prefix = self._spec.query_prefix if kind == "query" else self._spec.document_prefix
        out: list[list[float]] = []
        for start in range(0, len(texts), self._spec.batch_size):
            batch = [prefix + t for t in texts[start : start + self._spec.batch_size]]
            try:
                resp = await self._client.embeddings.create(model=self._spec.model, input=batch)
            except OpenAIError as exc:
                raise RetrievalError(f"embedding endpoint failed: {type(exc).__name__}: {exc}") from exc
            out.extend(_normalise([float(v) for v in d.embedding]) for d in sorted(resp.data, key=lambda d: d.index))
        if len(out) != len(texts):
            raise RetrievalError(f"embedding endpoint returned {len(out)} vectors for {len(texts)} inputs")
        return out


class EmbeddingCache:
    """On-disk cache, one JSON file per embedder, keyed by a hash of (kind, text)."""

    def __init__(self, directory: Path = DEFAULT_CACHE_DIR) -> None:
        self.directory = directory
        self._data: dict[str, dict[str, list[float]]] = {}

    def _file(self, embedder: str) -> Path:
        return self.directory / (re.sub(r"[^A-Za-z0-9_.-]+", "_", embedder) + ".json")

    def _table(self, embedder: str) -> dict[str, list[float]]:
        if embedder not in self._data:
            f = self._file(embedder)
            self._data[embedder] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        return self._data[embedder]

    @staticmethod
    def key(kind: EmbedKind, text: str) -> str:
        return hashlib.sha256(f"{kind}\x00{text}".encode()).hexdigest()

    async def embed(self, embedder: Embedder, texts: Sequence[str], kind: EmbedKind) -> list[list[float]]:
        table = self._table(embedder.name)
        missing = [t for t in dict.fromkeys(texts) if self.key(kind, t) not in table]
        if missing:
            for text, vec in zip(missing, await embedder.embed(missing, kind), strict=True):
                table[self.key(kind, text)] = vec
            self._persist(embedder.name, table)
        return [table[self.key(kind, t)] for t in texts]

    def _persist(self, embedder: str, table: dict[str, list[float]]) -> None:
        """Atomic write (temp file + replace), retried: on Windows a scanner or another reader can
        hold the file for a moment, and a half-written cache would poison every later run."""
        import time as _time

        self.directory.mkdir(parents=True, exist_ok=True)
        target = self._file(embedder)
        tmp = target.with_suffix(f".{os.getpid()}.tmp")
        for attempt in range(5):
            try:
                tmp.write_text(json.dumps(table), encoding="utf-8")
                os.replace(tmp, target)
                return
            except OSError:
                if attempt == 4:
                    tmp.unlink(missing_ok=True)
                    raise
                _time.sleep(0.2 * 2**attempt)


# ----------------------------------------------------------------------------- fusion
def rrf(rankings: Iterable[Sequence[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion: score(d) = sum over rankings of 1 / (k + rank(d)), rank from 1.
    Ties are broken by first appearance, so the result is deterministic."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    order = {item: i for i, item in enumerate(scores)}
    return sorted(scores.items(), key=lambda x: (-x[1], order[x[0]]))


# ----------------------------------------------------------------------------- retriever
@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


class SearchPipeline(Protocol):
    """A composed retrieval pipeline (see :mod:`agent_eval_lab.pipeline`)."""

    name: str

    async def prepare(self) -> None: ...

    async def search(self, query: str, k: int = 4) -> list[Hit]: ...


class Retriever:
    """Search a corpus in one of three modes. Read-only, so one instance is shared by every
    sandbox of a run. ``prepare()`` embeds the corpus once (hybrid only, cached on disk).

    With a ``pipeline`` (v0.3), searches are delegated to it and runs are labelled with the
    pipeline name instead of the mode; ``mode`` must then be ``bm25`` or ``hybrid`` (any
    enabled mode), and only says that the ``search_docs`` tool is exposed."""

    def __init__(
        self,
        passages: Sequence[Passage],
        mode: RetrievalMode = "bm25",
        embedder: Embedder | None = None,
        cache: EmbeddingCache | None = None,
        *,
        corpus: str = "custom",
        rrf_k: int = 60,
        candidates: int = 20,
        pipeline: SearchPipeline | None = None,
    ) -> None:
        self.pipeline = pipeline
        if pipeline is not None and mode == "none":
            raise ValueError("a retrieval pipeline needs an enabled mode")
        if mode == "hybrid" and embedder is None and pipeline is None:
            raise ValueError("hybrid retrieval needs an embedder")
        ids = [p.id for p in passages]
        if len(ids) != len(set(ids)):
            raise ValueError("passage ids must be unique")
        self.passages = list(passages)
        self.mode: RetrievalMode = mode
        self.corpus = corpus
        self.embedder = embedder
        self.cache = cache or EmbeddingCache()
        self.rrf_k, self.candidates = rrf_k, candidates
        self._by_id = {p.id: p for p in self.passages}
        self._bm25 = BM25Index(self.passages)
        self._doc_vectors: list[list[float]] | None = None

    @classmethod
    def from_corpus(
        cls,
        corpus: str = DEFAULT_CORPUS,
        mode: RetrievalMode = "bm25",
        embedder: Embedder | None = None,
        cache: EmbeddingCache | None = None,
    ) -> Retriever:
        return cls(load_corpus(corpus), mode, embedder, cache, corpus=corpus)

    @property
    def enabled(self) -> bool:
        return self.mode != "none"

    @property
    def label(self) -> str:
        """Name used in run labels: the mode (v0.2), or the pipeline name (v0.3)."""
        return self.pipeline.name if self.pipeline is not None else self.mode

    @property
    def ids(self) -> set[str]:
        return set(self._by_id)

    def get(self, passage_id: str) -> Passage | None:
        return self._by_id.get(passage_id)

    def describe(self) -> dict[str, object]:
        return {
            "corpus": self.corpus,
            "mode": self.mode,
            "passages": len(self.passages),
            "documents": len({p.doc_id for p in self.passages}),
            "embedder": self.embedder.name if self.embedder and self.mode == "hybrid" else None,
            "pipeline": self.pipeline.name if self.pipeline is not None else None,
        }

    async def prepare(self) -> None:
        if self.pipeline is not None:
            await self.pipeline.prepare()
            return
        if self.mode == "hybrid" and self._doc_vectors is None:
            assert self.embedder is not None
            texts = [p.indexed_text for p in self.passages]
            self._doc_vectors = await self.cache.embed(self.embedder, texts, "document")

    async def search(self, query: str, k: int = 4) -> list[Hit]:
        if not query.strip():
            raise ValueError("query must not be empty")
        k = max(1, k)
        if self.pipeline is not None:
            return await self.pipeline.search(query, k)
        lexical = self._bm25.rank(query, self.candidates)
        if self.mode != "hybrid":
            return [Hit(self.passages[i], round(s, 4)) for i, s in lexical[:k]]
        await self.prepare()
        assert self.embedder is not None and self._doc_vectors is not None
        (qvec,) = await self.cache.embed(self.embedder, [query], "query")
        dense = sorted(((i, cosine(qvec, v)) for i, v in enumerate(self._doc_vectors)), key=lambda x: (-x[1], x[0]))[
            : self.candidates
        ]
        fused = rrf([[self.passages[i].id for i, _ in lexical], [self.passages[i].id for i, _ in dense]], k=self.rrf_k)
        return [Hit(self._by_id[pid], round(s, 6)) for pid, s in fused[:k]]


def search_payload(retriever: Retriever, hits: Sequence[Hit]) -> dict[str, object]:
    """Tool output. ``passage_ids`` comes first so the ids survive any truncation of the
    tool log, which is where retrieval recall and citations are scored from."""
    return {
        "passage_ids": [h.passage.id for h in hits],
        "mode": retriever.mode,
        "results": [
            {"id": h.passage.id, "title": h.passage.title, "section": h.passage.section, "text": h.passage.text}
            for h in hits
        ],
    }


def retrieved_ids(log: Sequence[ToolCallRecord]) -> list[str]:
    """Passage ids returned to the agent by successful ``search_docs`` calls, in order, deduplicated."""
    seen: dict[str, None] = {}
    for call in log:
        if call.name != SEARCH_TOOL or not call.ok:
            continue
        match = re.search(r'"passage_ids"\s*:\s*\[([^\]]*)\]', call.result)
        if match:
            for pid in PASSAGE_ID.findall(match.group(1)):
                seen.setdefault(pid, None)
    return list(seen)
