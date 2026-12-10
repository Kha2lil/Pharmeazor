"""F4 - Raffinage deterministe des resultats de recherche.

Trois etapes, toutes locales :
1. dedoubler les memes extraits presents dans plusieurs sources ;
2. favoriser legerement la source la plus autorisee (config autorite) ;
3. reranker les meilleurs candidats avec un cross-encoder local.

Le reranker est discret : s'il est indisponible et que strict=False, on garde
le classement precedent au lieu de faire echouer toute la recherche.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from functools import lru_cache

import numpy as np
from sentence_transformers import CrossEncoder

MODELE_RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
ALPHA_AUTORITE = 0.1
TOP_RERANK = 20


def _texte(resultat: dict) -> str:
    return resultat.get("texte_embedding") or resultat.get("texte", "")


def _normaliser_texte(texte: str) -> str:
    """Replie accents, casse et ponctuation avant comparaison."""
    decompose = unicodedata.normalize("NFKD", texte)
    sans_accents = "".join(c for c in decompose if not unicodedata.combining(c))
    sans_ponctuation = re.sub(r"[^\w\s]+", " ", sans_accents.casefold())
    return re.sub(r"\s+", " ", sans_ponctuation).strip()


def _cle_texte(texte: str) -> str:
    normalise = _normaliser_texte(texte)
    if not normalise:
        return ""
    return hashlib.sha256(normalise.encode("utf-8")).hexdigest()


def _cle_resultat(resultat: dict) -> str:
    """Cle de dedoublage ; un texte vide ne fusionne pas des chunks distincts."""
    cle = _cle_texte(_texte(resultat))
    return cle or f"vide:{resultat['chunk_id']}"


def _vers_float(valeur) -> float:
    """Scalaire float robuste (numpy scalar, array shape (1,) / (1,1), liste...)."""
    tableau = np.asarray(valeur, dtype=np.float32)
    if tableau.size == 0:
        raise ValueError("Score reranker vide.")
    return float(tableau.reshape(-1)[0])


def _autorite(resultat: dict) -> int:
    try:
        return int(resultat.get("autorite", 9))
    except (TypeError, ValueError):
        return 9


def compter_doublons(chunks: list[dict]) -> dict:
    """Mesure la redondance textuelle du corpus avant dedoublage."""
    comptes = Counter(_cle_resultat(chunk) for chunk in chunks)
    return {
        "chunks": len(chunks),
        "textes_uniques": len(comptes),
        "textes_redondants": sum(n - 1 for n in comptes.values() if n > 1),
        "groupes_redondants": sum(1 for n in comptes.values() if n > 1),
    }


def dedoubler(resultats: list[dict]) -> list[dict]:
    """Garde un seul extrait par texte identique : autorite, date, puis score."""
    meilleurs: dict[str, dict] = {}
    for resultat in resultats:
        cle = _cle_resultat(resultat)
        courant = meilleurs.get(cle)
        critere = (
            -_autorite(resultat),
            str(resultat.get("date_collecte", "")),
            float(resultat.get("score", 0.0)),
            resultat["chunk_id"],
        )
        if courant is None or critere > (
            -_autorite(courant),
            str(courant.get("date_collecte", "")),
            float(courant.get("score", 0.0)),
            courant["chunk_id"],
        ):
            meilleurs[cle] = resultat
    return sorted(meilleurs.values(), key=lambda r: (-float(r.get("score", 0.0)), r["chunk_id"]))


def booster_autorite(resultats: list[dict], alpha: float = ALPHA_AUTORITE) -> list[dict]:
    """Boost borne : score_final = score * (1 + alpha / autorite)."""
    sortie: list[dict] = []
    for resultat in resultats:
        objet = dict(resultat)
        base = float(objet.get("score_base", objet.get("score", 0.0)))
        objet["score_base"] = base
        objet["score_avant_autorite"] = base
        objet["score"] = base * (1.0 + alpha / _autorite(objet))
        objet["score_autorite"] = objet["score"]
        sortie.append(objet)
    sortie.sort(key=lambda r: (-r["score"], r["chunk_id"]))
    for rang, resultat in enumerate(sortie, start=1):
        resultat["rank"] = rang
    return sortie


@lru_cache(maxsize=2)
def _modele(nom: str) -> CrossEncoder:
    return CrossEncoder(nom)


def reranker(
    resultats: list[dict],
    question: str,
    top_n: int = TOP_RERANK,
    nom_modele: str = MODELE_RERANKER,
    strict: bool = True,
) -> list[dict]:
    """Rerank les top_n candidats avec un cross-encoder, puis renumérote."""
    if not resultats:
        return []
    candidats = [dict(r) for r in resultats[:top_n]]
    reste = [dict(r) for r in resultats[top_n:]]

    try:
        modele = _modele(nom_modele)
        paires = [(question, _texte(r)[:1000]) for r in candidats]
        notes = modele.predict(paires)
    except Exception:
        if strict:
            raise
        for resultat in candidats + reste:
            resultat["score_reranker"] = None
        return candidats + reste

    for resultat, note in zip(candidats, notes):
        resultat["score_reranker"] = _vers_float(note)
    for resultat in reste:
        resultat["score_reranker"] = None

    tous = candidats + reste
    tous.sort(key=lambda r: (
        r.get("score_reranker") is None,
        -(r.get("score_reranker") if r.get("score_reranker") is not None else r["score"]),
        r["chunk_id"],
    ))
    for rang, resultat in enumerate(tous, start=1):
        resultat["rank"] = rang
    return tous
