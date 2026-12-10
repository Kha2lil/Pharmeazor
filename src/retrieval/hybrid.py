"""F4 - Recherche hybride par fusion RRF de BM25 et du semantique.

RRF (Reciprocal Rank Fusion) combine les rangs, pas les scores bruts :
    score(chunk) = somme 1 / (RRF_K + rang_dans_chaque_retriever)
avec RRF_K = 60. On demande un grand nombre de candidats a chaque retrieveur,
puis on ne garde que les k meilleurs apres fusion.

Les trois retrievers (BM25, semantique, hybride) lisent exactement le meme
fichier de chunks. Aucun appel API n'est fait ici.
"""
from __future__ import annotations

from functools import lru_cache

from src.normalisation.requetes import developper_requete

from . import bm25, index, raffinage
from .chunks import charger_chunks_cached

RRF_K = 60
CANDIDATS = 50


@lru_cache(maxsize=3)
def _chunks_par_id(profil: str) -> dict[str, dict]:
    """Vue chunk_id -> chunk, construite une fois par profil.

    Sans ce cache, chaque requete reconstruisait un dict de 133k entrees,
    ce qui dominait le cout de la fusion RRF.
    """
    return {chunk["chunk_id"]: chunk for chunk in charger_chunks_cached(profil)}


def fusion_rrf(listes: list[list[dict]], k: int = RRF_K) -> dict[str, float]:
    """Fusionne des listes ordonnees de resultats en scores RRF."""
    scores: dict[str, float] = {}
    for liste in listes:
        for resultat in liste:
            identifiant = resultat["chunk_id"]
            rang = resultat["rank"]
            scores[identifiant] = scores.get(identifiant, 0.0) + 1.0 / (k + rang)
    return scores


def retrieve(
    question: str,
    k: int = 3,
    profil: str = "800",
    filtre: dict | None = None,
    candidats: int = CANDIDATS,
    *,
    dedup: bool = False,
    autorite: bool = False,
    rerank: bool = False,
    reranker_strict: bool = False,
) -> list[dict]:
    """Renvoie les k chunks apres fusion RRF, avec les rangs sources.

    Les trois raffinages sont des options : par defaut le comportement reste
    exactement celui de l'etape 6, ce qui permet une comparaison avant/apres
    sur le meme jeu de questions. `dedup` garde le meilleur extrait des
    sources dupliquees, `autorite` booste faiblement la source fiable, et
    `rerank` applique un cross-encoder local aux meilleurs candidats.
    """
    if k <= 0:
        return []
    if candidats < k:
        candidats = k

    # Expansion minimale des rubriques explicites (« contre-indications »,
    # « posologie »...). Les requetes sans rubrique restent inchangees.
    question_retrieval, _ = developper_requete(question)

    resultats_bm25 = bm25.retrieve(question_retrieval, k=candidats, profil=profil, filtre=filtre)
    resultats_sem = index.retrieve(question_retrieval, k=candidats, profil=profil, filtre=filtre)

    scores = fusion_rrf([resultats_bm25, resultats_sem])
    if not scores:
        return []

    rangs_bm25 = {r["chunk_id"]: r["rank"] for r in resultats_bm25}
    rangs_sem = {r["chunk_id"]: r["rank"] for r in resultats_sem}
    scores_bm25 = {r["chunk_id"]: r["score"] for r in resultats_bm25}
    scores_sem = {r["chunk_id"]: r["score"] for r in resultats_sem}

    par_id = _chunks_par_id(profil)
    n = min(len(scores), max(candidats, k))
    # Tri deterministe : score decroissant, puis chunk_id en cas d'egalite.
    meilleurs = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:n]

    sortie: list[dict] = []
    for rang, (identifiant, score_rrf) in enumerate(meilleurs, start=1):
        if identifiant not in par_id:
            continue
        objet = dict(par_id[identifiant])
        objet.update({
            "score": score_rrf,
            "score_rrf": score_rrf,
            "rank": rang,
            "rang_bm25": rangs_bm25.get(identifiant),
            "rang_semantique": rangs_sem.get(identifiant),
            "score_bm25": scores_bm25.get(identifiant),
            "score_semantique": scores_sem.get(identifiant),
        })
        sortie.append(objet)

    # Raffinages optionnels, dans un ordre fixe et reproductible.
    if dedup:
        sortie = raffinage.dedoubler(sortie)
    if autorite:
        sortie = raffinage.booster_autorite(sortie)
    if rerank:
        sortie = raffinage.reranker(sortie, question, strict=reranker_strict)

    sortie = sortie[:k]
    for rang, resultat in enumerate(sortie, start=1):
        resultat["rank"] = rang
    return sortie
