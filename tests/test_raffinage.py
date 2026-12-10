"""Raffinage : dedoublage, boost d'autorite, reranking cross-encoder (hors-ligne)."""
from __future__ import annotations

import pytest

from src.retrieval import raffinage


def _resultat(chunk_id: str, texte: str, **extra) -> dict:
    base = {"chunk_id": chunk_id, "texte": texte, "score": 1.0, "autorite": 9, "date_collecte": "", "rank": 0}
    base.update(extra)
    return base


# ---------------------------------------------------------------------------
# Dedoublage
# ---------------------------------------------------------------------------
def test_dedoubler_keeps_single_copy_prefers_higher_authority():
    resultats = [
        _resultat("a", "Meme extrait", autorite=9, score=5.0, date_collecte="2024-12-01"),
        _resultat("b", "meme   extrait", autorite=1, score=1.0, date_collecte="2023-01-01"),
    ]

    sortie = raffinage.dedoubler(resultats)

    assert len(sortie) == 1
    assert sortie[0]["chunk_id"] == "b"      # autorite 1 (meilleure) prime
    assert sortie[0]["autorite"] == 1


def test_dedoubler_tiebreaks_by_date_score_chunk_id():
    resultats = [
        _resultat("z", "extrait", autorite=1, date_collecte="2024-01-01", score=1.0),
        _resultat("y", "extrait", autorite=1, date_collecte="2024-01-02", score=1.0),   # date plus recente
        _resultat("x", "extrait", autorite=1, date_collecte="2024-01-02", score=2.0),   # score plus haut
    ]

    sortie = raffinage.dedoubler(resultats)

    assert len(sortie) == 1
    assert sortie[0]["chunk_id"] == "x"


def test_dedoubler_removes_accent_and_punctuation_variants():
    resultats = [
        _resultat("a", "Hypersensibilité au paracétamol.", score=1.0),
        _resultat("b", "Hypersensibilite au paracetamol", score=0.5),
        _resultat("c", "Contre-indication autre", score=0.1),
    ]

    sortie = raffinage.dedoubler(resultats)

    assert {r["chunk_id"] for r in sortie} == {"a", "c"} or {r["chunk_id"] for r in sortie} == {"b", "c"}
    ids = [r["chunk_id"] for r in sortie]
    assert len(ids) == 2
    assert "c" in ids
    assert not ("a" in ids and "b" in ids)


def test_dedoubler_keeps_distinct_empty_chunks():
    resultats = [_resultat("a", ""), _resultat("b", ""), _resultat("c", "   ")]

    sortie = raffinage.dedoubler(resultats)

    assert len(sortie) == 3


def test_dedoubler_does_not_mutate_and_renumeration_left_to_caller():
    resultats = [_resultat("a", "x"), _resultat("b", "x"), _resultat("c", "y")]
    sortie = raffinage.dedoubler(resultats)

    assert len(resultats) == 3          # entree inchangee
    assert len(sortie) == 2


def test_compter_doublons():
    chunks = [
        _resultat("a", "Hypersensibilité au paracétamol."),
        _resultat("b", "Hypersensibilite au paracetamol"),
        _resultat("c", "autre texte"),
        _resultat("d", ""),
        _resultat("e", ""),
    ]
    mesures = raffinage.compter_doublons(chunks)

    assert mesures["chunks"] == 5
    assert mesures["textes_uniques"] == 4   # a+b fusionnes ; les 2 vides restent distincts
    assert mesures["textes_redondants"] == 1
    assert mesures["groupes_redondants"] == 1


def test_cle_texte_vide_renvoie_chaine_vide():
    assert raffinage._cle_texte("   ") == ""
    assert raffinage._cle_texte("   ") == raffinage._cle_texte("")


# ---------------------------------------------------------------------------
# Boost d'autorite
# ---------------------------------------------------------------------------
def test_booster_autorite_orders_by_boosted_score():
    resultats = [
        _resultat("a", "x", score=1.0, autorite=9),
        _resultat("b", "x", score=1.0, autorite=1),   # source plus autorisee
        _resultat("c", "x", score=1.05, autorite=9),
    ]

    sortie = raffinage.booster_autorite(resultats, alpha=0.1)

    assert sortie[0]["chunk_id"] == "b"
    assert sortie[0]["score"] == pytest.approx(1.1)
    assert sortie[0]["score_base"] == 1.0
    assert sortie[0]["score_avant_autorite"] == 1.0
    assert sortie[0]["score_autorite"] == pytest.approx(1.1)
    assert [r["rank"] for r in sortie] == list(range(1, len(sortie) + 1))
    assert len(resultats) == 3 and resultats[0]["score"] == 1.0   # entree inchangee


def test_booster_autorite_is_idempotent_on_score_base():
    resultats = [_resultat("a", "x", score=1.0, autorite=1)]

    une = raffinage.booster_autorite(resultats, alpha=0.1)
    deux = raffinage.booster_autorite(une, alpha=0.1)

    assert une[0]["score"] == deux[0]["score"] == pytest.approx(1.1)


