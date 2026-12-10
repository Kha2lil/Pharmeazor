"""R11 — Forme et dosage : contrôles de cohérence produit / passages cités."""
import re

from .resultat import AVERTISSEMENT, Constat
from .texte import cle, dose_normalisee, normaliser_texte
from .identite import _mention_titre
from . import messages as m


def verifier_produit(identite, textes_cites):
    constats = []
    if not identite.ok:
        return constats
    if not identite.forme or not identite.dosage:
        constats.append(Constat("R11", AVERTISSEMENT,
                                m.FORME_DOSAGE_INCONNUS.format(marque=identite.marque),
                                (identite.marque,)))
    dose_produit = dose_normalisee(identite.dosage)
    vus = set()
    for texte in textes_cites:
        for dose in sorted({d for d, _ in _mention_titre(normaliser_texte(texte), identite)}):
            if dose_produit and dose != dose_produit and dose not in vus:
                vus.add(dose)
                constats.append(Constat(
                    "R11", AVERTISSEMENT,
                    f"Un passage cité mentionne {identite.marque} {dose}, alors que la base indique "
                    f"{dose_produit} : vérifiez l'identité du produit avant d'appliquer ce passage.",
                    (identite.marque, dose, dose_produit)))
    return constats