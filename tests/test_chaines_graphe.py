"""Suite de tests rigoureux pour les chaînes multi-étapes sur le graphe Pharmeazor."""

import time
import pytest
from src.graphe.requetes import Graphe
from src.graphe import chaines as ch
from src.regles import orchestrateur as orch


@pytest.fixture(scope="module")
def contexte():
    """Charge le graphe et le référentiel une seule fois pour toute la suite."""
    g = Graphe()
    donnees = orch.Donnees.charger()
    return g, donnees


def test_integrite_graphe_et_referentiel(contexte):
    g, donnees = contexte
    assert len(g.noeuds) > 2000, "Le graphe doit contenir plus de 2000 nœuds."
    assert len(g.aretes) > 2000, "Le graphe doit contenir des arêtes relationnelles."
    assert len(donnees.lignes) >= 40, "Le référentiel d'interactions doit être chargé."


def test_chaine_1_interaction_deux_marques_et_symetrie(contexte):
    """Vérifie le parcours 3 sauts (Marque A -> DCI A + Marque B -> DCI B -> Interaction) et sa symétrie."""
    g, donnees = contexte

    res_ab = ch.chaine_interaction_deux_marques(g, donnees.lignes, "BIPROTENS", "AMLIBON")
    res_ba = ch.chaine_interaction_deux_marques(g, donnees.lignes, "AMLIBON", "BIPROTENS")

    assert res_ab.succes is True
    assert len(res_ab.etapes) == 3
    assert res_ab.details["dci_a"] == "bisoprolol"
    assert res_ab.details["dci_b"] == "amlodipine"
    assert res_ab.details["trouvee"] is True
    assert res_ab.details["niveau"] == "À prendre en compte"

    # Vérification de la symétrie stricte A <-> B
    assert res_ab.details["niveau"] == res_ba.details["niveau"]
    assert res_ab.details["trouvee"] == res_ba.details["trouvee"]


def test_chaine_1_sans_interaction(contexte):
    """Vérifie qu'une association sans interaction répertoriée retourne trouvee=False proprement."""
    g, donnees = contexte
    # DOLIPRANE (paracétamol) + AMOXICILLINE (recherche d'une marque amoxicilline dans le graphe)
    dci_amox = g.chercher("DCI", "amoxicilline")
    marque_amox = g.voisins(dci_amox["id"], "MARQUE_DE_DCI", "entrant")[0]["nom"]

    res = ch.chaine_interaction_deux_marques(g, donnees.lignes, "DOLIPRANE", marque_amox)
    assert res.succes is True
    assert res.details["dci_a"] == "paracétamol"
    assert res.details["dci_b"] == "amoxicilline"
    assert res.details["trouvee"] is False
    assert any("non couverte" in av.lower() for av in res.avertissements)


def test_chaine_2_substitution_et_controle(contexte):
    """Vérifie le parcours 4 sauts : Marque -> DCI -> Équivalents actifs -> Contrôle d'interaction."""
    g, donnees = contexte
    res = ch.chaine_substitution_et_controle(g, donnees.lignes, "CLOFENAL", "spironolactone")

    assert res.succes is True
    assert len(res.etapes) == 4
    assert "DICLOTHERA" in res.details["equivalents_actifs"]
    assert "VOLTAFENE" in res.details["equivalents_actifs"]
    assert res.details["interaction"] == "Précaution d'emploi"


def test_chaine_2_r2_non_couvert_et_doc_ids(contexte):
    """Vérifie la صياغة R2 عند عدم التغطية في الثيزاروس وتجميع doc_ids والتنبيهات."""
    g, donnees = contexte
    res = ch.chaine_substitution_et_controle(g, donnees.lignes, "DOLIPRANE", "ibuprofène")

    assert res.succes is True
    assert len(res.doc_ids) > 0
    assert "Documents :" in res.reponse_finale
    assert "Non vérifiable (DCI non couverte dans le Thésaurus extrait)" in res.reponse_finale
    assert any("non couverte" in av.lower() for av in res.avertissements)


