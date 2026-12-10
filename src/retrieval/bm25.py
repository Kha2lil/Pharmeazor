"""F4 - Recherche par mots-cles BM25 sur l'ensemble unique de chunks.

La tokenisation est deterministe : minuscules, repli des accents, mots et
nombres separes. Les mots de negation (« ne », « pas », « jamais », « sans »)
sont volontairement conserves : le cours insiste sur le fait qu'un vecteur
peut confondre une phrase et son contraire, BM25 doit au moins les distinguer.
Aucun appel API n'est fait ici.
"""
from __future__ import annotations

from functools import lru_cache
import re
import unicodedata

import numpy as np
from rank_bm25 import BM25Okapi

from .chunks import charger_chunks_cached

# Mots vides simples. La negation n'est PAS dans cette liste.
STOPWORDS = frozenset("""
a au aux avec ce cette ces dans de des du elle en et etre ils il je la le
les leur lui ma mais me mon nous ou par pour que qui sa se son sur ta te ton
tu un une vos vous y
an and are as at be by for from has have in is it its of on or that the
their this to was were will with
""".split())

RE_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
RE_TOKEN = re.compile(r"\d+(?:[.,]\d+)?|[^\W\d_]+", re.UNICODE)


def _replier_accents(texte: str) -> str:
    texte = texte.lower().replace("œ", "oe").replace("’", "'").replace("‘", "'")
    decomposer = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decomposer if unicodedata.category(c) != "Mn")


def tokeniser(texte: str) -> list[str]:
    """Tokens pour BM25 : mots et nombres, sans accents, sans mots vides."""
    tokens = RE_TOKEN.findall(_replier_accents(texte))
    return [
        t for t in tokens
        if RE_NOMBRE.fullmatch(t) or (t not in STOPWORDS and len(t) > 1)
    ]


class BM25Index:
    """Index BM25 sur un profil de chunks, aligne avec les metadonnees."""

    def __init__(self, profil: str = "800"):
        self.profil = profil
        # Meme tuple partage que l'index semantique et l'hybride : on evite
        # de relire et de reparser 133k lignes JSON pour chaque index.
        self.chunks = charger_chunks_cached(profil)
        self.corpus = [
            tokeniser(chunk.get("texte_embedding") or chunk["texte"]) or ["_vide_"]
            for chunk in self.chunks
        ]
        self.bm25 = BM25Okapi(self.corpus)

    def _masque(self, filtre: dict | None) -> np.ndarray | None:
        if not filtre:
            return None
        masque = np.ones(len(self.chunks), dtype=bool)
        for cle, valeur in filtre.items():
            if isinstance(valeur, (list, tuple, set)):
                masque &= np.array([chunk.get(cle) in valeur for chunk in self.chunks])
            else:
                masque &= np.array([chunk.get(cle) == valeur for chunk in self.chunks])
        return masque

    def retrieve(self, question: str, k: int = 3, filtre: dict | None = None) -> list[dict]:
        """Renvoie les k chunks les plus pertinents, avec score et rang."""
        if k <= 0:
            return []
        requete = tokeniser(question)
        if not requete:
            return []
        scores = np.asarray(self.bm25.get_scores(requete), dtype=np.float32)

        masque = self._masque(filtre)
        if masque is None:
            indices: np.ndarray | None = None
            locaux = scores
        else:
            indices = np.flatnonzero(masque)
            if len(indices) == 0:
                return []
            locaux = scores[indices]

        n = min(k, len(locaux))
        candidats = np.argpartition(-locaux, n - 1)[:n]
        # Tri deterministe : score decroissant puis chunk_id, pour que deux
        # egalites de score ne dependent pas de argpartition.
        classement = sorted(
            candidats.tolist(),
            key=lambda position: (
                -float(locaux[position]),
                self.chunks[position if indices is None else int(indices[position])]["chunk_id"],
            ),
        )

        resultats: list[dict] = []
        for rang, position in enumerate(classement, start=1):
            i = position if indices is None else int(indices[position])
            objet = dict(self.chunks[i])
            objet["score"] = float(locaux[position])
            objet["rank"] = rang
            resultats.append(objet)
        return resultats


@lru_cache(maxsize=3)
def get_index(profil: str = "800") -> BM25Index:
    """Un seul index BM25 charge par profil et par processus."""
    return BM25Index(profil)


def retrieve(question: str, k: int = 3, profil: str = "800", filtre: dict | None = None) -> list[dict]:
    """Interface commune, identique a celle de l'index semantique."""
    return get_index(profil).retrieve(question, k=k, filtre=filtre)
