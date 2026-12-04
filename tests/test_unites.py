"""R4 : chaque couple nombre + unité doit figurer dans un passage cité."""
from src.regles.resultat import BLOQUANT
from src.regles.unites import verifier_unites


def test_unite_identique_acceptee():
    assert verifier_unites("La dose maximale est de 20 mg par jour.",
                           ["la posologie maximale recommandée est de 20 mg une fois par jour"]) == []


def test_unite_differente_bloquee():
    # Cas prévu par le plan : « 5 ans » ne peut pas s'appuyer sur « 5 mg »
    c = verifier_unites("Le traitement dure 5 ans.", ["posologie initiale de 5 mg une fois par jour"])
    assert len(c) == 1 and c[0].gravite == BLOQUANT


def test_decimale_virgule_et_point_equivalents():
    assert verifier_unites("1,50 g par jour", ["en trois prises : 1.50 g par jour"]) == []


def test_annee_sans_unite_ignoree():
    assert verifier_unites("Version publiée en 2026, à consulter.", ["texte"]) == []