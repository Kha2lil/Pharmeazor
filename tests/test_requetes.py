"""Normalisation de requete et expansion minimale des rubriques."""
from __future__ import annotations

from src.evaluation.ablation import normaliser_question
from src.normalisation.requetes import (
    developper_requete,
    normaliser_requete,
    rubriques_detectees,
)


def _dico() -> list[dict[str, str]]:
    return [
        {
            "alias": "paracétamol",
            "dci": "paracétamol",
            "atc": "N02BE01",
            "type": "dci",
            "classe": "Antalgiques",
            "classe_thesaurus": "",
            "statut": "oui",
            "forme": "",
            "dosage": "",
            "marque": "",
        },
        {
            "alias": "DOLIPRANE",
            "dci": "paracétamol",
            "atc": "N02BE01",
            "type": "marque",
            "classe": "Antalgiques",
            "classe_thesaurus": "",
            "statut": "active",
            "forme": "COMPRIME",
            "dosage": "500MG",
            "marque": "DOLIPRANE",
        },
    ]


def test_normalisation_requete_accents_et_ponctuation() -> None:
    assert normaliser_requete("Contre-indications du PARACÉTAMOL") == (
        "contre indications du paracetamol"
    )
    assert normaliser_requete("  Effets   indésirables ?  ") == "effets indesirables"


def test_detection_rubriques_sans_confusion() -> None:
    assert rubriques_detectees("Quelles sont les contre-indications du Doliprane ?") == [
        "contre_indications"
    ]
    assert rubriques_detectees("Quel est le prix du Doliprane ?") == []

    assert "posologie" in rubriques_detectees("Quelle est la posologie chez l'adulte ?")
    assert "interactions" in rubriques_detectees("Quelles interactions médicamenteuses ?")
    assert "effets_indesirables" in rubriques_detectees("Quels sont les effets secondaires ?")
    assert "indications" in rubriques_detectees("Dans quels cas est-il utilisé ?")


def test_developper_requete_ajoute_peu_et_reste_idempotent() -> None:
    question = "Quelles sont les contre-indications du Doliprane ?"
    developpee, traces = developper_requete(question)

    assert developpee.startswith(question)
    assert "contraindications" in developpee
    assert "indications thérapeutiques" not in developpee
    assert traces == [
        {"rubrique": "contre_indications", "termes": ["contraindications"]}
    ]

    # Une seconde passe ne doit pas ajouter de troisieme synonyme.
    assert developper_requete(developpee) == (developpee, [])


def test_developper_requete_par_rubrique() -> None:
    cas = {
        "Quelle est la posologie ?": "posologie",
        "Quelles interactions médicamenteuses ?": "interactions",
        "Quels sont les effets indésirables ?": "effets_indesirables",
        "Dans quels cas est-il utilisé ?": "indications",
    }
    for question, rubrique in cas.items():
        developpee, traces = developper_requete(question)
        assert [t["rubrique"] for t in traces] == [rubrique]
        assert developpee != question


def test_requete_sans_rubrique_inchangee() -> None:
    question = "Quel est le prix du Doliprane ?"
    assert developper_requete(question) == (question, [])


def test_normaliser_question_alias_puis_expansion() -> None:
    texte, traces = normaliser_question(
        "Quelles sont les contre-indications du DOLIPRANE ?",
        _dico(),
    )
    assert "paracétamol" in texte
    assert "DOLIPRANE" not in texte
    assert "contraindications" in texte
    assert [t["regle"] for t in traces] == ["alias actif -> DCI"]

    texte_sans_expansion, _ = normaliser_question(
        "Quelles sont les contre-indications du DOLIPRANE ?",
        _dico(),
        developper=False,
    )
    assert "contraindications" not in texte_sans_expansion
