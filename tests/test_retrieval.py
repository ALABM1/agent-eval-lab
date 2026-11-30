"""Retrieval: chunking, tokenizer, BM25, RRF, embedders, cache, hybrid search, tool-log parsing."""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from agent_eval_lab.retrieval import (
    BM25Index,
    EmbeddingCache,
    EmbedKind,
    HashingEmbedder,
    Passage,
    RetrievalError,
    Retriever,
    builtin_corpora,
    chunk_markdown,
    cosine,
    load_corpus,
    retrieved_ids,
    rrf,
    search_payload,
    tokenize,
)
from agent_eval_lab.trajectory import ToolCallRecord

DOC = """# Supplier contract: Example

Intro paragraph about the supplier.

## Pack size

Items ship in packs of 4.

## Lead times

Five business days.
"""


def test_chunking_gives_stable_one_based_ids_with_headings() -> None:
    passages = chunk_markdown("example", DOC)
    assert [p.id for p in passages] == ["example#1", "example#2", "example#3"]
    assert passages[0].section == "Overview" and passages[1].section == "Pack size"
    assert all(p.title == "Supplier contract: Example" for p in passages)
    assert passages[1].text == "Items ship in packs of 4."
    assert chunk_markdown("example", DOC) == passages  # deterministic


def test_long_sections_are_split_on_paragraphs() -> None:
    para = " ".join(["word"] * 50)
    doc = "# T\n\n## Big\n\n" + "\n\n".join([para] * 5)
    passages = chunk_markdown("big", doc, max_words=120)
    assert len(passages) == 3
    assert all(len(p.text.split()) <= 120 for p in passages)


def test_tokenizer_keeps_sku_codes_and_their_parts() -> None:
    toks = tokenize("Order 6 MON-24-FHD monitors, in packs!")
    assert {"mon-24-fhd", "mon", "24", "fhd", "monitor", "pack", "order", "6"} <= set(toks)
    assert "in" not in toks


def test_builtin_corpus_loads_with_unique_ids() -> None:
    assert "warehouse-docs" in builtin_corpora()
    passages = load_corpus("warehouse-docs")
    ids = [p.id for p in passages]
    assert len(ids) == len(set(ids))
    assert len({p.doc_id for p in passages}) == 20
    assert all(p.text for p in passages)


def test_unknown_corpus_is_a_clear_error() -> None:
    with pytest.raises(RetrievalError, match="No built-in corpus"):
        load_corpus("no-such-corpus")


