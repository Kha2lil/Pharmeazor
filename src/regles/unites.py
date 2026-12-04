"""R4 — Nombre et unité : chaque couple (nombre, unité) de la réponse doit figurer dans un passage cité.

Complète numbers.verifier (qui ignore les unités, donc ne distingue pas « 5 mg » de « 5 ans »).
"""
import re

from .resultat import BLOQUANT, Constat
from .texte import sans_accents

UNITES = r"mg/kg|mg/ml|mg|µg|ug|g|ml|%|ans|mois|jours?|heures?|comprimés?|gélules?|ovules?|kg"
COUPLE = re.compile(rf"(?<![\w.,])(\d+(?:[.,]\d+)?)\s?({UNITES})(?!\w)", re.IGNORECASE)
CANON = {"comprimes": "comprime", "comprime": "comprime", "gelules": "gelule", "gelule": "gelule",
         "ovules": "ovule", "ovule": "ovule", "jours": "jour", "jour": "jour",
         "heures": "heure", "heure": "heure", "ans": "an", "an": "an", "ug": "µg"}


def couples(texte):
    out = set()
    for num, unite in COUPLE.findall(sans_accents(str(texte or ""))):
        u = sans_accents(unite).lower()
        u = CANON.get(u, u)
        out.add((float(num.replace(",", ".")), u))
    return out


def verifier_unites(reponse, textes_cites):
    presents = set()
    for t in textes_cites:
        presents |= couples(t)
    constats = []
    for num, unite in sorted(couples(reponse)):
        if (num, unite) not in presents:
            constats.append(Constat("R4", BLOQUANT,
                                    f"« {num:g} {unite} » ne figure pas, avec cette unité, dans les passages cités.",
                                    (f"{num:g} {unite}",)))
    return constats