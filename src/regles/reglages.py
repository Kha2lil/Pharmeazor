"""Lecture de la configuration des règles : section `regles` et rang du Thésaurus (B1).

Ordre de recherche quand aucun chemin n'est donné : config/config.yaml, puis config_1.yaml.
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CANDIDATS = ("config/config.yaml", "config_1.yaml")
CHEMINS = ("interactions_csv", "dictionnaire_csv", "documents_csv", "nomenclature_xlsx", "rubriques_dir")
DEFAUTS = {
    "interactions_csv": "data/processed/interactions_40.csv",
    "dictionnaire_csv": "data/processed/dictionnaire_medicaments.csv",
    "documents_csv": "data/metadata/documents.csv",
    "nomenclature_xlsx": "data/reference/liste_40_medicaments_verifie.xlsx",
    "rubriques_dir": "data/processed/rubriques",
    "max_regenerations": 1,
}


class ConfigIncomplete(Exception):
    """La configuration ne permet pas d'appliquer les règles."""


def _trouver_config(racine):
    for rel in CANDIDATS:
        if (racine / rel).exists():
            return racine / rel
    raise ConfigIncomplete("aucun fichier de configuration trouvé (config/config.yaml ou config_1.yaml)")


def charger(chemin=None, racine=None):
    racine = Path(racine) if racine else ROOT
    chemin = Path(chemin) if chemin else _trouver_config(racine)
    cfg = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    autorite = cfg.get("autorite") or {}
    if "thesaurus" not in autorite:
        raise ConfigIncomplete("autorite.thesaurus absent de la configuration (rang 3 attendu, décision B1)")
    regles = {**DEFAUTS, **(cfg.get("regles") or {})}
    for cle in CHEMINS:
        regles[cle] = racine / regles[cle]
    return {"autorite": autorite, "regles": regles, "racine": racine, "llm": cfg.get("llm", {}),
            "fichier": chemin}