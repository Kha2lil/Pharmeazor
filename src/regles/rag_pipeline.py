"""Pont entre le RAG existant (src/retrieval) et les règles.

Le RAG n'est pas reconstruit ici : on appelle `hybrid.retrieve` tel qu'il existe.
Ce module ne fait que :
- transformer les chunks renvoyés en Passage rattachés à documents.csv ;
- détecter automatiquement le(s) produit(s) mentionné(s) dans la question ;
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


def _extraire_paire_produits(question: str, noms_connus: set[str]) -> tuple[str | None, str | None]:
    """Détecte automatiquement deux médicaments connus dans une question d'interaction/association."""
    q_up = question.upper()
    trouves = []
    for nom in sorted(noms_connus, key=len, reverse=True):
        if re.search(rf"\b{re.escape(nom)}\b", q_up):
            if not any(nom in deja for deja in trouves):
                trouves.append(nom)
        if len(trouves) == 2:
            break
    if len(trouves) == 2:
        return trouves[0], trouves[1]
    return None, None


def _extraire_produit_question(question: str, noms_connus: set[str]) -> str | None:
    """Détecte automatiquement un nom de médicament (inconnu ciblé en priorité, sinon connu)."""
    mots_vides = {
        "est", "qui", "que", "pour", "avec", "sans", "dans", "sur", "par", "chez", "contre",
        "medicament", "médicament", "specialite", "spécialité", "produit", "comprime", "comprimé",
        "gelule", "gélule", "sirop", "injection", "traitement", "adulte", "enfant", "nourrisson",
        "femme", "enceinte", "patient", "patiente", "algerie", "algérie", "france", "base",
        "douleur", "fievre", "fièvre", "infection", "tension", "maladie", "grossesse", "allaitement",
    }

    # 1. Motif explicite : "médicament XYZ999"
    m_inconnu = re.search(
        r"\b(?:m[ée]dicament|sp[ée]cialit[ée]|produit|comprim[ée]|g[ée]lule)\s+"
        r"(?:invent[ée]\s+|appel[ée]\s+|nomm[ée]\s+)?([A-Za-zÀ-ÿ0-9\-]{3,})\b",
        question,
        flags=re.I,
    )
    if m_inconnu:
        mot = m_inconnu.group(1).strip()
        if mot.lower() not in mots_vides:
            return mot

    # 2. Motif clinique ciblé : "posologie maximale du ZYLOXARINE", "équivalents de XYZ999", etc.
    m_cible = re.search(
        r"\b(?:posologie(?:\s+(?:maximale|habituelle|journali[èe]re|quotidienne|usuelle))*|"
        r"[ée]quivalents?|g[ée]n[ée]riques?|contre[- ]indications?|effets\s+ind[ée]sirables|"
        r"indications?|notice|rcp|surdosage|pr[ée]cautions(?:\s+d['’]emploi)?)\s+"
        r"(?:en\s+alg[ée]rie\s+)?(?:pour\s+|de\s+la\s+|de\s+l['’]|du\s+|des\s+|de\s+|d['’])"
        r"([A-Za-zÀ-ÿ0-9\-]{3,})\b",
        question,
        flags=re.I,
    )
    if m_cible:
        mot = m_cible.group(1).strip()
        if mot.lower() not in mots_vides:
            return mot

    # 3. Sinon, rechercher tout médicament connu dans la question
    q_up = question.upper()
    for nom in sorted(noms_connus, key=len, reverse=True):
        if re.search(rf"\b{re.escape(nom)}\b", q_up):
            return nom

    return None


def repondre_question(question, donnees, *, produit=None, autre_produit=None, nature="posologie",
                      retriever=None, llm=None, constructeur=None, profil=PROFIL_PAR_DEFAUT,
                      k=K_RECUPERATION):
    """Chemin complet : portée -> détection produit -> RAG -> pre-validation -> LLM -> post-validation."""
    noms_connus = _noms_connus_dico(donnees.dico)

    # 1. Vérifier d'abord la portée (hors domaine pharmaceutique ou décision médicale -> refus contextuel)
    portee = portee_mod.classer(question, noms_connus=noms_connus if not produit else None)
    if portee.code == "refus" and not produit:
        llm_fn = llm
        if llm_fn is None:
            from src.llm.client import chat
            llm_fn = lambda msgs: chat(msgs, objet="pharmeazor-regles")  # noqa: E731
        msg_refus = orch._generer_refus_contextuel(question, portee, llm_fn)
        return orch.Reponse("refus", msg_refus, appels_llm=1)

    # 2. Identifier le(s) produit(s) saisi(s) ou mentionné(s) dans la question
    p1_auto, p2_auto = (
        _extraire_paire_produits(question, noms_connus)
        if (not produit and not autre_produit)
        else (None, None)
    )
    produit_effectif = produit or p1_auto or _extraire_produit_question(question, noms_connus)
    autre_effectif = autre_produit or p2_auto

    # 3. Récupération RAG ciblée et exécution de l'orchestrateur (qui stoppe net si produit inconnu)
    if produit_effectif and autre_effectif:
        requete = f"{produit_effectif} {autre_effectif} {question}"
    elif produit_effectif:
        requete = f"{produit_effectif} {question}"
    else:
        requete = question

    passages = recuperer_passages(requete, retriever=retriever, profil=profil, k=k, documents=donnees.documents)
    return orch.repondre(
        question,
        passages,
        donnees,
        produit_saisi=produit_effectif,
        autre_produit=autre_effectif,
        nature=nature,
        llm=llm,
        constructeur=constructeur,
    )