def test_corpus_can_be_a_directory(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text(DOC, encoding="utf-8")
    assert [p.id for p in load_corpus(str(tmp_path))][:1] == ["a#1"]
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(RetrievalError, match="no Markdown"):
        load_corpus(str(empty))


def _p(pid: str, text: str) -> Passage:
    return Passage(id=pid, doc_id=pid.split("#")[0], title="", section="", text=text)


def test_bm25_ranks_the_matching_passage_first_and_ignores_misses() -> None:
    index = BM25Index(
        [
            _p("a#1", "webcam minimum order quantity of ten units"),
            _p("b#1", "monitor pack size of four"),
            _p("c#1", "returns within thirty days"),
        ]
    )
    ranked = index.rank("minimum order for webcams", limit=5)
    assert ranked[0][0] == 0
    assert all(i != 2 for i, _ in ranked)  # no shared term, no score
    assert index.rank("zebra", limit=5) == []


def test_bm25_rare_terms_weigh_more() -> None:
    index = BM25Index([_p("a#1", "order order pack"), _p("b#1", "order"), _p("c#1", "order")])
    scores = index.scores("pack")
    assert scores[0] > 0 and scores[1] == 0


def test_rrf_matches_the_formula_and_is_deterministic() -> None:
    fused = rrf([["a", "b", "c"], ["b", "a", "d"]], k=60)
    expected = {"a": 1 / 61 + 1 / 62, "b": 1 / 62 + 1 / 61, "c": 1 / 63, "d": 1 / 63}
    assert dict(fused) == pytest.approx(expected)
    assert [x for x, _ in fused] == ["a", "b", "c", "d"]  # ties keep first appearance


async def test_hashing_embedder_is_deterministic_and_normalised() -> None:
    emb = HashingEmbedder(dim=64)
    v1, v2 = await emb.embed(["pack of four monitors", "pack of four monitors"], "document")
    assert v1 == v2
    assert cosine(v1, v1) == pytest.approx(1.0)
    (other,) = await emb.embed(["returns policy thirty days"], "query")
    assert cosine(v1, other) < 0.9


class CountingEmbedder:
    def __init__(self) -> None:
        self.inner = HashingEmbedder(dim=32)
        self.name = "counting"
        self.calls = 0
        self.texts = 0

    async def embed(self, texts: Sequence[str], kind: EmbedKind) -> list[list[float]]:
        self.calls += 1
        self.texts += len(texts)
        return await self.inner.embed(texts, kind)


async def test_cache_embeds_each_text_once_and_persists(tmp_path: Path) -> None:
    emb = CountingEmbedder()
    cache = EmbeddingCache(tmp_path)
    first = await cache.embed(emb, ["a", "b", "a"], "document")
    again = await cache.embed(emb, ["b", "a"], "document")
    assert emb.texts == 2 and emb.calls == 1
    assert again == [first[1], first[0]]
    reloaded = await EmbeddingCache(tmp_path).embed(emb, ["a"], "document")
    assert reloaded == [first[0]] and emb.calls == 1
    assert json.loads((tmp_path / "counting.json").read_text(encoding="utf-8"))
    await cache.embed(emb, ["a"], "query")  # queries and documents are cached separately
    assert emb.calls == 2


async def test_hybrid_search_fuses_bm25_and_dense(tmp_path: Path) -> None:
    emb = CountingEmbedder()
    r = Retriever.from_corpus("warehouse-docs", "hybrid", emb, EmbeddingCache(tmp_path))
    hits = await r.search("minimum order for 4K webcams", k=4)
    assert len(hits) == 4 and len({h.passage.id for h in hits}) == 4
    assert "supplier-visiona#3" in [h.passage.id for h in hits]
    assert hits == sorted(hits, key=lambda h: -h.score)
    calls = emb.calls
    await r.search("minimum order for 4K webcams", k=4)
    assert emb.calls == calls  # corpus and query vectors come from the cache
    assert r.describe()["embedder"] == "counting"


async def test_bm25_finds_the_rule_behind_each_supplier_term() -> None:
    r = Retriever.from_corpus("warehouse-docs", "bm25")
    cases = {
        "webcam minimum order quantity": "supplier-visiona#3",
        "monitor pack size purchase order": "supplier-visiona#2",
        "laptop allocation cap per purchase order": "supplier-nordtech#2",
        "customers on credit hold": "finance-credit-holds#2",
    }
    for query, expected in cases.items():
        assert expected in [h.passage.id for h in await r.search(query, k=4)], query


async def test_retriever_rejects_bad_configurations() -> None:
    with pytest.raises(ValueError, match="needs an embedder"):
        Retriever([_p("a#1", "x")], "hybrid")
    with pytest.raises(ValueError, match="unique"):
        Retriever([_p("a#1", "x"), _p("a#1", "y")], "bm25")
    with pytest.raises(ValueError, match="empty"):
        await Retriever([_p("a#1", "x")], "bm25").search("  ")
    assert not Retriever([_p("a#1", "x")], "none").enabled


async def test_payload_puts_ids_first_and_log_parsing_survives_truncation() -> None:
    r = Retriever.from_corpus("warehouse-docs", "bm25")
    payload = search_payload(r, await r.search("credit hold shipping", k=3))
    text = json.dumps(payload, indent=2)
    assert text.index("passage_ids") < text.index("results")
    log = [
        ToolCallRecord(step=1, name="search_docs", args={}, ok=True, result=text[:200]),
        ToolCallRecord(step=2, name="search_docs", args={}, ok=False, result='{"passage_ids": ["x#1"]}'),
        ToolCallRecord(step=3, name="get_budget", args={}, ok=True, result='{"passage_ids": ["y#1"]}'),
        ToolCallRecord(step=4, name="search_docs", args={}, ok=True, result=text),
    ]
    assert retrieved_ids(log) == payload["passage_ids"]
