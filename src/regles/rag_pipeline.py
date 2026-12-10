"""Pont entre le RAG existant (src/retrieval) et les règles.

Le RAG n'est pas reconstruit ici : on appelle `hybrid.retrieve` tel qu'il existe.
Ce module ne fait que :
- transformer les chunks renvoyés en Passage rattachés à documents.csv ;
- appeler l'orchestrateur, qui applique pre-validation, LLM et post-validation.
"""
from . import orchestrateur as orch
from .corpus import Passage
from .source_type import type_de

PROFIL_PAR_DEFAUT = "sel"        # profil de chunks utilisé par hybrid.retrieve
K_RECUPERATION = 20              # candidats demandés ; le filtrage par produit en retient moins
MAX_CHUNKS_PAR_DOC = 2


def _retriever_existant():
    from src.retrieval import hybrid
    return hybrid.retrieve


def chunks_vers_passages(chunks, documents, max_chunks_par_doc=MAX_CHUNKS_PAR_DOC):
    """Regroupe les chunks par document (ordre de rang), un Passage par doc_id."""
    groupes = {}
    for c in sorted(chunks, key=lambda x: x.get("rank", 10 ** 9)):
        doc_id = c.get("doc_id")
        if not doc_id:
            raise ValueError(f"chunk {c.get('chunk_id', '?')} sans doc_id : rattachement à documents.csv impossible")
        if "texte" not in c:
            raise ValueError(f"chunk {c.get('chunk_id', '?')} sans champ « texte »")
        if doc_id not in documents:
            raise ValueError(f"doc_id {doc_id} absent de documents.csv")
        groupes.setdefault(doc_id, []).append(c)

    passages = {}
    for doc_id, cs in groupes.items():
        meta = documents[doc_id]
        passages[doc_id] = Passage(
            doc_id, meta["medicament"], meta["source"], int(meta["autorite"]), meta["date_collecte"],
            meta.get("marque_brute", ""), type_de(meta["source"]),
            "\n".join(c["texte"] for c in cs[:max_chunks_par_doc]))
    return passages


def recuperer_passages(question, *, retriever=None, profil=PROFIL_PAR_DEFAUT, k=K_RECUPERATION, documents):
    retriever = retriever or _retriever_existant()
    chunks = retriever(question, k=k, profil=profil, dedup=True, autorite=True)
    return chunks_vers_passages(chunks, documents)


def repondre_question(question, donnees, *, produit=None, autre_produit=None, nature="posologie",
                      retriever=None, llm=None, constructeur=None, profil=PROFIL_PAR_DEFAUT,
                      k=K_RECUPERATION):
    """Chemin complet : RAG existant -> pre-validation -> LLM (Groq) -> post-validation -> réponse.

    La requête envoyée au RAG combine le nom du produit et la question : c'est le seul
    ajout au texte de recherche, pour mieux cibler la spécialité demandée.
    """
    requete = f"{produit} {question}" if produit else question
    passages = recuperer_passages(requete, retriever=retriever, profil=profil, k=k, documents=donnees.documents)
    return orch.repondre(question, passages, donnees, produit_saisi=produit, autre_produit=autre_produit,
                         nature=nature, llm=llm, constructeur=constructeur)