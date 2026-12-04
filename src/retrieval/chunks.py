"""Acces commun a l'ensemble unique de passages (chunks).

Les trois profils de taille pointent vers les fichiers construits par
`scripts/construire_chunks.py --variantes`. Le profil 800 est le fichier
canonique `chunks.jsonl`.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from src.config import ROOT

DOSSIER_CHUNKS = ROOT / "data" / "processed"

CHUNKS_PAR_PROFIL: dict[str, Path] = {
    "400": DOSSIER_CHUNKS / "chunks_400.jsonl",
    "800": DOSSIER_CHUNKS / "chunks.jsonl",
    "1200": DOSSIER_CHUNKS / "chunks_1200.jsonl",
    "sel": DOSSIER_CHUNKS / "chunks_selection.jsonl",
}

MANIFESTES_PAR_PROFIL: dict[str, Path] = {
    "400": DOSSIER_CHUNKS / "chunks_400_manifest.json",
    "800": DOSSIER_CHUNKS / "chunks_manifest.json",
    "1200": DOSSIER_CHUNKS / "chunks_1200_manifest.json",
    "sel": DOSSIER_CHUNKS / "chunks_selection_manifest.json",
}


def verifier_profil(profil: str) -> None:
    if profil not in CHUNKS_PAR_PROFIL:
        raise ValueError(f"Profil inconnu : {profil!r} (attendu : {sorted(CHUNKS_PAR_PROFIL)})")


def charger_chunks(profil: str = "800") -> list[dict]:
    """Charge tous les passages d'un profil, dans l'ordre du fichier JSONL."""
    verifier_profil(profil)
    chemin = CHUNKS_PAR_PROFIL[profil]
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f]


def charger_manifeste(profil: str = "800") -> dict:
    verifier_profil(profil)
    return json.loads(MANIFESTES_PAR_PROFIL[profil].read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def charger_chunks_cached(profil: str = "800") -> tuple[dict, ...]:
    """Charge un profil une seule fois par processus (utile pour le profil 800)."""
    return tuple(charger_chunks(profil))
