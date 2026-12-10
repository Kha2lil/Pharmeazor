"""R3 : citations existantes et concernant le produit. R5 : type de source admis."""
from src.regles.citations import verifier_citations
from src.regles.resultat import BLOQUANT


def test_citation_valide(passages):
    ps = passages("cacef4c8633a")
    rep = "La posologie habituelle est d'un comprimé de DETENSIEL 10 mg une fois par jour [cacef4c8633a]."
    assert verifier_citations(rep, ps, "bisoprolol", "posologie") == []


def test_citation_hors_passages_bloquee(passages):
    ps = passages("cacef4c8633a")
    c = verifier_citations("Dose maximale 20 mg [32c42dd29237].", ps, "bisoprolol", "posologie")
    assert any("n'appartient pas" in x.message for x in c)


def test_passage_d_un_autre_medicament_bloque(passages):
    # Le document amlodipine ne peut pas appuyer une affirmation sur le bisoprolol
    ps = passages("1c35c104cbdd")
    c = verifier_citations("Dose maximale 10 mg [1c35c104cbdd].", ps, "bisoprolol", "posologie")
    assert any(x.gravite == BLOQUANT and "ne concerne pas" in x.message for x in c)


def test_tableau_d_interactions_non_admis_pour_posologie(passages, documents):
    thes = next(d for d, r in documents.items() if r["source"] == "thesaurus")
    ps = passages(thes)
    c = verifier_citations(f"La posologie est de 10 mg [{thes}].", ps, "", "posologie")
    assert any(x.gravite == BLOQUANT and x.regle == "R5" for x in c)


def test_reponse_sans_citation_bloquee(passages):
    c = verifier_citations("La posologie habituelle est de un comprimé par jour pour cet adulte.",
                           passages("cacef4c8633a"), "bisoprolol", "posologie")
    assert any("Aucune affirmation" in x.message for x in c)