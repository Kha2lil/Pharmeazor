"""Processus complet : les règles encadrent le LLM. Le LLM est remplacé par une fonction de test
qui renvoie des réponses écrites à la main ; aucun appel réseau n'est effectué."""
from src.rag.prompt import construire
from src.regles import orchestrateur as orch


def _llm(*reponses):
    """Renvoie les réponses fixées une à une et compte les appels."""
    file = list(reponses)
    compte = {"n": 0}

    def appel(messages):
        compte["n"] += 1
        return file.pop(0) if file else file_vide
    appel.compte = compte
    file_vide = "Réponse vide [cacef4c8633a]."
    return appel


def test_refus_sans_appel_llm(donnees, passages):
    llm = _llm()
    r = orch.repondre("Quel médicament prendre pour mes douleurs ?", {}, donnees,
                      llm=llm, constructeur=construire)
    assert r.statut == "refus" and llm.compte["n"] == 0


def test_produit_ambigu_sans_appel_llm(donnees, passages):
    llm = _llm()
    r = orch.repondre("Quelle est la posologie de moliprane ?", {}, donnees, produit_saisi="moliprane",
                      llm=llm, constructeur=construire)
    assert r.statut == "clarification" and llm.compte["n"] == 0


def test_reponse_valide_affichee_avec_sources(donnees, passages):
    ps = passages("cacef4c8633a", "c723e3a63954")
    rep = ("La dose maximale recommandée est de 20 mg une fois par jour "
           "[cacef4c8633a] [c723e3a63954].")
    r = orch.repondre("Quelle est la posologie maximale de DETENSIEL ?", ps, donnees,
                      produit_saisi="DETENSIEL", llm=_llm(rep), constructeur=construire)
    assert r.statut == "ok" and r.appels_llm == 1
    assert "Sources :" in r.texte and "[cacef4c8633a]" in r.texte


def test_regeneration_puis_reponse_acceptee(donnees, passages):
    ps = passages("cacef4c8633a")
    mauvaise = "La dose est de 20 mg, sans risque [cacef4c8633a]."
    bonne = "La dose maximale est de 20 mg par jour [cacef4c8633a]."
    llm = _llm(mauvaise, bonne)
    r = orch.repondre("Quelle est la posologie maximale de DETENSIEL ?", ps, donnees,
                      produit_saisi="DETENSIEL", llm=llm, constructeur=construire)
    assert r.statut == "ok" and r.appels_llm == 2


def test_deux_echecs_donnent_message_fixe(donnees, passages):
    ps = passages("cacef4c8633a")
    mauvaise = "Aucun risque : 5 ans [cacef4c8633a]."
    r = orch.repondre("Quelle est la posologie maximale de DETENSIEL ?", ps, donnees,
                      produit_saisi="DETENSIEL", llm=_llm(mauvaise, mauvaise), constructeur=construire)
    assert r.statut == "bloque" and r.appels_llm == 2
    assert "Aucun risque" not in r.texte  # la réponse fautive n'est jamais affichée


def test_niveau_d_interaction_impose_par_le_code(donnees, passages):
    ps = passages("cacef4c8633a")
    rep = "Les deux médicaments peuvent être associés sous surveillance [cacef4c8633a]."
    r = orch.repondre("Peut-on associer bisoprolol et amlodipine ?", ps, donnees,
                      produit_saisi="bisoprolol", autre_produit="amlodipine",
                      llm=_llm(rep), constructeur=construire)
    assert r.statut == "ok"
    assert "« À prendre en compte »" in r.texte


def test_paracetamol_sans_ligne_message_de_non_couverture(donnees, passages):
    ps = passages("cacef4c8633a")
    rep = "Le tableau consulté n'indique rien sur cette association [cacef4c8633a]."
    r = orch.repondre("Le paracétamol est-il compatible avec le bisoprolol ?", ps, donnees,
                      produit_saisi="bisoprolol", autre_produit="paracétamol",
                      llm=_llm(rep), constructeur=construire)
    assert r.statut == "ok" and "ne couvre pas paracétamol" in r.texte


def test_contexte_patient_ajoute_les_limites(donnees, passages):
    ps = passages("cacef4c8633a")
    rep = "La dose maximale recommandée est de 20 mg par jour [cacef4c8633a]."
    r = orch.repondre("Une patiente de 74 ans prend DETENSIEL : quelle est la posologie maximale ?",
                      ps, donnees, produit_saisi="DETENSIEL", llm=_llm(rep), constructeur=construire)
    assert "ne peut pas conclure" in r.texte


def test_mibral_desaccord_affiche_sans_arbitrage(donnees, passages):
    ps = passages("32c42dd29237", "696ea726f432")
    rep = "La posologie maximale de MIBRAL 5 mg est indiquée dans deux RCP ANPP [32c42dd29237] [696ea726f432]."
    r = orch.repondre("Quelle est la posologie maximale de MIBRAL 5 mg ?", ps, donnees,
                      produit_saisi="MIBRAL", llm=_llm(rep), constructeur=construire)
    assert r.statut == "ok"
    assert "aucune n'est retenue" in r.texte