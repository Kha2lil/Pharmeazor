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

from .chunks import charger_chunks
from .embeddings import (
    chemin_embeddings,
    chemin_ids,
    chemin_metadata,
    embed_requete,
)


class IndexSemantique:
    """Index cosinus exact sur un profil de chunks."""

    def __init__(self, profil: str = "800"):
        self.profil = profil
        self.vecteurs = np.load(chemin_embeddings(profil))
        self.ids: list[str] = json.loads(chemin_ids(profil).read_text(encoding="utf-8"))
        self.chunks = charger_chunks(profil)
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
        globaux = np.arange(len(self.vecteurs)) if masque is None else np.flatnonzero(masque)
        if len(globaux) == 0:
            return []
        scores = self.vecteurs[globaux] @ requete

        n = min(k, len(globaux))
        meilleurs = np.argpartition(-scores, n - 1)[:n]
        meilleurs = meilleurs[np.argsort(-scores[meilleurs])]

        resultats: list[dict] = []
        for rang, position in enumerate(meilleurs, start=1):
            i = int(globaux[position])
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
