"""Normalisation de requete et expansion minimale des rubriques.

Le but est volontairement limite : une question qui parle d'une rubrique
(« contre-indications », « posologie », etc.) est enrichie de deux termes
canoniques au maximum. Aucun synonyme n'est ajoute quand la rubrique n'est
pas identifiee, ce qui evite d'elargir toutes les requetes.

Aucun appel API n'est fait ici.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable

RUBRIQUES_REQUETES = (
    "indications",
    "contre_indications",
    "posologie",
    "interactions",
    "effets_indesirables",
)

# Motifs cherches dans la question normalisee (minuscules, sans accents).
DECLENCHEURS: dict[str, tuple[str, ...]] = {
    "indications": (
        r"\bindications?\b",
        r"\bdans quels cas\b",
        r"\butilis[ée]s? pour\b",
        r"\bused for\b",
        r"\bwhat is\b.*\bused for\b",
    ),
    "contre_indications": (
        r"\bcontre[\s-]*indications?\b",
        r"\bcontraindications?\b",
        r"\bne prenez jamais\b",
        r"\bn['’ ]utilisez jamais\b",
        r"\bne (?:faut|doit)[ -]?il pas\b",
        r"\bne pas (?:prendre|utiliser)\b",
        r"\bdo not (?:use|take)\b",
    ),
    "posologie": (
        r"\bposologie\b",
        r"\bdosage\b",
        r"\bmode d['’ ]?(?:administration|emploi)\b",
        r"\bcomment (?:prendre|utiliser)\b",
        r"\bhow to (?:take|use)\b",
    ),
    "interactions": (
        r"\binteractions?\b",
        r"\bautres m[ée]dicaments\b",
        r"\bdrug interactions?\b",
    ),
    "effets_indesirables": (
        r"\beffets? ind[ée]sirables?\b",
        r"\beffets? secondaires?\b",
        r"\bside effects?\b",
        r"\badverse reactions?\b",
    ),
}

# Termes ajoutes, du plus general au plus specifique. Deux au maximum par
# rubrique pour ne pas noyer la question d'origine.
TERMES: dict[str, tuple[str, ...]] = {
    "indications": (
        "indications thérapeutiques",
        "indications and usage",
    ),
    "contre_indications": (
        "contre-indications",
        "contraindications",
        "ne prenez jamais",
    ),
    "posologie": (
        "posologie",
        "mode d'administration",
        "dosage and administration",
    ),
    "interactions": (
        "interactions médicamenteuses",
        "drug interactions",
    ),
    "effets_indesirables": (
        "effets indésirables",
        "effets secondaires",
        "adverse reactions",
    ),
}
MAX_TERMES_PAR_RUBRIQUE = 2


def normaliser_requete(texte: str | None) -> str:
    """Minuscules, sans accents, ponctuation remplacee par des espaces."""
    decompose = unicodedata.normalize("NFD", str(texte or "").lower())
    sans_accents = "".join(c for c in decompose if unicodedata.category(c) != "Mn")
    sans_accents = sans_accents.replace("’", "'").replace("‘", "'")
    sans_accents = re.sub(r"[^a-z0-9]+", " ", sans_accents)
    return re.sub(r"\s+", " ", sans_accents).strip()


def _contient(texte_normalise: str, terme: str) -> bool:
    if not terme:
        return True
    return bool(re.search(r"(?<!\w)" + re.escape(terme) + r"(?!\w)", texte_normalise))


def _sans_contre_indications(texte_normalise: str) -> str:
    """Evite que « contre-indications » declenche aussi « indications »."""
    return re.sub(r"\bcontre[\s-]*indications?\b", " ", texte_normalise)


def rubriques_detectees(question: str | None) -> list[str]:
    """Renvoie les rubriques explicitement evoquees, dans un ordre stable."""
    texte = normaliser_requete(question)
    if not texte:
        return []
    texte_indications = _sans_contre_indications(texte)

    detectees: list[str] = []
    for rubrique in RUBRIQUES_REQUETES:
        cible = texte_indications if rubrique == "indications" else texte
        if any(re.search(motif, cible) for motif in DECLENCHEURS[rubrique]):
            detectees.append(rubrique)
    return detectees


def developper_requete(
    question: str | None,
    rubriques: Iterable[str] | None = None,
) -> tuple[str, list[dict]]:
    """Ajoute quelques termes de rubrique sans modifier la question d'origine.

    Renvoie ``(question_developpee, traces)``. Les traces indiquent la
    rubrique detectee et les termes reellement ajoutes.
    """
    original = str(question or "")
    if not original.strip():
        return original, []

    if rubriques is None:
        cibles = rubriques_detectees(original)
    else:
        cibles = [r for r in rubriques if r in RUBRIQUES_REQUETES]

    texte_normalise = normaliser_requete(original)
    ajouts: list[str] = []
    traces: list[dict] = []

    for rubrique in cibles:
        termes_ajoutes: list[str] = []
        deja_presents = sum(
            1
            for terme in TERMES[rubrique]
            if _contient(texte_normalise, normaliser_requete(terme))
        )
        budget = max(0, MAX_TERMES_PAR_RUBRIQUE - deja_presents)
        for terme in TERMES[rubrique]:
            if budget <= 0:
                break
            terme_normalise = normaliser_requete(terme)
            if _contient(texte_normalise, terme_normalise):
                continue
            termes_ajoutes.append(terme)
            texte_normalise = f"{texte_normalise} {terme_normalise}".strip()
            budget -= 1
        if termes_ajoutes:
            ajouts.extend(termes_ajoutes)
            traces.append({"rubrique": rubrique, "termes": termes_ajoutes})

    if not ajouts:
        return original, traces
    return f"{original.rstrip()} {' '.join(ajouts)}", traces
