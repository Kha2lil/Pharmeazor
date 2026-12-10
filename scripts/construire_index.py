"""F4 - Calcule les embeddings locaux et ecrit la base vectorielle.

Usage :
    .venv\\Scripts\\python.exe -m scripts.construire_index --profil 800
    .venv\\Scripts\\python.exe -m scripts.construire_index --profil 400 --force

Les vecteurs sont enregistres dans data/index/embeddings_{profil}.npy,
alignes ligne a ligne avec le JSONL de chunks du meme profil. Aucun appel
API n'est fait ici.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")

from src.config import ROOT
from src.retrieval.chunks import charger_chunks, charger_manifeste
from src.retrieval.embeddings import (
    DIMENSION,
    DOSSIER_INDEX,
    MODELE,
    PREFIXE_PASSAGE,
    charger_modele,
    chemin_embeddings,
    chemin_ids,
    chemin_metadata,
)


def encoder_avec_reprise(chunks: list[dict], batch_size: int, profil: str) -> np.ndarray:
    """Encode par lots avec point de reprise, pour survivre a un arret long.

    Les vecteurs sont ecrits dans un memmap `.partial.npy` et un petit JSON
    memorise le nombre de lots deja calcules. Un relancement reprend exactement
    la ou il s'est arrete, sans recoder les passages deja faits.
    """
    total = len(chunks)
    partiel = DOSSIER_INDEX / f"embeddings_{profil}.partial.npy"
    etat = DOSSIER_INDEX / f"embeddings_{profil}.partial.json"
    DOSSIER_INDEX.mkdir(parents=True, exist_ok=True)

    deja = 0
    if etat.is_file() and partiel.is_file():
        infos = json.loads(etat.read_text(encoding="utf-8"))
        if infos.get("modele") == MODELE and infos.get("total") == total:
            deja = int(infos.get("deja", 0))
    if deja > total:
        deja = 0

    if deja == 0:
        vecteurs = np.lib.format.open_memmap(
            partiel, mode="w+", dtype="float32", shape=(total, DIMENSION)
        )
    else:
        vecteurs = np.load(partiel, mmap_mode="r+")

    modele = charger_modele()
    for debut in range(deja, total, batch_size):
        fin = min(debut + batch_size, total)
        textes = [
            PREFIXE_PASSAGE + (chunk.get("texte_embedding") or chunk["texte"])
            for chunk in chunks[debut:fin]
        ]
        lot = modele.encode(
            textes,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        vecteurs[debut:fin] = np.asarray(lot, dtype=np.float32)
        vecteurs.flush()
        etat.write_text(
            json.dumps({"modele": MODELE, "total": total, "deja": fin}),
            encoding="utf-8",
        )
        print(f"[{profil}] {fin}/{total} ({fin / total * 100:.1f} %)", flush=True)

    # Copie en memoire avant de fermer le memmap : sur Windows, supprimer un
    # fichier encore mappe peut lever PermissionError a la toute fin.
    resultat = np.array(vecteurs, dtype=np.float32, copy=True)
    del vecteurs
    partiel.unlink(missing_ok=True)
    etat.unlink(missing_ok=True)
    return resultat


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profil", default="sel", choices=["400", "800", "1200", "sel"])
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--force", action="store_true", help="recalcule meme si l'index existe")
    args = ap.parse_args()

    profil = args.profil
    manifeste = charger_manifeste(profil)
    nb_attendu = manifeste["chunks"]

    deja_la = (
        chemin_embeddings(profil).is_file()
        and chemin_ids(profil).is_file()
        and chemin_metadata(profil).is_file()
    )
    if deja_la and not args.force:
        meta = json.loads(chemin_metadata(profil).read_text(encoding="utf-8"))
        if (
            meta.get("modele") == MODELE
            and meta.get("dimension") == DIMENSION
            and meta.get("prefixe_passage") == PREFIXE_PASSAGE
            and meta.get("chunks") == nb_attendu
        ):
            print(f"[{profil}] Index deja present et conforme ({nb_attendu} vecteurs).")
            print(f"[{profil}] Utiliser --force pour le recalculer.")
            return

    if args.batch_size < 1:
        sys.exit("--batch-size doit etre >= 1")

    print(f"[{profil}] Chargement de {nb_attendu} chunks...")
    chunks = charger_chunks(profil)
    if len(chunks) != nb_attendu:
        raise ValueError(f"Chunks {len(chunks)} != manifeste {nb_attendu}")

    print(f"[{profil}] Encodage local avec {MODELE} (batch={args.batch_size})...")
    vecteurs = encoder_avec_reprise(chunks, batch_size=args.batch_size, profil=profil)

    DOSSIER_INDEX.mkdir(parents=True, exist_ok=True)
    np.save(chemin_embeddings(profil), vecteurs.astype("float32"))
    chemin_ids(profil).write_text(
        json.dumps([chunk["chunk_id"] for chunk in chunks], ensure_ascii=False),
        encoding="utf-8",
    )
    metadata = {
        "date": date.today().isoformat(),
        "profil": profil,
        "modele": MODELE,
        "dimension": DIMENSION,
        "prefixe_passage": PREFIXE_PASSAGE,
        "prefixe_requete": "query: ",
        "vecteurs_normalises": True,
        "recherche": "cosinus exact (numpy)",
        "chunks": len(chunks),
        "fichier_chunks": manifeste["fichier"],
        "taille_cible": manifeste.get("taille_cible", 800),
        "chevauchement": manifeste.get("chevauchement", 100),
        "note": "Aucun appel Groq pour les embeddings ; modele execute en local sur CPU.",
    }
    chemin_metadata(profil).write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[{profil}] Ecrit : {chemin_embeddings(profil).relative_to(ROOT)}")
    print(f"[{profil}] Ecrit : {chemin_ids(profil).relative_to(ROOT)}")
    print(f"[{profil}] Ecrit : {chemin_metadata(profil).relative_to(ROOT)}")
    print(f"[{profil}] Forme : {vecteurs.shape}")


if __name__ == "__main__":
    main()
