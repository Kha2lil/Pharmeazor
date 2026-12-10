"""F2 - Extraction structurée et évaluation de l'échantillon manuel."""
from __future__ import annotations

import json

import pytest

from src.extraction.extraction_rubriques import (
    RUBRIQUES_CIBLES,
    detecter_rubrique_titre,
    evaluer_echantillon_manuel,
    extraire_rubriques_document,
)

TEXTE = """ANNEXE I
4.1. INDICATIONS THERAPEUTIQUES
Traitement symptomatique des douleurs légères à modérées et de la fièvre chez l'adulte.

4.2. POSOLOGIE ET MODE D'ADMINISTRATION
La dose recommandée est de 500 mg à 1 g par prise, jusqu'à trois fois par jour.

4.3. CONTRE-INDICATIONS
Hypersensibilité à la substance active ou à l'un des excipients.

4.5. INTERACTIONS MEDICAMENTEUSES
Association à prendre en compte avec les anticoagulants oraux.

4.8. EFFETS INDESIRABLES
Les effets indésirables sont classés par système-organe et par fréquence.
"""


def test_rubriques_cibles():
    assert RUBRIQUES_CIBLES == (
        "indications", "contre_indications", "posologie",
        "interactions", "effets_indesirables",
    )


def test_detection_des_variantes_de_titres():
    assert detecter_rubrique_titre("4.1. INDICATIONS THERAPEUTIQUES") == "indications"
    assert detecter_rubrique_titre("4.2. POSOLOGIE ET MODE D'ADMINISTRATION") == "posologie"
    assert detecter_rubrique_titre("4.3. CONTRE-INDICATIONS") == "contre_indications"
    assert detecter_rubrique_titre("4.5. INTERACTIONS MEDICAMENTEUSES") == "interactions"
    assert detecter_rubrique_titre("4.8. EFFETS INDESIRABLES") == "effets_indesirables"


def test_extraction_conserve_les_citations_exactes():
    fiche = extraire_rubriques_document(TEXTE, {
        "doc_id": "d1", "medicament": "paracétamol", "source": "ansm_notice",
        "autorite": "3", "date_collecte": "2026-12-10",
    })
    assert fiche["doc_id"] == "d1"
    assert fiche["autorite"] == 3
    assert fiche["nb_trouvees"] == 5
    assert fiche["rubriques_manquantes"] == []

    par_rubrique = {r["rubrique"]: r for r in fiche["rubriques"]}
    for rubrique in RUBRIQUES_CIBLES:
        assert par_rubrique[rubrique]["trouve"] is True
        assert par_rubrique[rubrique]["texte_original"] in TEXTE
        assert par_rubrique[rubrique]["debut"] < par_rubrique[rubrique]["fin"]

    assert "douleurs légères" in par_rubrique["indications"]["texte_original"]
    assert par_rubrique["posologie"]["ligne_debut"] == 5


def test_rubrique_absente_sans_invention():
    fiche = extraire_rubriques_document(
        "Document sans aucun titre de rubrique.\n", {"doc_id": "d2"}
    )
    assert fiche["nb_trouvees"] == 0
    for rubrique in fiche["rubriques"]:
        assert rubrique["trouve"] is False
        assert rubrique["texte_original"] == ""
        assert rubrique["raison"]


def test_evaluation_calcule_precision_rappel_et_hit():
    annotations = [
        {
            "doc_id": "d1", "rubrique": "indications",
            "extrait_retrouve": "Traitement de l'hypertension artérielle.",
            "conforme_manuel": "oui",
        },
        {
            "doc_id": "d1", "rubrique": "posologie",
            "extrait_retrouve": "Prendre 1 comprimé le matin.",
            "conforme_manuel": "non",
        },
        {
            "doc_id": "d1", "rubrique": "interactions",
            "extrait_retrouve": "Association avec la warfarine.",
            "conforme_manuel": "oui",
        },
        {
            "doc_id": "d2", "rubrique": "contre_indications",
            "extrait_retrouve": "", "conforme_manuel": "absent",
        },
    ]
    extractions = [{
        "doc_id": "d1",
        "rubriques": [
            {
                "rubrique": "indications", "trouve": True,
                "texte_original": "Traitement de l'hypertension artérielle.",
            },
            {
                "rubrique": "posologie", "trouve": True,
                "texte_original": "Prendre 2 comprimés le soir.",
            },
            {
                "rubrique": "interactions", "trouve": False,
                "texte_original": "",
            },
        ],
    }]

    resultat = evaluer_echantillon_manuel(annotations, extractions)
    assert resultat["statut"] == "ok"
    assert (resultat["tp"], resultat["fp"], resultat["fn"], resultat["tn"]) == (1, 1, 1, 1)
    assert resultat["precision"] == pytest.approx(0.5)
    assert resultat["rappel"] == pytest.approx(0.5)
    assert resultat["taux_couverture"] == pytest.approx(2 / 3)
    assert resultat["taux_hit"] == pytest.approx(1 / 3)
    assert resultat["taux_conformite"] == pytest.approx(0.25)

    classes = {
        (d["doc_id"], d["rubrique"]): d["classification"]
        for d in resultat["details"]
    }
    assert classes[("d1", "indications")] == "vrai_positif"
    assert classes[("d1", "posologie")] == "faux_positif"
    assert classes[("d1", "interactions")] == "faux_negatif"
    assert classes[("d2", "contre_indications")] == "vrai_negatif"


def test_evaluation_depuis_csv_et_jsonl(tmp_path):
    csv_path = tmp_path / "annotations.csv"
    csv_path.write_text(
        "doc_id,medicament,source,rubrique,extrait_retrouve,conforme_manuel,commentaire\n"
        "d1,paracétamol,ansm_notice,indications,"
        "\"Traitement de l'hypertension artérielle.\",oui,\n",
        encoding="utf-8",
    )
    jsonl_path = tmp_path / "extractions.jsonl"
    jsonl_path.write_text(json.dumps({
        "doc_id": "d1",
        "rubriques": [{
            "rubrique": "indications",
            "trouve": True,
            "texte_original": "Traitement de l'hypertension artérielle.",
        }],
    }, ensure_ascii=False) + "\n", encoding="utf-8")

    resultat = evaluer_echantillon_manuel(csv_path, jsonl_path)
    assert resultat["n"] == 1
    assert resultat["tp"] == 1
    assert resultat["precision"] == pytest.approx(1.0)
    assert resultat["rappel"] == pytest.approx(1.0)
    assert resultat["taux_hit"] == pytest.approx(1.0)
