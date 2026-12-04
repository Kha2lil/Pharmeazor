"""R2 : identité du produit (matcher réutilisé). R1/R11 : passage concerné par le produit."""
from src.regles import identite as idm
from src.regles.corpus import charger_passages  # noqa: F401  (vérifie l'import)


def test_marque_connue_resolue(donnees):
    r = idm.identifier("doliprane", donnees.dico)
    assert r.statut == "ok" and r.dci == "paracétamol"


def test_nom_proche_ambigu_pas_de_reponse(donnees):
    # « moliprane » est signalé ambigu dans evaluate.py (CAS_TEST)
    assert idm.identifier("moliprane", donnees.dico).statut == "ambigu"


def test_inconnu(donnees):
    assert idm.identifier("xyz_inconnu_999", donnees.dico).statut == "inconnu"


def test_detensiel_passages_concernes(donnees, passages):
    det = idm.identifier("DETENSIEL", donnees.dico)
    assert det.ok and det.dosage == "10MG"
    ps = passages("cacef4c8633a", "c723e3a63954")   # ANPP et BDPM, même produit
    for p in ps.values():
        ok, raison = idm.concorde(p.texte, det)
        assert ok, f"{p.doc_id} : {raison}"


def test_mibral_passages_concernes(donnees, passages):
    mib = idm.identifier("MIBRAL", donnees.dico)
    assert mib.ok and mib.dosage == "5MG"
    for d, p in passages("32c42dd29237", "696ea726f432").items():
        ok, raison = idm.concorde(p.texte, mib)
        assert ok, f"{d} : {raison}"


def test_amlor_10mg_rejete_pour_amlor_5mg_du_dictionnaire(donnees, passages):
    # Le texte BDPM porte le titre « AMLOR 10 mg, gélule » ; le dictionnaire indique 5MG.
    # Le passage ne doit pas être confirmé comme AMLOR 5 mg (R1/R11).
    amlor = idm.identifier("AMLOR", donnees.dico)
    assert amlor.ok and amlor.dosage == "5MG"
    p = passages("1c35c104cbdd")["1c35c104cbdd"]
    ok, raison = idm.concorde(p.texte, amlor)
    assert not ok and "10 mg" in raison