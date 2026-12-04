"""R3 — Ancrage des citations, et R5 — type de source admis pour la nature de l'affirmation."""
import re

from .resultat import BLOQUANT, Constat
from .source_type import admis
from .texte import cle, normaliser_texte

MARQUEUR = re.compile(r"\[([0-9a-f]{12})\]")


def citations(reponse):
    """Identifiants cités, dans l'ordre d'apparition, sans doublon."""
    vus = []
    for d in MARQUEUR.findall(str(reponse or "")):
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