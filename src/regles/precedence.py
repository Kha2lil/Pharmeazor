"""R1 — Précédence des sources avec signalement des désaccords (absorbe R12).

Ne compare que des valeurs : (a) du même produit confirmé dans le passage (R11),
(b) du même type de document (RCP avec RCP, notice avec notice). Délègue la décision
à src.reconciliation.detect.reconcilier, sauf à égalité d'autorité : aucune source n'est
alors retenue arbitrairement, les deux sont signalées.
"""
import re
from dataclasses import dataclass

from src.reconciliation.detect import reconcilier

from .identite import concorde
from .resultat import AVERTISSEMENT, INFO, Constat
from .texte import dose_normalisee, normaliser_texte


@dataclass(frozen=True)
class Valeur:
    doc_id: str
    source: str
    autorite: int
    type_doc: str
    valeur: str
    identite_ok: bool
    raison: str = ""


def dose_maximale(texte):
    m = re.search(r"posologie maximale[^.]{0,80}?(\d+(?:[.,]\d+)?\s?(?:mg|g|µg|ml))", normaliser_texte(texte))
    return dose_normalisee(m.group(1)) if m else ""


def valeurs_produit(passages, identite, extracteur=dose_maximale):
    out = []
    for p in passages:
        ok, raison = concorde(p.texte, identite)
        out.append(Valeur(p.doc_id, p.source, p.autorite, p.type_doc, extracteur(p.texte), ok, raison))
    return out


def comparer(item, valeurs):
    constats = []
    confirmees = []
    for v in valeurs:
        if not v.identite_ok:
            constats.append(Constat("R1", INFO, f"Passage [{v.doc_id}] non comparé pour « {item} » : {v.raison}.", (v.doc_id,)))
        elif not v.valeur:
            constats.append(Constat("R1", INFO, f"Passage [{v.doc_id}] sans valeur « {item} » repérable.", (v.doc_id,)))
        else:
            confirmees.append(v)
    types = {v.type_doc for v in confirmees}
    if len(types) > 1:
        constats.append(Constat("R1", INFO, f"« {item} » : sources de types différents ({', '.join(sorted(types))}) non comparées entre elles."))
    for t in sorted(types):
        groupe = [v for v in confirmees if v.type_doc == t]
        if len(groupe) < 2:
            continue
        res = reconcilier([{"source": v.source, "autorite": v.autorite, "valeur": v.valeur, "doc_id": v.doc_id}
                           for v in groupe])
        if res["statut"] == "accord":
            constats.append(Constat("R1", INFO, f"« {item} » : accord entre {len(groupe)} sources ({t}) : {groupe[0].valeur}.",
                                    tuple(v.doc_id for v in groupe)))
            continue
        meilleure = min(v.autorite for v in groupe)
        rang_min = [v for v in groupe if v.autorite == meilleure]
        ids = tuple(v.doc_id for v in groupe)
        if len(rang_min) > 1 and len({v.valeur for v in rang_min}) > 1:
            detail = ", ".join(f"[{v.doc_id}] : {v.valeur}" for v in groupe)
            constats.append(Constat("R1", AVERTISSEMENT,
                                    f"Désaccord sur « {item} » entre des sources de même rang (autorité {meilleure}) : "
                                    f"aucune n'est retenue. {detail}.", ids))
        else:
            constats.append(Constat("R1", AVERTISSEMENT,
                                    f"Désaccord sur « {item} » : la source la plus fiable (autorité {meilleure}) "
                                    f"est retenue ; " + res["explication"], ids))
    return constats