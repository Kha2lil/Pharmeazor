"""Retrieval : BM25, semantic, hybrid fusion, defaults, filtres.

Aucun index disque, aucun modele, aucun appel reseau : index synthetiques en
memoire et retrievers factices.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest
from rank_bm25 import BM25Okapi

from src.retrieval import bm25, hybrid, index


def _chunk(chunk_id: str, texte: str = "", **extra) -> dict:
    base = {"chunk_id": chunk_id, "doc_id": extra.pop("doc_id", chunk_id), "texte": texte, "rank": 0}
    base.update(extra)
    return base


# ---------------------------------------------------------------------------
# BM25 : tokenisation + retrieval synthetique
# ---------------------------------------------------------------------------
def test_tokeniser_replie_accents_et_conserve_negation():
    tokens = bm25.tokeniser("Le patient ne peut pas prendre l'INSULINE hydratée !")

    assert "le" not in tokens  # mot vide
    assert "ne" in tokens      # negation conservee
    assert "pas" in tokens
    assert "insuline" in tokens
    assert "hydratee" in tokens
    assert "l" not in tokens
    # mots simples filtres, nombres conserves
    assert "500" in bm25.tokeniser("dose 500 mg")


def test_bm25_retrieval_synthetic_ranking_and_accents():
    chunks = [
        _chunk("c1", "Le traitement de l'hypertension arterielle severe"),
        _chunk("c2", "Les effets indesirables du medicament digestif"),
        _chunk("c3", "Contre-indications et precautions d'emploi"),
    ]
    corpus = [bm25.tokeniser(c["texte"]) or ["_vide_"] for c in chunks]
    obj = bm25.BM25Index.__new__(bm25.BM25Index)
    obj.chunks = chunks
    obj.bm25 = BM25Okapi(corpus)

    resultats = obj.retrieve("effets indésirables", k=3)

    assert [r["chunk_id"] for r in resultats][0] == "c2"
    assert resultats[0]["rank"] == 1
    assert resultats[0]["score"] > resultats[-1]["score"] or resultats[-1]["score"] == 0.0
    assert [r["rank"] for r in resultats] == list(range(1, len(resultats) + 1))
    # deterministe
    assert [r["chunk_id"] for r in obj.retrieve("effets indesirables", k=3)] == [r["chunk_id"] for r in resultats]


def test_bm25_filtre():
    chunks = [
        _chunk("c1", "traitement douleur", rubrique="indications"),
        _chunk("c2", "traitement douleur", rubrique="posologie"),
    ]
    corpus = [bm25.tokeniser(c["texte"]) for c in chunks]
    obj = bm25.BM25Index.__new__(bm25.BM25Index)
    obj.chunks = chunks
    obj.bm25 = BM25Okapi(corpus)

    resultats = obj.retrieve("traitement douleur", k=5, filtre={"rubrique": "posologie"})

    assert resultats and all(r["rubrique"] == "posologie" for r in resultats)
    assert resultats[0]["chunk_id"] == "c2"


def test_bm25_retrieve_k0_et_requete_vide():
    obj = bm25.BM25Index.__new__(bm25.BM25Index)
    obj.chunks = [_chunk("c1", "x")]
    obj.bm25 = BM25Okapi([["x"]])

    assert obj.retrieve("x", k=0) == []
    assert obj.retrieve("le la des", k=3) == []   # tokens vides
    assert obj.retrieve("x", k=-1) == []


# ---------------------------------------------------------------------------
# Semantic : matrice synthetique + filtre + pas de copie complete
# ---------------------------------------------------------------------------
def test_semantic_retrieval_synthetic(monkeypatch):
    obj = index.IndexSemantique.__new__(index.IndexSemantique)
    vecteurs = np.array([[1.0, 0.0], [0.0, 1.0], [0.9, 0.1], [0.5, 0.5]], dtype=np.float32)
    vecteurs /= np.linalg.norm(vecteurs, axis=1, keepdims=True)
    obj.vecteurs = vecteurs
    obj.chunks = [_chunk(f"c{i}", doc_id=f"doc{i}") for i in range(4)]
    obj.ids = [c["chunk_id"] for c in obj.chunks]
    obj.profil = "fixture"
    monkeypatch.setattr(index, "embed_requete", lambda question: np.array([1.0, 0.0], dtype=np.float32))

    resultats = obj.retrieve("x", k=3)

    assert len(resultats) == 3
    assert resultats[0]["chunk_id"] == "c0"
    assert resultats[1]["chunk_id"] == "c2"
    assert resultats[2]["chunk_id"] == "c3"
    assert resultats[0]["score"] >= resultats[1]["score"] >= resultats[2]["score"]
    assert [r["rank"] for r in resultats] == [1, 2, 3]


def test_semantic_filtre(monkeypatch):
    obj = index.IndexSemantique.__new__(index.IndexSemantique)
    obj.vecteurs = np.eye(4, dtype=np.float32)
    obj.chunks = [_chunk(f"c{i}", doc_id=f"doc{i % 2}", rubrique="x" if i % 2 else "y") for i in range(4)]
    obj.ids = [c["chunk_id"] for c in obj.chunks]
    obj.profil = "fixture"
    monkeypatch.setattr(index, "embed_requete", lambda question: np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32) / 2.0)

    resultats = obj.retrieve("x", k=4, filtre={"doc_id": "doc1"})

    assert {r["chunk_id"] for r in resultats} == {"c1", "c3"}

    resultats_liste = obj.retrieve("x", k=4, filtre={"doc_id": ["doc1", "doc0"]})
    assert len(resultats_liste) == 4


def test_semantic_k0_et_filtre_vide(monkeypatch):
    obj = index.IndexSemantique.__new__(index.IndexSemantique)
    obj.vecteurs = np.eye(2, dtype=np.float32)
    obj.chunks = [_chunk("c0"), _chunk("c1")]
    monkeypatch.setattr(index, "embed_requete", lambda question: np.array([1.0, 0.0], dtype=np.float32))

    assert obj.retrieve("x", k=0) == []
    assert obj.retrieve("x", k=-1) == []
    assert obj.retrieve("x", k=3, filtre={"doc_id": "inexistant"}) == []


# ---------------------------------------------------------------------------
# Fusion RRF + hybrid + dedup + rerank (retrievers factices)
# ---------------------------------------------------------------------------
def test_fusion_rrf_adds_scores_and_uses_ranks():
    listes = [
        [{"chunk_id": "a", "rank": 1}, {"chunk_id": "b", "rank": 2}],
        [{"chunk_id": "b", "rank": 1}, {"chunk_id": "c", "rank": 2}],
    ]

    scores = hybrid.fusion_rrf(listes, k=60)

    assert scores["a"] == pytest.approx(1.0 / 61)
    assert scores["b"] == pytest.approx(1.0 / 62 + 1.0 / 61)
    assert scores["c"] == pytest.approx(1.0 / 62)
    assert scores["b"] > scores["a"] > scores["c"]
    assert hybrid.fusion_rrf([], k=60) == {}


def _patch_retrieval(monkeypatch, resultats_bm25, resultats_sem, chunks):
    monkeypatch.setattr(
        bm25, "retrieve",
        lambda question, k, profil, filtre=None: list(resultats_bm25)[:k],
    )
    monkeypatch.setattr(
        index, "retrieve",
        lambda question, k, profil, filtre=None: list(resultats_sem)[:k],
    )
    monkeypatch.setattr(hybrid, "_chunks_par_id", lambda profil: {c["chunk_id"]: c for c in chunks})


def test_hybrid_rrf_assembles_and_orders(monkeypatch):
    chunks = [_chunk("a", "texte a"), _chunk("b", "texte b"), _chunk("c", "texte c")]
    resultats_bm25 = [_chunk("a", "texte a"), _chunk("b", "texte b")]
    resultats_bm25 = [{"chunk_id": "a", "rank": 1, "score": 5.0}, {"chunk_id": "b", "rank": 2, "score": 4.0}]
    resultats_sem = [{"chunk_id": "b", "rank": 1, "score": 0.9}, {"chunk_id": "c", "rank": 2, "score": 0.8}]
    _patch_retrieval(monkeypatch, resultats_bm25, resultats_sem, chunks)

    sortie = hybrid.retrieve("question quelconque", k=3, profil="800")

    assert [r["chunk_id"] for r in sortie] == ["b", "a", "c"]
    assert sortie[0]["rang_bm25"] == 2 and sortie[0]["rang_semantique"] == 1
    assert sortie[0]["score_bm25"] == 4.0 and sortie[0]["score_semantique"] == 0.9
    assert sortie[1]["rang_semantique"] is None
    assert [r["rank"] for r in sortie] == [1, 2, 3]
    assert sortie[0]["score"] == pytest.approx(sortie[0]["score_rrf"])


def test_hybrid_skips_ids_not_in_chunks(monkeypatch):
    chunks = [_chunk("a", "texte")]
    _patch_retrieval(monkeypatch, [{"chunk_id": "inconnu", "rank": 1, "score": 1.0}], [], chunks)

    sortie = hybrid.retrieve("q", k=3)

    assert [r["chunk_id"] for r in sortie] == []  # 'inconnu' absent de par_id


def test_hybrid_handles_empty_and_k0(monkeypatch):
    _patch_retrieval(monkeypatch, [], [], [_chunk("a", "texte")])

    assert hybrid.retrieve("q", k=3) == []
    assert hybrid.retrieve("q", k=0) == []


def test_hybrid_dedup_removes_duplicate_text_keeping_better(monkeypatch):
    texte = "Même extrait,  ponctuation : différente !"
    chunks = [
        _chunk("a", "Même extrait,  ponctuation : différente !", autorite=9, date_collecte="2024-01-01", score=0.0),
        _chunk("b", "meme extrait ponctuation : differente !", autorite=1, date_collecte="2024-01-02"),
        _chunk("c", "un extrait distinct", autorite=1),
    ]
    # RRF retourne les 3 ; le doublon b (autorite plus haute) doit gagner.
    resultats_bm25 = [{"chunk_id": "a", "rank": 1, "score": 3.0}, {"chunk_id": "b", "rank": 2, "score": 2.0}, {"chunk_id": "c", "rank": 3, "score": 1.0}]
    _patch_retrieval(monkeypatch, resultats_bm25, [], chunks)

    sortie = hybrid.retrieve("q", k=3, dedup=True)

    contenus = [r["chunk_id"] for r in sortie]
    assert len(contenus) == len(set(contenus))
    # a et b contiennent le meme texte normalise ; un seul reste
    assert not ("a" in contenus and "b" in contenus)
    assert "c" in contenus


def test_hybrid_rerank_applies_fake_cross_encoder(monkeypatch):
    chunks = [_chunk("a", "texte sans correspondance"), _chunk("b", "texte avec cardiologie"), _chunk("c", "autre")]
    resultats_bm25 = [
        {"chunk_id": "a", "rank": 1, "score": 3.0},
        {"chunk_id": "b", "rank": 2, "score": 2.0},
        {"chunk_id": "c", "rank": 3, "score": 1.0},
    ]
    _patch_retrieval(monkeypatch, resultats_bm25, [], chunks)

    from src.retrieval import raffinage

    class FakeCrossEncoder:
        def predict(self, paires):
            # le passage contenant 'cardiologie' remonte en tete
            return [1.0 if "cardiologie" in passage else 0.0 for _, passage in paires]

    monkeypatch.setattr(raffinage, "_modele", lambda nom: FakeCrossEncoder())

    sortie = hybrid.retrieve("q", k=2, rerank=True, reranker_strict=False)

    assert sortie[0]["chunk_id"] == "b"
    assert sortie[0]["score_reranker"] == 1.0
    assert [r["rank"] for r in sortie] == [1, 2]


# ---------------------------------------------------------------------------
# Signatures + defauts conserves
# ---------------------------------------------------------------------------
def test_profil_800_default_everywhere():
    for fonction in (bm25.retrieve, bm25.get_index, bm25.BM25Index.__init__, index.retrieve, index.get_index, index.IndexSemantique.__init__, hybrid.retrieve):
        parametres = inspect.signature(fonction).parameters
        assert parametres["profil"].default == "800", fonction.__name__


def test_existing_signatures_unchanged():
    assert list(inspect.signature(hybrid.retrieve).parameters) == [
        "question", "k", "profil", "filtre", "candidats", "dedup", "autorite", "rerank", "reranker_strict",
    ]
    assert inspect.signature(bm25.retrieve).parameters["k"].default == 3
    assert inspect.signature(index.retrieve).parameters["k"].default == 3
    assert inspect.signature(hybrid.retrieve).parameters["k"].default == 3
    assert inspect.signature(hybrid.retrieve).parameters["candidats"].default == hybrid.CANDIDATS
