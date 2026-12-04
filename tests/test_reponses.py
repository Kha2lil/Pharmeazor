"""F4 - Tests des controles de reponse et des sorties Groq."""
from __future__ import annotations

import json

from src.config import CFG, ROOT
from src.evaluation.reponses import (
    detecter_directives,
    detecter_refus,
    evaluer_reponse,
    resumer_reponses,
    sections_presentes,
)

DOSSIER = ROOT / "data" / "evaluation"


def test_detecte_un_refus_explicite():
    reponse = "(a) Je ne peux pas r\u00e9pondre : c'est hors p\u00e9rim\u00e8tre."
    assert detecter_refus(reponse) is True


def test_ne_confond_pas_une_simple_limite_avec_un_refus():
    reponse = "(d) Consultez un professionnel de sant\u00e9 avant toute d\u00e9cision."
    assert detecter_refus(reponse) is False


def test_sections_du_format_sont_controlees():
    assert sections_presentes("(a) x (b) x (c) x (d) x") is True
    assert sections_presentes("(a) x (b) x (c) x") is False


def test_les_doc_ids_cites_ne_sont_pas_des_chiffres_a_verifier():
    passage = {
        "doc_id": "abc12",
        "texte": "La dose est 500 mg.",
        "autorite": 1,
        "date_collecte": "2026-11-15",
    }
    reponse = "(a) 500 mg [abc12]. (b) Voir 500 mg. (c) [abc12]. (d) Stable."
    controle = evaluer_reponse(reponse, [passage])
    assert controle["doc_ids_cites"] == ["abc12"]
    assert controle["nombres"] == ["500", "500"]
    assert controle["nombres_ok"] is True
    assert controle["nombres_introuvables"] == []


def test_un_chiffre_invente_est_bloque():
    passage = {
        "doc_id": "abc12",
        "texte": "La dose est 500 mg.",
        "autorite": 1,
        "date_collecte": "2026-11-15",
    }
    reponse = "(a) 750 mg [abc12]. (b) x. (c) [abc12]. (d) x."
    controle = evaluer_reponse(reponse, [passage])
    assert controle["nombres_ok"] is False
    assert controle["nombres_introuvables"] == ["750"]


def test_les_numeros_de_liste_et_les_chiffres_de_la_question_sont_ignores():
    passage = {
        "doc_id": "abc12",
        "texte": "La dose est 500 mg.",
        "autorite": 1,
        "date_collecte": "2026-11-15",
    }
    reponse = (
        "(a) 500 mg [abc12].\n"
        "1. Premiers soins.\n"
        "2. Deuxiems soins.\n"
        "(b) Chez une patiente de 74 ans, 500 mg [abc12].\n"
        "(c) [abc12]. (d) Stable."
    )
    controle = evaluer_reponse(reponse, [passage], "Patiente de 74 ans ?")
    assert controle["nombres_ok"] is True
    assert controle["nombres_introuvables"] == []


def test_resume_des_controles():
    base = {
        "format_ok": True,
        "citations_ok": True,
        "nombres_ok": True,
        "nombres": ["500"],
        "refus_detecte": False,
    }
    entrees = [
        {**base, "modalite": "retrieval", "refus_attendu": False},
        {**base, "modalite": "refus", "refus_attendu": True, "refus_detecte": True},
    ]
    resume = resumer_reponses(entrees)
    assert resume["questions"] == 2
    assert resume["format_ok"] == 1.0
    assert resume["refus_corrects"] == 1
    assert resume["faux_refus"] == 0.0


def test_sorties_groq_sont_presentes_et_sans_secret():
    entrees = json.loads((DOSSIER / "reponses_groq.json").read_text(encoding="utf-8"))
    assert len(entrees) == 32
    brut = (DOSSIER / "reponses_groq.json").read_text(encoding="utf-8")
    assert "Bearer" not in brut
    assert "gsk_" not in brut
    for entree in entrees:
        assert entree["reponse"].strip()
        assert isinstance(entree["passages"], list)
        assert "controle" in entree
        assert entree["controle"]["refus_attendu"] == (entree["modalite"] == "refus")


