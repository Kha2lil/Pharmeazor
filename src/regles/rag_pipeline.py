"""Pont entre le RAG existant (src/retrieval) et les règles.

Le RAG n'est pas reconstruit ici : on appelle `hybrid.retrieve` tel qu'il existe.
Ce module ne fait que :
- transformer les chunks renvoyés en Passage rattachés à documents.csv ;
- détecter automatiquement le produit mentionné dans la question ;
- appeler l'orchestrateur, qui applique pre-validation, LLM et post-validation.
"""
import re

from . import messages as m, orchestrateur as orch, portee as portee_mod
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


def _noms_connus_dico(dico: list) -> set[str]:
    noms = set()
    for entree in dico:
        for attr in ("marque", "dci"):
            val = getattr(entree, attr, None) if not isinstance(entree, dict) else entree.get(attr)
            if val and len(str(val).strip()) >= 4:
                noms.add(str(val).strip().upper())
    return noms


def _extraire_produit_question(question: str, noms_connus: set[str]) -> str | None:
    """Détecte automatiquement un nom de médicament (connu ou inconnu) dans la question."""
    q_up = question.upper()
    for nom in sorted(noms_connus, key=len, reverse=True):
        if re.search(rf"\b{re.escape(nom)}\b", q_up):
            return nom

    # Détecter un nom de médicament inconnu mentionné explicitement (ex: "médicament XYZ999")
    m_inconnu = re.search(
        r"\b(?:m[ée]dicament|sp[ée]cialit[ée]|produit|comprim[ée]|g[ée]lule)\s+"
        r"(?:invent[ée]\s+|appel[ée]\s+|nomm[ée]\s+)?([A-Za-z0-9\-]{3,})\b",
        question,
        flags=re.I,
    )
    if m_inconnu:
        mot = m_inconnu.group(1)
        mots_vides = {"est", "qui", "que", "pour", "avec", "sans", "dans", "sur", "par", "chez", "contre"}
        if mot.lower() not in mots_vides:
            return mot
    return None


def repondre_question(question, donnees, *, produit=None, autre_produit=None, nature="posologie",
                      retriever=None, llm=None, constructeur=None, profil=PROFIL_PAR_DEFAUT,
                      k=K_RECUPERATION):
    """Chemin complet : portée -> détection produit -> RAG -> pre-validation -> LLM -> post-validation."""
    noms_connus = _noms_connus_dico(donnees.dico)

    # 1. Vérifier d'abord la portée (hors domaine pharmaceutique ou décision médicale -> arrêt immédiat)
    portee = portee_mod.classer(question, noms_connus=noms_connus if not produit else None)
    if portee.code == "refus" and not produit:
        return orch.Reponse("refus", m.REFUS_DECISION)

    # 2. Identifier le produit saisi ou mentionné dans la question
    produit_effectif = produit or _extraire_produit_question(question, noms_connus)

    # 3. Récupération RAG ciblée et exécution de l'orchestrateur (qui stoppe net si produit inconnu)
    requete = f"{produit_effectif} {question}" if produit_effectif else question
    passages = recuperer_passages(requete, retriever=retriever, profil=profil, k=k, documents=donnees.documents)
    return orch.repondre(question, passages, donnees, produit_saisi=produit_effectif, autre_produit=autre_produit,
                         nature=nature, llm=llm, constructeur=constructeur)