def test_booster_autorite_tolerates_bad_values():
    resultats = [
        _resultat("a", "x", score=1.0, autorite="invalide"),
        _resultat("b", "x", score=1.0, autorite=None),
    ]
    sortie = raffinage.booster_autorite(resultats, alpha=0.1)
    assert all(0.0 < r["score"] <= 1.1 for r in sortie)


# ---------------------------------------------------------------------------
# Reranking cross-encoder (modele factice, aucun telechargement)
# ---------------------------------------------------------------------------
class FakeCrossEncoder:
    """Score = 1 si le passage contient 'cible', sinon 0 ; suit les appels."""

    def __init__(self, scores=None, exception: Exception | None = None):
        self.scores = scores
        self.exception = exception
        self.appels: list[list[tuple]] = []

    def predict(self, paires):
        self.appels.append(list(paires))
        if self.exception is not None:
            raise self.exception
        if self.scores is not None:
            return list(self.scores)
        return [1.0 if "cible" in passage else 0.0 for _, passage in paires]


def test_reranker_reorders_top_n_and_renumerates(monkeypatch):
    modele = FakeCrossEncoder()
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    resultats = [
        _resultat("a", "rien de pertinent", score=3.0, rank=1),
        _resultat("b", "la cible est ici", score=2.0, rank=2),
        _resultat("c", "ni ici non plus", score=1.0, rank=3),
        _resultat("d", "cible en fin de liste", score=0.5, rank=4),
    ]

    sortie = raffinage.reranker(resultats, "question", top_n=3, nom_modele="fake")

    assert len(modele.appels) == 1
    assert len(modele.appels[0]) == 3          # seuls les top_n sont rerankes
    assert sortie[0]["chunk_id"] == "b"
    assert sortie[0]["score_reranker"] == 1.0
    # le reste (hors top_n) n'est pas reranked mais conserve, sans score reranker
    reste = {r["chunk_id"]: r for r in sortie}
    assert reste["d"]["score_reranker"] is None
    assert reste["d"]["score"] == 0.5
    assert [r["rank"] for r in sortie] == list(range(1, len(sortie) + 1))
    assert len(resultats) == 4 and resultats[0]["rank"] == 1   # entree inchangee


def test_reranker_passes_query_and_truncated_text(monkeypatch):
    modele = FakeCrossEncoder(scores=[0.5, 0.5])
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    long_texte = "x" * 5000
    raffinage.reranker([_resultat("a", long_texte), _resultat("b", "court")], "ma question", top_n=2)

    appel = modele.appels[0]
    assert appel[0][0] == "ma question"
    assert len(appel[0][1]) == 1000
    assert appel[1][1] == "court"


def test_vers_float_handles_numpy_shapes():
    import numpy as np

    assert raffinage._vers_float(0.5) == 0.5
    assert raffinage._vers_float(np.float32(0.25)) == pytest.approx(0.25)
    assert raffinage._vers_float(np.array([0.75], dtype=np.float32)) == pytest.approx(0.75)
    assert raffinage._vers_float(np.array([[0.5]], dtype=np.float32)) == pytest.approx(0.5)
    assert raffinage._vers_float([[0.125]]) == pytest.approx(0.125)


def test_reranker_accepts_numpy_shape_1_arrays(monkeypatch):
    import numpy as np

    modele = FakeCrossEncoder(scores=[np.array([0.9], dtype=np.float32), np.array([0.1], dtype=np.float32)])
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    sortie = raffinage.reranker([_resultat("a", "x"), _resultat("b", "y")], "q", top_n=2)

    assert sortie[0]["chunk_id"] == "a"
    assert sortie[0]["score_reranker"] == pytest.approx(0.9)


def test_reranker_uses_texte_embedding_when_present(monkeypatch):
    modele = FakeCrossEncoder(scores=[0.1])
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    raffinage.reranker([_resultat("a", "brut", texte_embedding="texte enrichi")], "q", top_n=1)

    assert modele.appels[0][0][1] == "texte enrichi"


def test_reranker_failure_keeps_previous_order_when_not_strict(monkeypatch):
    modele = FakeCrossEncoder(exception=RuntimeError("modele indisponible"))
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    resultats = [_resultat("a", "x", score=3.0, rank=1), _resultat("b", "x", score=1.0, rank=2)]

    sortie = raffinage.reranker(resultats, "q", strict=False)

    assert [r["chunk_id"] for r in sortie] == ["a", "b"]
    assert all(r["score_reranker"] is None for r in sortie)
    assert [r["rank"] for r in sortie] == [1, 2]   # renumeration preserve l'ordre


def test_reranker_failure_raises_when_strict(monkeypatch):
    modele = FakeCrossEncoder(exception=RuntimeError("modele indisponible"))
    monkeypatch.setattr(raffinage, "_modele", lambda nom: modele)

    with pytest.raises(RuntimeError, match="modele indisponible"):
        raffinage.reranker([_resultat("a", "x")], "q", strict=True)


def test_reranker_empty():
    assert raffinage.reranker([], "q") == []
