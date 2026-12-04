"""Embeddings locaux avec intfloat/multilingual-e5-small.

Le modele est execute en local (CPU), jamais via l'API Groq. Les passages
sont prefixes par ``passage: `` et les questions par ``query: ``, comme
l'exige la famille E5. Les vecteurs sont normalises : le produit scalaire
donne directement la similarite cosinus.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from src.config import ROOT

MODELE = "intfloat/multilingual-e5-small"
DIMENSION = 384
PREFIXE_PASSAGE = "passage: "
PREFIXE_REQUETE = "query: "
DOSSIER_INDEX = ROOT / "data" / "index"


def chemin_embeddings(profil: str) -> Path:
    return DOSSIER_INDEX / f"embeddings_{profil}.npy"


def chemin_ids(profil: str) -> Path:
    return DOSSIER_INDEX / f"ids_{profil}.json"


def chemin_metadata(profil: str) -> Path:
    return DOSSIER_INDEX / f"metadata_{profil}.json"


@lru_cache(maxsize=1)
def charger_modele() -> SentenceTransformer:
    """Charge le modele une seule fois par processus."""
    modele = SentenceTransformer(MODELE, device="cpu")
    modele.eval()
    return modele


def embed_passages(chunks: list[dict], batch_size: int = 64, progress: bool = True) -> np.ndarray:
    """Encode les passages ; renvoie une matrice (nb_chunks, DIMENSION)."""
    if not chunks:
        return np.empty((0, DIMENSION), dtype=np.float32)
    textes = [
        PREFIXE_PASSAGE + (chunk.get("texte_embedding") or chunk["texte"])
        for chunk in chunks
    ]
    vecteurs = charger_modele().encode(
        textes,
        batch_size=batch_size,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=progress,
    )
    vecteurs = np.asarray(vecteurs, dtype=np.float32)
    if vecteurs.shape != (len(chunks), DIMENSION):
        raise ValueError(f"Forme inattendue : {vecteurs.shape}")
    return vecteurs


def embed_requete(question: str) -> np.ndarray:
    """Encode une question ; renvoie un vecteur normalise de dimension DIMENSION."""
    vecteur = charger_modele().encode(
        [PREFIXE_REQUETE + question],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0]
    return np.asarray(vecteur, dtype=np.float32)