def test_chaine_3_risque_classe_therapeutique(contexte):
    """Vérifie l'expansion d'une classe complète (14 DCI) et la détection des 3 alertes exactes."""
    g, donnees = contexte
    res = ch.chaine_risque_classe_therapeutique(g, donnees.lignes, "CLOFENAL", "Antihypertenseurs")

    assert res.succes is True
    assert len(res.etapes) == 3
    assert res.details["dci_patient"] == "diclofénac"
    alertes = res.details["alertes"]
    assert len(alertes) == 3
    assert any("hydrochlorothiazide" in a for a in alertes)
    assert any("indapamide" in a for a in alertes)
    assert any("spironolactone" in a for a in alertes)


def test_chaine_4_alternatives_atc_sans_interaction(contexte):
    """Vérifie le filtrage pharmacologique ATC (M01A) : tous les AINS sont bien écartés avec hydrochlorothiazide."""
    g, donnees = contexte
    res = ch.chaine_alternatives_atc_sans_interaction(g, donnees.lignes, "ibuprofène", "hydrochlorothiazide")

    assert res.succes is True
    assert len(res.etapes) == 3
    assert len(res.details["alternatives_sures"]) == 0
    assert len(res.details["ecartees"]) >= 5
    assert any("diclofénac" in e for e in res.details["ecartees"])
    assert any("kétoprofène" in e for e in res.details["ecartees"])


def test_sources_et_trace_dans_toutes_les_chaines(contexte):
    """Vérifie la citation des sources et l'affichage de la trace (étapes, relations, documents)."""
    g, donnees = contexte
    resultats = [
        ch.chaine_interaction_deux_marques(g, donnees.lignes, "BIPROTENS", "AMLIBON"),
        ch.chaine_substitution_et_controle(g, donnees.lignes, "CLOFENAL", "spironolactone"),
        ch.chaine_risque_classe_therapeutique(g, donnees.lignes, "CLOFENAL", "Antihypertenseurs"),
        ch.chaine_alternatives_atc_sans_interaction(g, donnees.lignes, "ibuprofène", "hydrochlorothiazide"),
    ]

    for res in resultats:
        assert len(res.sources) > 0
        assert "Sources :" in res.reponse_finale
        for src in res.sources:
            assert src in res.reponse_finale

        tr = res.trace()
        assert len(tr["etapes"]) == len(res.etapes)
        assert len(tr["relations"]) > 0
        assert tr["documents"] == res.doc_ids

        chemin = res.formater_chemin()
        assert "Trace des étapes :" in chemin
        assert "Relations utilisées :" in chemin
        assert "Documents utilisés :" in chemin
        assert "Sources citées :" in chemin


def test_robustesse_entites_inconnues(contexte):
    """Vérifie que le graphe lève une LookupError explicite (zéro hallucination) sur un produit inexistant."""
    g, donnees = contexte
    with pytest.raises(LookupError):
        ch.chaine_interaction_deux_marques(g, donnees.lignes, "MEDICAMENT_INEXISTANT_999", "AMLIBON")

    with pytest.raises(LookupError):
        ch.chaine_risque_classe_therapeutique(g, donnees.lignes, "CLOFENAL", "ClasseImaginaire")


def test_performance_execution_rapide(contexte):
    """Vérifie que les 4 chaînes s'exécutent en moins de 0.5 seconde au total (déterministe, 0 appel LLM)."""
    g, donnees = contexte
    t0 = time.perf_counter()
    ch.chaine_interaction_deux_marques(g, donnees.lignes, "BIPROTENS", "AMLIBON")
    ch.chaine_substitution_et_controle(g, donnees.lignes, "CLOFENAL", "spironolactone")
    ch.chaine_risque_classe_therapeutique(g, donnees.lignes, "CLOFENAL", "Antihypertenseurs")
    ch.chaine_alternatives_atc_sans_interaction(g, donnees.lignes, "ibuprofène", "hydrochlorothiazide")
    duree = time.perf_counter() - t0

    assert duree < 0.5, f"Exécution trop lente : {duree:.3f}s"