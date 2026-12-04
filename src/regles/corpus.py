"""Chargement des passages réels : métadonnées de documents.csv et rubriques JSON extraites."""
import csv
import json
from dataclasses import dataclass
from pathlib import Path

from .source_type import type_de


@dataclass(frozen=True)
class Passage:
    doc_id: str
    medicament: str
    source: str
    autorite: int
    date_collecte: str
    marque_brute: str
    type_doc: str
    texte: str


def charger_documents(chemin):
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        return {r["doc_id"]: r for r in csv.DictReader(f)}


def charger_passages(doc_ids, documents, rubriques_dir):
    """Renvoie {doc_id: Passage} pour les documents demandés. Le texte est la concaténation
    des rubriques extraites (texte d'origine, non modifié)."""
    rubriques_dir = Path(rubriques_dir)
    passages = {}
    for d in doc_ids:
        meta = documents[d]
        j = json.loads((rubriques_dir / f"{d}.json").read_text(encoding="utf-8"))
        texte = "\n".join(r["passage"] for r in j["rubriques"].values() if r.get("passage"))
        passages[d] = Passage(d, meta["medicament"], meta["source"], int(meta["autorite"]),
                              meta["date_collecte"], meta.get("marque_brute", ""),
                              type_de(meta["source"]), texte)
    return passages