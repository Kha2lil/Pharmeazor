"""Fixtures : données réelles du projet (aucune donnée inventée)."""
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from src.regles import corpus, orchestrateur  # noqa: E402


@pytest.fixture(scope="session")
def donnees():
    return orchestrateur.Donnees.charger(RACINE / "config" / "config.yaml", RACINE)


@pytest.fixture(scope="session")
def documents(donnees):
    return donnees.documents


@pytest.fixture(scope="session")
def passages(donnees):
    """Charge à la demande les passages réels (rubriques extraites) pour les identifiants demandés."""
    cache = {}

    def charger(*doc_ids):
        manquants = [d for d in doc_ids if d not in cache]
        if manquants:
            cache.update(corpus.charger_passages(manquants, donnees.documents, donnees.rubriques_dir))
        return {d: cache[d] for d in doc_ids}
    return charger