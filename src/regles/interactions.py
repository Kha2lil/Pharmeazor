"""R6 — Niveau d'interaction copié tel quel ; R7 — l'absence de ligne n'est pas une garantie.

Source : interactions_40.csv (produit par scripts/extraire_interactions.py depuis le Thésaurus).
Le fichier ne couvre que certaines DCI. Trois situations sont distinguées :
- paire listée : le niveau est donné tel quel ;
- DCI couvertes mais paire absente : « non listée dans le tableau consulté » ;
- DCI non couvertes : aucune conclusion possible.
"""
import csv
from dataclasses import dataclass

from .resultat import BLOQUANT, Constat
from .texte import cle, sans_accents

NIVEAUX = ("Contre-indication", "Association déconseillée", "Précaution d'emploi", "À prendre en compte")
_NIVEAUX_CLE = {cle(n): n for n in NIVEAUX}
REASSURANCE = ("sans risque", "aucun risque", "sans danger", "pas de risque", "ne présente pas de risque")


@dataclass(frozen=True)
class LigneInteraction:
    dci_a: str
    dci_b: str
    niveau: str
    entete_a: str
    entete_b: str


@dataclass(frozen=True)
class EtatInteraction:
    code: str                 # trouve | non_listee | non_couvert
    niveau: str = ""
    lignes: tuple = ()
    non_couvertes: tuple = ()


def charger(chemin):
    lignes = []
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            niveau = _NIVEAUX_CLE.get(cle(r["niveau"]))
            if niveau is None:
                raise ValueError(f"niveau d'interaction hors des quatre niveaux ANSM : {r['niveau']!r}")
            lignes.append(LigneInteraction(r["dci_a"], r["dci_b"], niveau, r["entete_a"], r["entete_b"]))
    return lignes


def dci_couvertes(lignes):
    return {cle(x) for l in lignes for x in (l.dci_a, l.dci_b)}


def etat(dci_1, dci_2, lignes):
    a, b = cle(dci_1), cle(dci_2)
    couvertes = dci_couvertes(lignes)
    trouvees = tuple(l for l in lignes if {cle(l.dci_a), cle(l.dci_b)} == {a, b})
    if trouvees:
        return EtatInteraction("trouve", trouvees[0].niveau, trouvees)
    manquantes = tuple(x for x in (dci_1, dci_2) if cle(x) not in couvertes)
    if manquantes:
        return EtatInteraction("non_couvert", non_couvertes=manquantes)
    return EtatInteraction("non_listee")


def niveaux_cites(texte):
    t = sans_accents(str(texte or "")).lower().replace("\u2019", "'")
    return {n for k, n in _NIVEAUX_CLE.items() if k in t}


def verifier_niveau(reponse, etat_inter):
    constats = []
    cites = niveaux_cites(reponse)
    if etat_inter is None:
        return constats
    if etat_inter.code == "trouve":
        for n in cites - {etat_inter.niveau}:
            constats.append(Constat("R6", BLOQUANT,
                                    f"La réponse indique le niveau « {n} » ; le tableau indique « {etat_inter.niveau} ».",
                                    (etat_inter.niveau,)))
    elif cites:
        constats.append(Constat("R6", BLOQUANT,
                                f"Un niveau d'interaction ({', '.join(sorted(cites))}) est cité alors que le tableau n'en fournit pas pour cette paire."))
    return constats


def verifier_reassurance(reponse):
    t = sans_accents(str(reponse or "")).lower()
    constats = []
    for expr in REASSURANCE:
        if expr in t:
            constats.append(Constat("R7", BLOQUANT, f"La formule « {expr} » est interdite : l'absence d'information ne garantit pas l'absence de risque."))
            break
    if "aucune interaction" in t and "tableau" not in t:
        constats.append(Constat("R7", BLOQUANT, "« Aucune interaction » doit préciser qu'il s'agit du tableau consulté."))
    return constats