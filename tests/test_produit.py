"""R11 : forme et dosage. Un passage qui nomme la marque avec un autre dosage est signalé."""
from src.regles.produit import verifier_produit


def test_flagyl_250_signale_contre_500_du_dictionnaire(donnees, passages):
    # Dictionnaire : FLAGYL OVULE VAGINALE 500MG ; RCP ANPP : « FLAGYL® 250mg, comprimé pelliculé »
    fl = __import__("src.regles.identite", fromlist=["x"]).identifier("FLAGYL", donnees.dico)
    assert fl.ok
    texte = passages("fb30c8776e94")["fb30c8776e94"].texte
    avert = verifier_produit(fl, [texte])
    assert any("250 mg" in a.message for a in avert)


def test_amlor_10mg_signale_contre_5mg_du_dictionnaire(donnees, passages):
    amlor = __import__("src.regles.identite", fromlist=["x"]).identifier("AMLOR", donnees.dico)
    texte = passages("1c35c104cbdd")["1c35c104cbdd"].texte
    avert = verifier_produit(amlor, [texte])
    assert any("10 mg" in a.message for a in avert)


def test_forme_inconnue_signalee(donnees):
    # Une marque sans forme renseignée dans le dictionnaire ne permet pas d'équivalence
    from src.regles.identite import Identite
    sans_forme = Identite("ok", "x", "X", "y", "", "10MG", "active")
    avert = verifier_produit(sans_forme, [])
    assert any("équivalence" in a.message for a in avert)