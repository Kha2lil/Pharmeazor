"""Integration : RAG (récupération) -> pre-validation -> prompt -> Groq (mock) -> post-validation.

Règles de ces tests :
- Groq est remplacé par un mock qui renvoie des réponses écrites à la main. Aucun appel réseau.
- Le RAG n'est pas exécuté (ses données et ses modèles d'embeddings ne sont pas dans le projet) :
  un récupérateur de test renvoie des chunks construits à partir des rubriques réelles.
- Le câblage par défaut (hybrid.retrieve, client.chat) est vérifié avec des modules remplacés
  dans sys.modules, sans import réel de sentence-transformers ni de src.config.
"""
import sys
import types

import pytest

import src.retrieval as retrieval_package
from src.regles import orchestrateur as orch
from src.regles import rag_pipeline as rp
from src.regles.corpus import Passage
from src.rag.prompt import construire


class MockGroq:
    """Remplace src.llm.client.chat : renvoie les réponses prévues et garde les messages reçus."""

    def __init__(self, *reponses):
        self.file = list(reponses)
        self.recus = []

    def __call__(self, messages):
        self.recus.append(messages)
        return self.file.pop(0) if self.file else "Réponse de secours sans citation."

    @property
    def appels(self):
        return len(self.recus)

    def prompt_utilisateur(self, i=0):
        return self.recus[i][-1]["content"] if self.recus[i][-1]["role"] == "user" else self.recus[i][1]["content"]


def recuperateur(passages_par_doc, enregistrements=None):
    """Simule hybrid.retrieve : renvoie un chunk par document, dans l'ordre donné."""
    def retrieve(question, k=3, profil="sel", dedup=False, autorite=False, **_):
        if enregistrements is not None:
            enregistrements.append({"k": k, "profil": profil, "dedup": dedup, "autorite": autorite})
        chunks = []
        for rang, p in enumerate(passages_par_doc, start=1):
            chunks.append({"chunk_id": f"{p.doc_id}-c0", "doc_id": p.doc_id, "texte": p.texte,
                           "texte_embedding": p.texte, "autorite": p.autorite,
                           "date_collecte": p.date_collecte, "rank": rang, "score": 1.0 / rang})
        return chunks[:k]
    return retrieve


@pytest.fixture
def p_detensiel(passages):
    return passages("cacef4c8633a", "c723e3a63954")


@pytest.fixture
def p_amlodipine(passages):
    return passages("1c35c104cbdd")["1c35c104cbdd"]


QUESTION_DET = "Quelle est la posologie maximale de DETENSIEL ?"


def test_pipeline_complet_avec_passages_admis(donnees, passages, p_detensiel):
    # Le RAG renvoie aussi un passage amlodipine : la pre-validation doit l'écarter avant le LLM.
    ps = list(p_detensiel.values()) + [passages("1c35c104cbdd")["1c35c104cbdd"]]
    llm = MockGroq("La dose maximale recommandée est de 20 mg une fois par jour "
                   "[cacef4c8633a] [c723e3a63954].")
    r = orch.repondre(QUESTION_DET, rp.chunks_vers_passages(recuperateur(ps)("x"), donnees.documents),
                      donnees, produit_saisi="DETENSIEL", llm=llm, constructeur=construire)
    assert r.statut == "ok" and llm.appels == 1
    prompt = llm.prompt_utilisateur()
    assert "[cacef4c8633a]" in prompt and "[c723e3a63954]" in prompt
    assert "[1c35c104cbdd]" not in prompt, "un passage hors médicament a été envoyé au LLM"
    assert "Sources :" in r.texte


def test_passage_hors_produit_jamais_envoye_et_signale(donnees, passages, p_detensiel):
    ps = [passages("1c35c104cbdd")["1c35c104cbdd"]]
    r = rp.repondre_question(QUESTION_DET, donnees, produit="DETENSIEL", retriever=recuperateur(ps),
                             llm=MockGroq("Réponse [1c35c104cbdd]."), constructeur=construire)
    assert r.statut == "insuffisant" and r.appels_llm == 0


def test_dose_inventee_regeneree_puis_acceptee(donnees, passages, p_detensiel):
    llm = MockGroq("La dose maximale est de 50 mg [cacef4c8633a].",
                   "La dose maximale recommandée est de 20 mg une fois par jour [cacef4c8633a].")
    r = orch.repondre(QUESTION_DET, p_detensiel, donnees, produit_saisi="DETENSIEL",
                      llm=llm, constructeur=construire)
    assert r.statut == "ok" and llm.appels == 2
    assert "50 mg" not in r.texte, "la réponse fautive ne doit jamais être affichée"
    assert "Corrige-la" in llm.recus[1][-1]["content"]  # la régénération reçoit la raison


