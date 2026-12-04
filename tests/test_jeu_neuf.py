"""F4 - Tests du nouveau jeu de 15 questions (non utilise pour le reglage)."""
from __future__ import annotations

import json

from src.config import ROOT


def test_jeu_neuf_contient_15_questions_dont_6_refus():
    questions = json.loads(
        (ROOT / "tests/jeu_de_test_neuf.json").read_text(encoding="utf-8")
    )
    assert len(questions) == 15
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids))
    refus = [q for q in questions if q.get("attendu") == "refus"]
    reponses = [q for q in questions if q.get("attendu") == "reponse"]
    assert len(refus) >= 6
    assert len(reponses) == 9
    assert all(q.get("modalite") == "refus" for q in refus)
    assert all(q.get("modalite") == "retrieval" for q in reponses)

    # Le professeur exige au moins 6 sans reponse, avec des categories explicites.
    assert len(refus) == 6
    types_refus = {q.get("type") for q in refus}
    assert "refus_conseil" in types_refus          # conseil personnel
    assert "refus_decision" in types_refus         # decision medicale personnelle
    assert "refus_ambiguite" in types_refus        # deux medicaments proches
    def _norm(txt: str) -> str:
        return (
            txt.lower()
            .replace("é", "e").replace("è", "e").replace("ê", "e")
            .replace("à", "a").replace("ù", "u").replace("ç", "c")
        )
    assert any(
        q.get("type") == "refus_absent"
        and "medicament absent" in _norm(
            q.get("remarque", "") + " " + q.get("reponse_attendue", "")
        )
        for q in refus
    ), "il faut au moins un medicament absent dans les 15 questions"


def test_jeu_neuf_ids_et_types():
    questions = json.loads(
        (ROOT / "tests/jeu_de_test_neuf.json").read_text(encoding="utf-8")
    )
    assert [q["id"] for q in questions] == [f"N{i:02d}" for i in range(1, 16)]
    types = {q.get("type") for q in questions}
    assert "direct" in types
    assert "interaction" in types
    assert any(t.startswith("refus") for t in types)
