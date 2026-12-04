"""R2 — Porte d'identité, et vérification qu'un passage concerne bien le produit (R1, R11).

Réutilise matcher.resoudre : aucune logique de correspondance n'est dupliquée.
"""
import re
from dataclasses import dataclass

from src.normalisation.matcher import charger, resoudre

from .texte import cle, dose_normalisee, normaliser_texte

FORMES_TEXTE = {"comprime": "comprime", "gelule": "gelule", "ovule": "ovule", "suppositoire": "suppositoire",
                "collyre": "collyre", "solution": "solution", "suspension": "suspension", "sirop": "sirop",
                "poudre": "poudre", "gel": "gel", "pommade": "pommade", "injectable": "injectable"}


@dataclass(frozen=True)
class Identite:
    statut: str                 # ok | ambigu | inconnu
    saisie: str
    marque: str = ""
    dci: str = ""
    forme: str = ""
    dosage: str = ""
    statut_dico: str = ""
    candidats: tuple = ()

    @property
    def ok(self):
        return self.statut == "ok"


def charger_dictionnaire(chemin):
    return charger(chemin)


def identifier(saisie, dico):
    res = resoudre(saisie, dico)
    cands = res.get("candidats", [])
    noms = tuple(c.get("alias", "") for c in cands)
    if res["statut"] == "ok" and cands:
        c = cands[0]
        return Identite("ok", saisie, c.get("alias", ""), c.get("dci", ""), c.get("forme", ""),
                        c.get("dosage", ""), c.get("statut", ""), noms)
    return Identite(res["statut"], saisie, candidats=noms)


def _mention_titre(texte_norm, identite):
    """Mentions du type « AMLOR 10 mg, gélule » : (dosage, forme) pour la marque."""
    marque = re.escape(cle(identite.marque))
    motif = (rf"\b{marque}\s*®?\s*(\d+(?:[.,]\d+)?\s?(?:mg|g|µg|ml|%))\s*,?\s*"
             r"(gelule|comprime|ovule|suppositoire|collyre|solution|suspension|sirop|poudre|gel|pommade)?")
    return [(dose_normalisee(m.group(1)), (m.group(2) or "")) for m in re.finditer(motif, texte_norm)]


def concorde(texte, identite):
    """Le passage concerne-t-il le produit (marque + dosage + forme) ?

    1. Si le passage porte une mention de type titre (« MARQUE 10 mg, gélule ») avec un
       dosage, seul ce dosage compte : sinon un passage AMLOR 10 mg serait pris pour AMLOR 5 mg.
    2. Sinon, la marque doit être à proximité du dosage du produit.
    3. La forme du dictionnaire doit apparaître dans le texte. Une forme inconnue ne permet pas de conclure.
    Renvoie (bool, raison).
    """
    if not identite.ok:
        return False, "identité non résolue"
    t = normaliser_texte(texte)
    marque = re.escape(cle(identite.marque))
    dose = dose_normalisee(identite.dosage)
    if not dose:
        return False, "dosage du produit inconnu"
    titres = _mention_titre(t, identite)
    if titres:
        if not any(d == dose for d, _ in titres):
            return False, f"le passage nomme {identite.marque} avec un autre dosage ({titres[0][0]})"
    else:
        num, unite = dose.split(" ", 1)
        proche = (rf"\b{marque}\b.{{0,20}}?{re.escape(num)}\s?{re.escape(unite)}"
                  rf"|{re.escape(num)}\s?{re.escape(unite)}.{{0,20}}?\b{marque}\b")
        if not re.search(proche, t):
            return False, f"{identite.marque} et {dose} ne sont pas mentionnés ensemble"
    if not identite.forme:
        return False, "forme du produit inconnue"
    forme_mot = FORMES_TEXTE.get(cle(identite.forme).split(" ")[0], "")
    if forme_mot and forme_mot not in t:
        return False, f"la forme {identite.forme.lower()} n'apparaît pas dans le passage"
    return True, "identité confirmée"