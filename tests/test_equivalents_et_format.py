"""Tests R12 (équivalents en Algérie), R13 (provenance étrangère) et format CDC (a)(b)(c)(d)."""
from src.rag.prompt import construire
from src.regles import equivalents as eq_mod
from src.regles import identite as idm
from src.regles import orchestrateur as orch


def _llm_fixe(texte):
    def appel(_messages):
        return texte
    return appel


def test_equivalents_trouves_meme_dci_dosage_forme():
    dico = [
        {"alias": "DOLIPRANE", "marque": "DOLIPRANE", "dci": "paracétamol", "forme": "COMPRIME", "dosage": "500MG", "statut": "active"},
        {"alias": "DOLI-BIEN", "marque": "DOLI-BIEN", "dci": "paracétamol", "forme": "COMPRIME", "dosage": "500MG", "statut": "active"},
        {"alias": "DOLYC", "marque": "DOLYC", "dci": "paracétamol", "forme": "COMPRIME", "dosage": "1000MG", "statut": "active"},
        {"alias": "PARACETAL", "marque": "PARACETAL", "dci": "paracétamol", "forme": "COMPRIME", "dosage": "500MG", "statut": "retire"},
    ]
    ident = idm.Identite("ok", "DOLIPRANE", "DOLIPRANE", "paracétamol", "COMPRIME", "500MG", "active")
    eqs = eq_mod.trouver_equivalents(ident, dico)
    assert [e["marque"] for e in eqs] == ["DOLI-BIEN"]


def test_format_quatre_sections_cdc(donnees, passages):
    ps = passages("cacef4c8633a")
    rep = "La dose maximale recommandée est de 20 mg par jour [cacef4c8633a]."
    r = orch.repondre(
        "Quelle est la posologie maximale de DETENSIEL ?",
        ps,
        donnees,
        produit_saisi="DETENSIEL",
        llm=_llm_fixe(rep),
        constructeur=construire,
    )
    assert r.statut == "ok"
    for section in ("(a)", "(b)", "(c)", "(d)"):
        assert section in r.texte