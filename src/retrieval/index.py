"""F4 - Base vectorielle et recherche semantique exacte.

Pour ~300 000 passages au maximum, une recherche exacte avec NumPy suffit :
pas besoin de FAISS ni de Chroma. Les vecteurs et les chunks sont alignes
ligne a ligne, donc le score d'un chunk est toujours celui de son propre
vecteur.
"""
from __future__ import annotations

from functools import lru_cache
import json

import numpy as np

from .chunks import charger_chunks_cached
from .embeddings import (
    chemin_embeddings,
    chemin_ids,
    chemin_metadata,
    embed_requete,
)


def _indice_global(indices: np.ndarray | None, position: int) -> int:
    """Position dans le classement -> ligne reelle (identite sans filtre)."""
    return position if indices is None else int(indices[position])


class IndexSemantique:
    """Index cosinus exact sur un profil de chunks."""

    def __init__(self, profil: str = "800"):
        self.profil = profil
        self.vecteurs = np.load(chemin_embeddings(profil))
        self.ids: list[str] = json.loads(chemin_ids(profil).read_text(encoding="utf-8"))
        self.chunks = charger_chunks_cached(profil)
        self.metadata: dict = json.loads(chemin_metadata(profil).read_text(encoding="utf-8"))
        if not (len(self.vecteurs) == len(self.ids) == len(self.chunks)):
            raise ValueError(
                "Desalignement index/chunks : "
                f"{len(self.vecteurs)} vecteurs, {len(self.ids)} ids, {len(self.chunks)} chunks"
            )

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
        """Renvoie les k passages les plus proches, avec score et rang."""
        if k <= 0:
            return []
        requete = embed_requete(question)
        masque = self._masque(filtre)

        # Sans filtre, on interroge directement la matrice : indexer avec
        # np.arange copiait les 133k x 384 vecteurs (~204 Mo) a chaque requete.
        if masque is None:
            indices: np.ndarray | None = None
            scores = self.vecteurs @ requete
        else:
            indices = np.flatnonzero(masque)
            if len(indices) == 0:
                return []
            scores = self.vecteurs[indices] @ requete

        n = min(k, len(scores))
        candidats = np.argpartition(-scores, n - 1)[:n]
        # Tri deterministe : score decroissant puis chunk_id (les egalites de
        # score ne doivent pas dependre de l'ordre interne de argpartition).
        classement = sorted(
            candidats.tolist(),
            key=lambda position: (
                -float(scores[position]),
                self.chunks[_indice_global(indices, position)]["chunk_id"],
            ),
        )

        resultats: list[dict] = []
        for rang, position in enumerate(classement, start=1):
            i = _indice_global(indices, position)
            objet = dict(self.chunks[i])
            objet["score"] = float(scores[position])
            objet["rank"] = rang
            resultats.append(objet)
        return resultats


@lru_cache(maxsize=3)
def get_index(profil: str = "800") -> IndexSemantique:
    """Un seul index charge par profil et par processus."""
    return IndexSemantique(profil)


def retrieve(question: str, k: int = 3, profil: str = "800", filtre: dict | None = None) -> list[dict]:
    """Interface commune, utilisee ensuite par l'evaluation."""
    return get_index(profil).retrieve(question, k=k, filtre=filtre)
