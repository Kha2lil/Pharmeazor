"""R12 — Équivalents enregistrés en Algérie (via graphe ou dictionnaire) et avertissement sources étrangères."""
import csv
from pathlib import Path
import re

from .resultat import AVERTISSEMENT, INFO, Constat
from .texte import cle, dose_normalisee

SOURCES_OFFICIELLES_DZ = {"anpp", "nomenclature"}
SOURCES_ETRANGERES = {"bdpm", "ansm_notice", "thesaurus", "ema", "dailymed", "afmps", "afmps_notice", "afmps_dhpc"}
SOURCES_NON_OFFICIELLES = {"pharmnet", "medalgerie", "dzair_pharma", "sites_pro"}


def _statut_enregistre_dz(statut: str) -> bool:
    s = cle(statut)
    return s in {"active", "algerie:oui"}


def _est_specialite_dz_valide(marque: str, statut: str) -> bool:
    """Filtre les entrées étrangères DailyMed/FDA (ex: 'ACETAMINOPHEN ... [LABORATORY]')
    pour ne garder que les véritables spécialités algériennes."""
    if not marque:
        return False
    # Les entrées issues de DailyMed contiennent souvent '[NOM_LABO]' ou le nom anglais 'ACETAMINOPHEN'
    if "[" in marque or "]" in marque:
        return False
    m_up = marque.upper()
    if m_up.startswith("ACETAMINOPHEN") or " TABLET" in m_up or " CAPSULE" in m_up:
        return False
    return _statut_enregistre_dz(statut)


def _formater_item_equivalent(e: dict) -> str:
    """Formate 'MARQUE (500MG COMPRIME)' sans jamais produire de parenthèses vides '( )'."""
    details = " ".join(part.strip() for part in (e.get("dosage", ""), e.get("forme", "")) if part and part.strip())
    if details:
        return f"{e['marque']} ({details})"
    return e["marque"]


def trouver_equivalents(identite, dico, graphe_dir=None):
    """Renvoie la liste des spécialités équivalentes enregistrées en Algérie.

    Critères stricts (CDC) :
    - même DCI ;
    - même forme et même dosage (si renseignés) ;
    - statut enregistré et actif en Algérie ('active' ou 'algerie:oui') ;
    - marque différente de la marque saisie.
    """
    if not identite or not identite.ok or not identite.dci:
        return []

    dci_cible = cle(identite.dci)
    marque_cible = cle(identite.marque)
    forme_cible = cle(identite.forme).split(" ")[0] if identite.forme else ""
    dose_cible = dose_normalisee(identite.dosage)

    candidats = []
    vus = set()

    # 1. Lecture depuis le graphe si disponible (data/processed/graphe/noeuds.csv)
    noeuds_csv = Path(graphe_dir) / "noeuds.csv" if graphe_dir else None
    if noeuds_csv and noeuds_csv.exists():
        with open(noeuds_csv, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("type") != "Specialite":
                    continue
                if cle(r.get("dci")) != dci_cible:
                    continue
                marque = r.get("nom", "").strip()
                if not marque or cle(marque) == marque_cible:
                    continue
                if not _est_specialite_dz_valide(marque, r.get("statut", "")):
                    continue
                forme_r = cle(r.get("forme", "")).split(" ")[0] if r.get("forme") else ""
                dose_r = dose_normalisee(r.get("dosage", ""))
                if forme_cible and forme_r and forme_r != forme_cible:
                    continue
                if dose_cible and dose_r and dose_r != dose_cible:
                    continue
                key = (cle(marque), dose_r, forme_r)
                if key not in vus:
                    vus.add(key)
                    candidats.append({
                        "marque": marque,
                        "dci": r.get("dci", ""),
                        "forme": r.get("forme", ""),
                        "dosage": r.get("dosage", ""),
                        "statut": r.get("statut", ""),
                        "source": "graphe:noeuds.csv",
                    })
        if candidats:
            return sorted(candidats, key=lambda x: x["marque"])

    # 2. Repli sur le dictionnaire chargé en mémoire
    for r in dico:
        if cle(r.get("dci")) != dci_cible:
            continue
        marque = (r.get("marque") or r.get("alias") or "").strip()
        if not marque or cle(marque) == marque_cible:
            continue
        if not _est_specialite_dz_valide(marque, r.get("statut", "")):
            continue
        forme_r = cle(r.get("forme", "")).split(" ")[0] if r.get("forme") else ""
        dose_r = dose_normalisee(r.get("dosage", ""))
        if forme_cible and forme_r and forme_r != forme_cible:
            continue
        if dose_cible and dose_r and dose_r != dose_cible:
            continue
        key = (cle(marque), dose_r, forme_r)
        if key not in vus:
            vus.add(key)
            candidats.append({
                "marque": marque,
                "dci": r.get("dci", ""),
                "forme": r.get("forme", ""),
                "dosage": r.get("dosage", ""),
                "statut": r.get("statut", ""),
                "source": "dictionnaire_medicaments.csv",
            })

    return sorted(candidats, key=lambda x: x["marque"])


def formater_bloc_equivalents(identite, equivalents):
    """Texte déterministe imposé par le code pour les équivalents en Algérie."""
    if not identite or not identite.ok:
        return ""
    if not equivalents:
        return (
            f"Équivalents enregistrés en Algérie pour {identite.marque} ({identite.dci}) : "
            "aucun équivalent actif de même forme et même dosage n'a été trouvé dans la nomenclature consultée."
        )
    liste = ", ".join(_formater_item_equivalent(e) for e in equivalents[:12])
    return (
        f"Équivalents enregistrés en Algérie (DCI : {identite.dci}, statut actif) : {liste}. "
        f"Source : {equivalents[0]['source']}."
    )


def verifier_provenance_sources(cites, passages):
    """Règle d'or du CDC : signale si seules des sources étrangères ou non officielles appuient la réponse."""
    constats = []
    sources_utilisees = [passages[d].source for d in cites if d in passages]
    if not sources_utilisees:
        return constats

    if any(cle(s) in SOURCES_NON_OFFICIELLES for s in sources_utilisees):
        constats.append(Constat(
            "R13", AVERTISSEMENT,
            "Information issue d'un site professionnel algérien non officiel (à titre informatif uniquement).",
            tuple(sources_utilisees),
        ))

    if not any(cle(s) in SOURCES_OFFICIELLES_DZ for s in sources_utilisees) and any(
        cle(s) in SOURCES_ETRANGERES for s in sources_utilisees
    ):
        constats.append(Constat(
            "R13", INFO,
            "Réponse appuyée sur des sources institutionnelles étrangères (complément aux données ANPP).",
            tuple(sources_utilisees),
        ))
    return constats