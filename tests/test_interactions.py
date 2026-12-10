"""R6 : niveau copié tel quel. R7 : l'absence n'est pas une garantie."""
from src.regles import interactions as it
from src.regles.resultat import BLOQUANT


def test_paire_listee_niveau_exact(donnees):
    e = it.etat("bisoprolol", "amlodipine", donnees.lignes)
    assert e.code == "trouve" and e.niveau == "À prendre en compte"


def test_niveau_contradictoire_bloque(donnees):
    # Erreur E3 de la taxonomie : « À prendre en compte » transformé en contre-indication
    e = it.etat("bisoprolol", "amlodipine", donnees.lignes)
    c = it.verifier_niveau("Le bisoprolol et l'amlodipine sont une contre-indication.", e)
    assert any(x.gravite == BLOQUANT for x in c)


def test_niveau_exact_accepte(donnees):
    e = it.etat("bisoprolol", "amlodipine", donnees.lignes)
    assert it.verifier_niveau("Niveau « À prendre en compte » selon le tableau.", e) == []


def test_dci_non_couverte_paracetamol(donnees):
    # Le paracétamol n'a aucune ligne dans interactions_40.csv : pas de conclusion possible
    e = it.etat("paracétamol", "bisoprolol", donnees.lignes)
    assert e.code == "non_couvert" and "paracétamol" in e.non_couvertes


def test_paire_non_listee_entre_dci_couvertes(donnees):
    e = it.etat("amlodipine", "célécoxib", donnees.lignes)
    assert e.code == "non_listee"


def test_reassurance_interdite_bloquee():
    c = it.verifier_reassurance("Paracétamol et bisoprolol : aucun risque d'interaction.")
    assert any(x.gravite == BLOQUANT for x in c)


def test_aucune_interaction_sans_reference_au_tableau_bloquee():
    c = it.verifier_reassurance("Aucune interaction n'a été trouvée.")
    assert any(x.gravite == BLOQUANT for x in c)


def test_aucune_interaction_avec_reference_au_tableau_acceptee():
    assert it.verifier_reassurance(
        "Aucune interaction n'est listée dans le tableau consulté ; cela ne signifie pas l'absence de risque.") == []