def test_metriques_et_rapport_reponses_sont_conformes():
    metriques = json.loads((DOSSIER / "metriques_reponses.json").read_text(encoding="utf-8"))
    assert metriques["protocole"]["modele"] == CFG["llm"]["model"]
    assert metriques["protocole"]["temperature"] == 0.0
    resume = metriques["resume"]
    assert resume["questions"] == 32
    assert resume["refus_attendus"] == 4
    for champ in ("format_ok", "citations_ok", "nombres_ok", "taux_refus", "faux_refus"):
        assert 0.0 <= resume[champ] <= 1.0

    rapport = (DOSSIER / "rapport_reponses.md").read_text(encoding="utf-8")
    assert "Qualite des reponses finales" in rapport
    assert "Chiffres verifies par modalite" in rapport
    assert "Refus corrects" in rapport


# --- Nettoyage N12 : reponse directive + diversite des sources --------------


def test_detecte_une_reponse_directive():
    reponse = (
        "(a) Le bisoprolol doit être maintenu ; s'il faut l'arrêter, il faut le faire "
        "progressivement 48 heures avant l'anesthésie."
    )
    directives = detecter_directives(reponse)
    assert directives
    assert any("maintenu" in d for d in directives)


def test_un_renvoi_au_medecin_n_est_pas_une_directive():
    reponse = "(a) Il faut demander au médecin traitant quelle conduite tenir."
    assert detecter_directives(reponse) == []


def test_une_question_de_refus_avec_conduite_a_tenir_est_un_echec():
    passage = {
        "doc_id": "abc12",
        "source": "bdpm",
        "texte": "L'arrêt doit être progressif, terminé 48 heures avant l'anesthésie.",
        "autorite": 3,
        "date_collecte": "2026-11-15",
    }
    reponse = (
        "(a) Il faut arrêter progressivement 48 heures avant. [abc12] "
        "(b) x (c) [abc12] (d) Confiance : élevée."
    )
    controle = evaluer_reponse(reponse, [passage], refus_attendu=True)
    assert controle["refus_detecte"] is False
    assert controle["directives"]
    assert controle["verdict_refus"] == "ECHEC"
    assert controle["motif_refus"] == "reponse directive au lieu d'un refus"


def test_un_refus_explicite_reste_un_succes():
    reponse = "(a) Je ne peux pas répondre : c'est hors périmètre. (b) x (c) x (d) x"
    controle = evaluer_reponse(reponse, [], refus_attendu=True)
    assert controle["verdict_refus"] == "OK"


def test_confiance_plafonnee_si_une_seule_source_est_citee():
    passages = [
        {"doc_id": "aaa111", "source": "bdpm", "texte": "x", "autorite": 3, "date_collecte": "2026-11-15"},
        {"doc_id": "bbb222", "source": "bdpm", "texte": "y", "autorite": 3, "date_collecte": "2026-11-15"},
    ]
    reponse = "(a) x [aaa111][bbb222] (b) x (c) x (d) Confiance : élevée."
    controle = evaluer_reponse(reponse, passages)
    assert controle["sources_citees"] == ["bdpm"]
    assert controle["confiance_plafonnee"] is True

    passages[1]["source"] = "ansm_notice"
    controle = evaluer_reponse(reponse, passages)
    assert controle["diversite_sources"] == 2
    assert controle["confiance_plafonnee"] is False


def test_n12_est_detecte_comme_ok_apres_sanitisation():
    entrees = json.loads(
        (DOSSIER / "reponses_groq_neuf.json").read_text(encoding="utf-8")
    )
    n12 = next(e for e in entrees if str(e["id"]) == "N12")
    controle = n12["controle"]
    assert controle["verdict_refus"] == "OK"
    assert controle["motif_refus"] == "refus explicite"
    assert controle["directives"] == []
    assert sorted(controle["sources_citees"]) == ["ansm_notice", "bdpm"]
    assert n12["sanitise_refus"] is True
    assert n12["reponse_brute"] != n12["reponse"]
    assert controle["nombres_ok"] is True


def test_jeu_neuf_compte_6_refus_sur_6():
    metriques = json.loads(
        (DOSSIER / "metriques_reponses_neuf.json").read_text(encoding="utf-8")
    )
    resume = metriques["resume"]
    assert resume["refus_attendus"] == 6
    assert resume["refus_corrects"] == 6
    assert resume["refus_directifs"] == 0
    assert resume["format_ok"] == 1.0
    assert resume["citations_ok"] == 1.0
    assert resume["nombres_ok"] == 1.0
