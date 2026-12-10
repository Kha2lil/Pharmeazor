"""Retrieval benchmark : Recall@k, MRR, keyword/BM25 vs semantic vs hybrid.

Tous les tests sont hors-ligne : fixtures synthetiques ou retrievers factices,
aucun modele ni telechargement reseau, aucune donnee inventee dans les rapports.
"""
from __future__ import annotations

import json

import pytest

from src.evaluation import retrieval_benchmark as rb


def _resultats(*ids: str, champ: str = "chunk_id") -> list[dict]:
    return [{champ: identifiant, "rank": rang} for rang, identifiant in enumerate(ids, start=1)]


# ---------------------------------------------------------------------------
# Recall@k
# ---------------------------------------------------------------------------
def test_recall_at_k_perfect_partial_and_missing():
    resultats = _resultats("a", "b", "c")

    assert rb.recall_at_k(resultats, {"a", "c"}, k=3) == 1.0
    assert rb.recall_at_k(resultats, {"a", "c"}, k=1) == 0.5
    assert rb.recall_at_k(resultats, {"a", "c"}, k=3) == 1.0
    assert rb.recall_at_k(resultats, {"a", "x"}, k=3) == 0.5
    assert rb.recall_at_k(resultats, {"x", "y"}, k=3) == 0.0


def test_recall_at_k_macro_fraction_over_relevant_items():
    resultats = _resultats("a", "x", "y")

    # 1 pertinent retrouve sur 3 pertinents de reference
    assert rb.recall_at_k(resultats, {"a", "b", "c"}, k=3) == pytest.approx(1 / 3)
    assert rb.recall_at_k(resultats, {"a"}, k=3) == 1.0


def test_recall_at_k_respects_k_and_deduplicates():
    resultats = _resultats("a", "a", "b", "c")

    # les k premiers resultats seulement comptent ; 'a' compte une fois
    assert rb.recall_at_k(resultats, {"a", "b"}, k=1) == 0.5
    assert rb.recall_at_k(resultats, {"a", "b"}, k=2) == 0.5  # 'a','a' : b pas encore vu
    assert rb.recall_at_k(resultats, {"a", "b"}, k=3) == 1.0
    assert rb.recall_at_k(resultats, {"a"}, k=3) == 1.0  # doublon ne gonfle pas le numerateur


def test_recall_at_k_matching_by_doc_id():
    resultats = [
        {"chunk_id": "c1", "doc_id": "doc:a"},
        {"chunk_id": "c2", "doc_id": "doc:b"},
        {"chunk_id": "c3", "doc_id": "doc:a"},
    ]

    assert rb.recall_at_k(resultats, {"doc:a", "doc:b"}, k=3, champ="doc_id") == 1.0
    assert rb.recall_at_k(resultats, {"doc:b"}, k=1, champ="doc_id") == 0.0
    assert rb.recall_at_k(resultats, {"c1"}, k=3, champ="doc_id") == 0.0


def test_recall_at_k_requires_relevant_and_handles_k0():
    with pytest.raises(ValueError):
        rb.recall_at_k(_resultats("a"), [], k=3)
    assert rb.recall_at_k(_resultats("a"), {"a"}, k=0) == 0.0


# ---------------------------------------------------------------------------
# MRR / reciprocal rank
# ---------------------------------------------------------------------------
def test_reciprocal_rank_first_relevant_rank():
    resultats = _resultats("x", "y", "a", "b")

    assert rb.reciprocal_rank(resultats, {"a", "b"}) == pytest.approx(1 / 3)
    assert rb.reciprocal_rank(resultats, {"a"}, k=2) == 0.0
    assert rb.reciprocal_rank(resultats, {"a"}, k=3) == pytest.approx(1 / 3)
    assert rb.reciprocal_rank(resultats, {"a"}, k=4) == pytest.approx(1 / 3)
    assert rb.reciprocal_rank(resultats, {"x"}) == 1.0
    assert rb.reciprocal_rank(resultats, {"a", "x"}) == 1.0  # premier pertinent rencontre
    assert rb.reciprocal_rank(resultats, {"z"}) == 0.0


def test_reciprocal_rank_requires_relevant():
    with pytest.raises(ValueError):
        rb.reciprocal_rank(_resultats("a"), [])


def test_mrr_macro_and_skips_queries_without_relevant():
    listes_resultats = [_resultats("a"), _resultats("b", "a"), _resultats("x"), _resultats("a", "b")]
    pertinents_listes = [{"a"}, {"a"}, {"y"}, {"b", "a"}]

    # Q1 : 1 ; Q2 : 1/2 ; Q3 : 0 ; Q4 : 1  (Q4 a un pertinent, donc compte)
    assert rb.mrr(listes_resultats, pertinents_listes, k=2) == pytest.approx(0.625)
    # questions sans pertinent sont ignorees
    assert rb.mrr([_resultats("a")], [[]]) == 0.0
    assert rb.mrr([], []) == 0.0