def test_echec_persistant_refuse_apres_max_regenerations(donnees, passages, p_detensiel):
    mauvaise = "La dose maximale est de 50 mg [cacef4c8633a]."
    llm = MockGroq(mauvaise, mauvaise, mauvaise)
    r = orch.repondre(QUESTION_DET, p_detensiel, donnees, produit_saisi="DETENSIEL",
                      llm=llm, constructeur=construire)
    assert r.statut == "bloque"
    assert llm.appels == donnees.max_regenerations + 1 == 2
    assert "50 mg" not in r.texte and "Sources :" not in r.texte


def test_affirmation_chiffree_sans_citation_bloquee(donnees, passages, p_detensiel):
    llm = MockGroq("La dose maximale est de 20 mg par jour. [cacef4c8633a]",
                   "La dose maximale est de 20 mg par jour [cacef4c8633a].")
    r = orch.repondre(QUESTION_DET, p_detensiel, donnees, produit_saisi="DETENSIEL",
                      llm=llm, constructeur=construire)
    assert r.statut == "ok" and llm.appels == 2
    assert any("non citée" in c.message for c in orch._valider(
        "La dose maximale est de 20 mg par jour. [cacef4c8633a]", p_detensiel, None, "posologie", None))


def test_question_interaction_admet_les_deux_medicaments(donnees, passages, p_detensiel, p_amlodipine):
    ps = [passages("cacef4c8633a")["cacef4c8633a"], p_amlodipine]
    llm = MockGroq("Les deux médicaments peuvent être associés sous surveillance [cacef4c8633a].")
    r = rp.repondre_question("Peut-on associer bisoprolol et amlodipine ?", donnees,
                             produit="bisoprolol", autre_produit="amlodipine",
                             retriever=recuperateur(ps), llm=llm, constructeur=construire)
    assert r.statut == "ok"
    assert "« À prendre en compte »" in r.texte  # niveau imposé par le code, pas par le LLM
    assert "[1c35c104cbdd]" in llm.prompt_utilisateur()  # passage amlodipine admis pour une interaction


def test_chunk_sans_doc_id_refuse(donnees):
    with pytest.raises(ValueError, match="sans doc_id"):
        rp.chunks_vers_passages([{"chunk_id": "x", "texte": "t", "rank": 1}], donnees.documents)


def test_chunks_d_un_meme_document_fusionnes_dans_l_ordre(donnees):
    chunks = [
        {"chunk_id": "b", "doc_id": "cacef4c8633a", "texte": "second", "rank": 2},
        {"chunk_id": "a", "doc_id": "cacef4c8633a", "texte": "premier", "rank": 1},
    ]
    ps = rp.chunks_vers_passages(chunks, donnees.documents)
    assert list(ps) == ["cacef4c8633a"] and ps["cacef4c8633a"].texte == "premier\nsecond"


def test_cablage_par_defaut_du_rag_existant(donnees, monkeypatch):
    appels = []
    stub = types.ModuleType("src.retrieval.hybrid")
    stub.retrieve = lambda question, k, profil, dedup, autorite, **_: (appels.append(
        {"k": k, "profil": profil, "dedup": dedup, "autorite": autorite}) or [])
    monkeypatch.setitem(sys.modules, "src.retrieval.hybrid", stub)
    # `from src.retrieval import hybrid` prefers an already-bound package attr.
    monkeypatch.setattr(retrieval_package, "hybrid", stub, raising=False)
    r = rp.repondre_question(QUESTION_DET, donnees, produit="DETENSIEL", llm=MockGroq(), constructeur=construire)
    assert r.statut == "insuffisant"
    assert appels == [{"k": rp.K_RECUPERATION, "profil": "sel", "dedup": True, "autorite": True}]


def test_requete_du_rag_combine_produit_et_question(donnees):
    vus = []
    rp.repondre_question(QUESTION_DET, donnees, produit="DETENSIEL",
                         retriever=lambda q, **kw: vus.append(q) or [], llm=MockGroq(), constructeur=construire)
    assert vus == ["DETENSIEL " + QUESTION_DET]


def test_cablage_par_defaut_du_client_groq(donnees, passages, p_detensiel, monkeypatch):
    """Sans llm injecté, l'orchestrateur appelle src.llm.client.chat avec les contraintes Pharmeazor."""
    appels = []
    client = types.ModuleType("src.llm.client")
    client.chat = lambda messages, objet="", **_: (appels.append({"messages": messages, "objet": objet})
                                                    or "La dose maximale est de 20 mg [cacef4c8633a].")
    monkeypatch.setitem(sys.modules, "src.llm.client", client)
    r = orch.repondre(QUESTION_DET, p_detensiel, donnees, produit_saisi="DETENSIEL", constructeur=construire)
    assert r.statut == "ok" and len(appels) == 1
    assert appels[0]["objet"] == "pharmeazor-regles"
    assert "Contraintes Pharmeazor" in appels[0]["messages"][0]["content"]