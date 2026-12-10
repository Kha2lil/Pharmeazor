"""R10 — Statut de la marque, à partir de la nomenclature officielle.

Trois sources distinctes, sans fusion :
- la feuille de la nomenclature où apparaît la marque (Active, Retraits, Non renouvelés) ;
- le champ `statut` du dictionnaire (active, retire, non_renouvele, ou algerie:oui/non) ;
- le champ `algerie` n'est PAS utilisé pour détecter le « hors nomenclature » : seule
  l'absence de ligne officielle compte.
La nomenclature est au niveau de la présentation ; le dictionnaire garde une valeur par
marque. Une marque présente à la fois en « Active » et en « Retraits » ou « Non renouvelés »
est donc signalée comme mixte, sans statut global « actif ».
"""
import re
from dataclasses import dataclass

from .texte import cle
from . import messages as m


@dataclass(frozen=True)
class EtatMarque:
    code: str       # actif | mixte | retire | non_renouvele | hors_nomenclature | incoherent
    message: str = ""
    feuilles: tuple = ()


def _feuille(nom):
    f = cle(nom)
    if f.startswith("active"):
        return "active"
    if f.startswith("retraits"):
        return "retire"
    if f.startswith("non renouvel"):
        return "non_renouvele"
    return None


def lire_nomenclature(chemin):
    """Renvoie ({marque_cle: {états}}, date de la nomenclature)."""
    import pandas as pd

    feuilles = pd.ExcelFile(chemin).sheet_names
    feuille_detail = next(f for f in feuilles if cle(f).startswith("detail nomenclature"))
    df = pd.read_excel(chemin, sheet_name=feuille_detail)
    df.columns = [str(c).strip() for c in df.columns]
    index, dates = {}, set()
    for _, r in df.iterrows():
        etat = _feuille(r["Feuille source"])
        if etat is None:
            continue
        index.setdefault(cle(r["Nom de marque"]), set()).add(etat)
        d = re.search(r"(\d{2}/\d{2}/\d{4})", str(r["Feuille source"]))
        if d:
            dates.add(d.group(1))
    return index, (sorted(dates)[-1] if dates else "date inconnue")


def etat_marque(marque, statut_dico, index, date):
    etats = index.get(cle(marque), set())
    if not etats:
        if str(statut_dico).startswith("algerie:"):
            return EtatMarque("hors_nomenclature", m.STATUT_HORS_NOMENCLATURE.format(marque=marque))
        return EtatMarque("incoherent", m.STATUT_INCOHERENT.format(marque=marque))
    if "active" in etats and etats & {"retire", "non_renouvele"}:
        return EtatMarque("mixte", m.STATUT_MIXTE.format(marque=marque, date=date), tuple(sorted(etats)))
    if etats == {"active"}:
        if statut_dico == "active":
            return EtatMarque("actif", "", ("active",))
        return EtatMarque("incoherent", m.STATUT_INCOHERENT.format(marque=marque), ("active",))
    if etats == {"retire"}:
        if statut_dico == "retire":
            return EtatMarque("retire", m.STATUT_RETIRE.format(marque=marque, date=date), ("retire",))
        return EtatMarque("incoherent", m.STATUT_INCOHERENT.format(marque=marque), ("retire",))
    if etats == {"non_renouvele"}:
        if statut_dico == "non_renouvele":
            return EtatMarque("non_renouvele", m.STATUT_NON_RENOUVELE.format(marque=marque, date=date),
                              ("non_renouvele",))
        return EtatMarque("incoherent", m.STATUT_INCOHERENT.format(marque=marque), tuple(sorted(etats)))
    return EtatMarque("incoherent", m.STATUT_INCOHERENT.format(marque=marque), tuple(sorted(etats)))