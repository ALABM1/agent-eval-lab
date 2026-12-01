"""v0.3 retrieval pipeline: stages, presets, equivalence with v0.2 modes, MMR, query rewriting,
and the retrieval-only evaluation set and metrics."""

from pathlib import Path

import pytest

from agent_eval_lab.llm import ScriptedModel
from agent_eval_lab.pipeline import (
    PRESETS,
    BM25Source,
    DenseSource,
    MMRReranker,
    PipelineConfig,
    build_pipeline,
    index_text,
    parse_rewrites,
)
from agent_eval_lab.retrieval import EmbeddingCache, HashingEmbedder, Retriever, load_corpus
from agent_eval_lab.retrieval_eval import (
    evaluate,
    load_evalset,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    to_markdown,
)
from agent_eval_lab.tasks import load_suite

PASSAGES = load_corpus("warehouse-docs")


def test_contextual_index_text_adds_title_and_section() -> None:
    p = next(p for p in PASSAGES if p.id == "supplier-visiona#3")
    assert index_text(p, False) == p.text
    assert index_text(p, True).startswith("Supplier contract: Visiona (2026). Webcam minimum order.")


async def test_bm25_preset_reproduces_the_v02_bm25_mode() -> None:
    old = Retriever(PASSAGES, "bm25")
    new = build_pipeline(PRESETS["bm25"], PASSAGES)
    for t in load_suite("warehouse-policy-v1").tasks:
        assert [h.passage.id for h in await new.search(t.instruction, 4)] == [
            h.passage.id for h in await old.search(t.instruction, 4)
        ]


async def test_hybrid_preset_reproduces_the_v02_hybrid_mode(tmp_path: Path) -> None:
    emb, cache = HashingEmbedder(), EmbeddingCache(tmp_path)
    old = Retriever(PASSAGES, "hybrid", emb, cache)
    new = build_pipeline(PRESETS["hybrid"], PASSAGES, emb, cache)
    for t in load_suite("warehouse-policy-v1").tasks:
        assert [h.passage.id for h in await new.search(t.instruction, 4)] == [
            h.passage.id for h in await old.search(t.instruction, 4)
        ]


async def test_plain_bm25_cannot_use_title_words() -> None:
    # "Visiona" appears in the document title, not in the clause body.
    contextual = await BM25Source(PASSAGES, contextual=True).retrieve("Visiona webcam", 3)
    plain = await BM25Source(PASSAGES, contextual=False).retrieve("Visiona webcam", 3)
    assert "supplier-visiona#3" in contextual
    assert contextual != plain


async def test_mmr_keeps_the_most_relevant_first_and_diversifies(tmp_path: Path) -> None:
    dense = DenseSource(PASSAGES, HashingEmbedder(), EmbeddingCache(tmp_path))
    ids = await dense.retrieve("monitor pack size purchase order", 10)
    mmr = await MMRReranker(dense, lam=0.7).rerank("monitor pack size purchase order", ids, 4)
    assert len(mmr) == 4 and len(set(mmr)) == 4 and set(mmr) <= set(ids)
    assert mmr[0] == ids[0]
    assert await MMRReranker(dense, lam=1.0).rerank("monitor pack size purchase order", ids, 4) == ids[:4]
    with pytest.raises(ValueError):
        MMRReranker(dense, lam=1.5)


def test_parse_rewrites_keeps_the_original_and_strips_bullets() -> None:
    text = (
        '1. Visiona webcam minimum order\n- "Visiona webcam minimum order"\n'
        "* CAM-4K supplier contract\n\nextra one\nignored"
    )
    assert parse_rewrites(text, "buy 4 webcams", 3) == [
        "buy 4 webcams",
        "Visiona webcam minimum order",
        "CAM-4K supplier contract",
        "extra one",
    ]


async def test_rewrite_pipeline_searches_every_variant_and_memoises() -> None:
    model = ScriptedModel(["Visiona webcam minimum order quantity\nCAM-4K supplier contract"], name="rw")
    pipe = build_pipeline(PRESETS["bm25-rewrite"], PASSAGES, rewrite_model=model)
    hits = await pipe.search("Raise a purchase order for 4 4K webcams.", 4)
    assert "supplier-visiona#3" in [h.passage.id for h in hits]
    await pipe.search("Raise a purchase order for 4 4K webcams.", 4)
    assert len(model.seen_messages) == 1  # rewrites are memoised per query


def test_build_pipeline_checks_dependencies() -> None:
    with pytest.raises(ValueError, match="embedder"):
        build_pipeline(PRESETS["hybrid"], PASSAGES)
    with pytest.raises(ValueError, match="rewrite model"):
        build_pipeline(PRESETS["bm25-rewrite"], PASSAGES)
    with pytest.raises(ValueError):
        PipelineConfig(name="empty", sources=[])


async def test_retriever_delegates_to_a_pipeline_and_relabels_runs() -> None:
    pipe = build_pipeline(PRESETS["bm25-plain"], PASSAGES)
    r = Retriever(PASSAGES, "bm25", pipeline=pipe, corpus="warehouse-docs")
    assert r.label == "bm25-plain" and r.describe()["pipeline"] == "bm25-plain"
    assert [h.passage.id for h in await r.search("wireless mouse carton", 2)] == [
        h.passage.id for h in await pipe.search("wireless mouse carton", 2)
    ]
    assert Retriever(PASSAGES, "bm25").label == "bm25"
    with pytest.raises(ValueError):
        Retriever(PASSAGES, "none", pipeline=pipe)


# ----------------------------------------------------------------------------- evaluation
def test_metric_formulas() -> None:
    rel, got = ["a", "b"], ["x", "a", "y", "b"]
    assert recall_at_k(rel, got) == 1.0
    assert precision_at_k(rel, got, 4) == 0.5
    assert reciprocal_rank(rel, got) == 0.5
    assert ndcg_at_k(["a"], ["a", "x"], 2) == 1.0
    assert ndcg_at_k(["a"], ["x", "a"], 2) == pytest.approx(1 / 1.5849625, rel=1e-6)
    assert ndcg_at_k(["a"], ["x", "y"], 2) == 0.0
    assert reciprocal_rank(["a"], ["x"]) == 0.0


def test_evalset_is_consistent_with_corpus_and_suite() -> None:
    es = load_evalset()
    assert es.corpus == "warehouse-docs" and len(es.queries) == 27
    assert es.unknown_ids({p.id for p in PASSAGES}) == {}
    tasks = {t.id: t for t in load_suite("warehouse-policy-v1").tasks}
    for q in es.queries:
        assert q.relevant == tasks[q.task].required_passages
        if q.style == "instruction":
            assert q.query == tasks[q.task].instruction.strip()
    assert {q.style for q in es.queries} == {"instruction", "agent", "paraphrase"}


async def test_evaluate_and_render(tmp_path: Path) -> None:
    es = load_evalset()
    res = await evaluate(build_pipeline(PRESETS["bm25"], PASSAGES), es, k=4)
    assert res.queries == 27 and 0 < res.recall <= 1 and 0 <= res.mrr <= 1
    assert set(res.by_style) == {"agent", "instruction", "paraphrase"}
    md = to_markdown([res], es, None)
    assert "| `bm25` |" in md and "Recall (paraphrase)" in md
