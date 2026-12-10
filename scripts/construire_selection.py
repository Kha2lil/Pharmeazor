"""F4 - Cree le sous-ensemble deterministe partage par les 3 retrievers.

Regle : le premier chunk de chaque couple (doc_id, rubrique) du profil 800.
Cela donne ~14,6k passages au lieu de 133k, ce qui rend l'encodage E5 local
faisable en quelques minutes. Les passages restent des extraits exacts et
le meme fichier servira a BM25, au semantique et au hybride.

Usage :
    .venv\\Scripts\\python.exe -m scripts.construire_selection
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date

sys.stdout.reconfigure(encoding="utf-8")

from src.config import ROOT

SOURCE = ROOT / "data" / "processed" / "chunks.jsonl"
SORTIE = ROOT / "data" / "processed" / "chunks_selection.jsonl"
MANIFESTE = ROOT / "data" / "processed" / "chunks_selection_manifest.json"


def main() -> None:
    vus: set[tuple[str, str]] = set()
    par_source: Counter[str] = Counter()
    par_rubrique: Counter[str] = Counter()
    nb = 0

    with open(SOURCE, encoding="utf-8") as entree, open(SORTIE, "w", encoding="utf-8", newline="\n") as sortie:
        for ligne in entree:
            chunk = json.loads(ligne)
            cle = (chunk["doc_id"], chunk["rubrique"])
            if cle in vus:
                continue
            vus.add(cle)
            chunk["profil"] = "sel"
            sortie.write(json.dumps(chunk, ensure_ascii=False) + "\n")
            nb += 1
            par_source[chunk["source"]] += 1
            par_rubrique[chunk["rubrique"]] += 1

    manifeste = {
        "date": date.today().isoformat(),
        "profil": "sel",
        "regle": "premier chunk de chaque couple (doc_id, rubrique) du profil 800",
        "source": "data/processed/chunks.jsonl",
        "documents": len({d for d, _ in vus}),
        "chunks": nb,
        "par_source": dict(sorted(par_source.items())),
        "par_rubrique": dict(sorted(par_rubrique.items())),
        "fichier": "data/processed/chunks_selection.jsonl",
        "note": "Ensemble unique utilise par BM25, semantique et hybride pendant l'evaluation F4.",
    }
    MANIFESTE.write_text(json.dumps(manifeste, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Ecrit : data/processed/chunks_selection.jsonl ({nb} chunks)")
    print(f"Ecrit : data/processed/chunks_selection_manifest.json")
    print(f"Documents representes : {manifeste['documents']}")


if __name__ == "__main__":
    main()
