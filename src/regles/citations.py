"""R3 — Ancrage des citations, et R5 — type de source admis pour la nature de l'affirmation."""
import re

from .resultat import BLOQUANT, Constat
from .source_type import admis
from .texte import cle, normaliser_texte
from .unites import couples

MARQUEUR = re.compile(r"\[([0-9a-f]{12})\]")


def _normaliser_crochets(texte):
    s = re.sub(r"[【\[]\s*([0-9a-fA-F]{12})\s*[】\]]", r"[\1]", str(texte or ""))
    return s.lower()


def citations(reponse):
    """Identifiants cités, dans l'ordre d'apparition, sans doublon."""
    vus = []
    for d in MARQUEUR.findall(_normaliser_crochets(reponse)):
        if d not in vus:
            vus.append(d)
    return vus


def verifier_citations(reponse, passages, medicament, nature):
    constats = []
    cites = citations(reponse)
    if not cites and len(str(reponse or "").strip()) > 40:
        constats.append(Constat("R3", BLOQUANT, "Aucune affirmation n'est citée avec un identifiant de passage."))
    cle_med = cle(medicament)
    for d in cites:
        p = passages.get(d)
        if p is None:
            constats.append(Constat("R3", BLOQUANT, f"Le document [{d}] cité n'appartient pas aux passages récupérés.", (d,)))
            continue
        concerne = (not cle_med) or cle(p.medicament) == cle_med or cle_med in normaliser_texte(p.texte)
        if not concerne:
            constats.append(Constat("R3", BLOQUANT,
                                    f"Le passage [{d}] ne concerne pas {medicament}.", (d,)))
        if not admis(p.source, nature):
            constats.append(Constat("R5", BLOQUANT,
                                    f"Le passage [{d}] (type {p.type_doc}) ne peut pas appuyer une affirmation de type « {nature} ».",
                                    (d,)))
    return constats


def affirmations_sans_citation(reponse):
    """Phrases de la réponse qui contiennent un nombre avec unité sans identifiant de passage.

    Une affirmation chiffrée non citée est une information non soutenue : elle est bloquée.
    """
    sortie = []
    for phrase in re.split(r"(?<=[.!?])\s+|\n+", str(reponse or "")):
        phrase = phrase.strip()
        if phrase and couples(phrase) and not MARQUEUR.search(_normaliser_crochets(phrase)):
            sortie.append(phrase)
    return sortie