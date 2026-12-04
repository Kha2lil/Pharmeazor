"""R1 : précédence des sources, désaccords signalés, pas d'arbitrage à égalité de rang."""
from src.regles import identite as idm
from src.regles import precedence as pr
from src.regles.resultat import AVERTISSEMENT, INFO


def _valeurs(donnees, passages, saisie, *doc_ids):
    ident = idm.identifier(saisie, donnees.dico)
    return pr.valeurs_produit(list(passages(*doc_ids).values()), ident)


def test_accord_detensiel_anpp_bdpm(donnees, passages):
    # Même produit, mêmes textes (artefacts PDF retirés) : aucun désaccord
    vals = _valeurs(donnees, passages, "DETENSIEL", "cacef4c8633a", "c723e3a63954")
    assert all(v.valeur == "20 mg" for v in vals)
    c = pr.comparer("posologie maximale", vals)
    assert any("accord" in x.message for x in c)
    assert not any(x.gravite == AVERTISSEMENT for x in c)


def test_desaccord_meme_rang_mibral_aucune_source_retenue(donnees, passages):
    # Deux RCP ANPP (rang 1) : 5 mg et 10 mg pour MIBRAL 5 mg. Aucune n'est retenue par le rang.
    vals = _valeurs(donnees, passages, "MIBRAL", "32c42dd29237", "696ea726f432")
    assert sorted(v.valeur for v in vals) == ["10 mg", "5 mg"]
    c = pr.comparer("posologie maximale", vals)
    avert = [x for x in c if x.gravite == AVERTISSEMENT]
    assert avert and "aucune n'est retenue" in avert[0].message


def test_amlor_10mg_non_compare_avec_mibral_5mg(donnees, passages):
    # AMLOR 10 mg (BDPM) et MIBRAL 5 mg : produits différents, pas de comparaison
    vals = (_valeurs(donnees, passages, "MIBRAL", "32c42dd29237")
            + _valeurs(donnees, passages, "AMLOR", "1c35c104cbdd"))
    c = pr.comparer("posologie maximale", vals)
    assert any(x.gravite == INFO and "1c35c104cbdd" in x.preuves for x in c)
    assert not any(x.gravite == AVERTISSEMENT for x in c)


def test_extraction_dose_maximale_rcp_reel(passages):
    assert pr.dose_maximale(passages("cacef4c8633a")["cacef4c8633a"].texte) == "20 mg"