# ---------------------------------------------------------------------------
# evaluer_retriever / comparer_retrievers
# ---------------------------------------------------------------------------
def test_evaluer_retriever_aggregates_and_reports_skipped():
    questions = [
        {"id": "Q1", "question": "q1", "pertinents": ["a"]},
        {"id": "Q2", "question": "q2", "pertinents": ["b", "c"]},
        {"id": "Q3", "question": "q3", "pertinents": []},
    ]
    chemins = {
        "q1": _resultats("a"),
        "q2": _resultats("x", "b"),
        # q3 ne sera jamais interrogee : aucun pertinent
    }

    def retriever(question: str, k: int) -> list[dict]:
        return chemins.get(question, [])[:k]

    rapport = rb.evaluer_retriever(retriever, questions, k=2, nom="fake")

    assert rapport["n_questions"] == 3
    assert rapport["n_questions_evaluees"] == 2
    assert rapport["n_questions_sans_pertinent"] == 1
    assert rapport["questions_sans_pertinent"] == ["Q3"]
    assert rapport["recall@k"] == pytest.approx((1.0 + 0.5) / 2)
    assert rapport["mrr"] == pytest.approx((1.0 + 0.5) / 2)
    assert rapport["recall@k"] == pytest.approx(rapport["recall@k"])
    assert [d["id"] for d in rapport["par_question"]] == ["Q1", "Q2"]
    assert rapport["par_question"][0]["premier_pertinent_rang"] == 1
    assert rapport["par_question"][1]["premier_pertinent_rang"] == 2


def test_evaluer_retriever_rejects_k0():
    with pytest.raises(ValueError):
        rb.evaluer_retriever(lambda q, k: [], [{"question": "x", "pertinents": ["a"]}], k=0)


def test_comparer_retrievers_keyword_semantic_hybrid():
    questions = [{"id": "Q1", "question": "x", "pertinents": ["a", "b"]}]

    retrievers = {
        "bm25": lambda q, k: _resultats("a", "x")[:k],
        "semantic": lambda q, k: _resultats("x", "b")[:k],
        "hybrid": lambda q, k: _resultats("a", "b")[:k],
    }
    rapports = rb.comparer_retrievers(retrievers, questions, k=2)

    assert sorted(rapports) == ["bm25", "hybrid", "semantic"]
    assert rapports["bm25"]["recall@k"] == 0.5
    assert rapports["bm25"]["mrr"] == 1.0
    assert rapports["semantic"]["recall@k"] == 0.5
    assert rapports["semantic"]["mrr"] == 0.5
    assert rapports["hybrid"]["recall@k"] == 1.0
    assert rapports["hybrid"]["mrr"] == 1.0


def test_comparer_retrievers_raises_without_any_relevant():
    with pytest.raises(ValueError, match="Aucun chiffre n'est invente|Aucune question"):
        rb.comparer_retrievers({"bm25": lambda q, k: []}, [{"question": "x", "pertinents": []}], k=3)


# ---------------------------------------------------------------------------
# Chargement JSON / JSONL
# ---------------------------------------------------------------------------
def test_charger_questions_pertinence_json_et_jsonl_et_alias(tmp_path):
    entrees = [
        {"id": "Q1", "question": "question une", "relevant_ids": ["a"], "note": "x"},
        {"id": "Q2", "query": "question deux", "doc_ids": ["d1", "d2"], "pertinents": []},
    ]

    json_path = tmp_path / "qrels.json"
    json_path.write_text(json.dumps(entrees, ensure_ascii=False), encoding="utf-8")
    charge = rb.charger_questions_pertinence(str(json_path))
    assert charge[0] == {"id": "Q1", "question": "question une", "pertinents": ["a"]}
    assert charge[1] == {"id": "Q2", "question": "question deux", "pertinents": ["d1", "d2"]}

    jsonl_path = tmp_path / "qrels.jsonl"
    jsonl_path.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entrees), encoding="utf-8")
    assert rb.charger_questions_pertinence(str(jsonl_path)) == charge

    enveloppe = tmp_path / "qrels_wrap.json"
    enveloppe.write_text(json.dumps({"questions": entrees}, ensure_ascii=False), encoding="utf-8")
    assert rb.charger_questions_pertinence(str(enveloppe)) == charge


def test_charger_questions_pertinence_fichier_manquant(tmp_path):
    with pytest.raises(FileNotFoundError):
        rb.charger_questions_pertinence(str(tmp_path / "inexistant.json"))


# ---------------------------------------------------------------------------
# Fixture synthetique hors-ligne
# ---------------------------------------------------------------------------
def test_benchmark_fixture_runs_all_three_retrievers_offline():
    rapports = rb.benchmark_fixture(k=3)

    assert sorted(rapports) == ["bm25", "hybrid", "semantic"]
    for nom, rapport in rapports.items():
        assert rapport["k"] == 3
        assert rapport["n_questions_evaluees"] == 4, nom
        assert rapport["n_questions_sans_pertinent"] == 0, nom
        for metrique in ("recall@k", "mrr"):
            valeur = rapport[metrique]
            assert isinstance(valeur, float), (nom, metrique, valeur)
            assert 0.0 <= valeur <= 1.0, (nom, metrique, valeur)


def test_benchmark_fixture_is_deterministic():
    assert rb.benchmark_fixture(k=4) == rb.benchmark_fixture(k=4)
