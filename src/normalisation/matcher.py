"""F3 - Normalisation des noms : nom commercial / DCI / ATC / classe / equivalents / ambiguite.

Dictionnaire attendu : data/processed/dictionnaire_medicaments.csv
(colonnes : alias, dci, atc, type, classe, classe_thesaurus, statut, forme, dosage, marque).
"""

from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process

SEUIL_OK = 90        # score >= 90 => ok
SEUIL_AMBIGU = 8     # ecart < 8 => ambigu (DCI differentes)


def norm(s: str | None) -> str:
    """Normalise une chaine : minuscules, sans accents, espaces unifies."""
    if s is None:
        return ""
    text = unicodedata.normalize("NFD", str(s).lower().strip())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def norm_compact(s: str | None) -> str:
    """Normalisation compacte utile pour codes ATC ou marques colles."""
    base = norm(s)
    return re.sub(r"[^a-z0-9]+", "", base)


# Sels, hydrates et formes galeniques courantes. Ils ne changent pas la DCI :
# « chlorhydrate de tramadol » et « tramadol » designent la meme substance.
_SELS = frozenset({
    "anhydre", "anhydrous", "besilate", "bromide", "bromure", "chlorhydrate",
    "citrate", "dihydrate", "fumarate", "gluconate", "hydrate",
    "hydrochloride", "iodide", "iodure", "lactate", "maleate", "mesylate",
    "monohydrate", "nitrate", "phosphate", "succinate", "sulfate",
    "sulphate", "tartrate", "acetate",
})
# Un element seul peut etre la substance elle-meme (« calcium carbonate »).
# On ne le retire donc que lorsqu'il suit un nom de substance.
_SELS_ELEMENTS = frozenset({
    "calcium", "calcique", "magnesium", "magnesien", "potassium",
    "potassique", "sodique", "sodium",
})
_CONNECTEURS_SEL = frozenset({"de", "d"})


def _sans_sel(texte: str) -> str:
    """Retire les sels/hydrates sans toucher au reste du nom."""
    tokens = [t for t in re.split(r"[\s\-]+", texte) if t]
    gardes: list[str] = []
    for index, token in enumerate(tokens):
        if token in _SELS:
            continue
        if token in _SELS_ELEMENTS and index > 0:
            continue
        if token in _CONNECTEURS_SEL and not gardes:
            continue
        gardes.append(token)
    while gardes and gardes[-1] in _CONNECTEURS_SEL:
        gardes.pop()
    # Ne jamais reduire une substance a un simple element : « sodium
    # acetate » et « magnesium sulfate » restent des noms complets.
    if gardes and all(t in _SELS_ELEMENTS for t in gardes) and len(tokens) > 1:
        return texte
    return " ".join(gardes)


def norm_dci(s: str | None) -> str:
    """Normalise une DCI en ignorant accents, sels et hydrates.

    La valeur canonique du dictionnaire n'est jamais modifiee : cette forme
    sert uniquement aux comparaisons et a la recherche d'equivalents.
    """
    base = norm(s)
    if not base:
        return ""
    base = re.sub(r"\([^)]*\)", " ", base)
    base = re.sub(r"[^a-z0-9\s-]+", " ", base)
    base = re.sub(r"\s+", " ", base).strip()
    sans_sel = _sans_sel(base)
    return sans_sel or base


def norm_forme(s: str | None) -> str:
    """Normalise une forme pharmaceutique pour comparaison."""
    base = norm_compact(s)
    variantes = {
        "cp": "comprime",
        "cpr": "comprime",
        "comprimes": "comprime",
        "gel": "gelule",
        "gelules": "gelule",
        "gellules": "gelule",
        "sachets": "sachet",
    }
    return variantes.get(base, base)


def norm_dosage(s: str | None) -> str:
    """Normalise un dosage : unites collees, accents et espaces ignores."""
    texte = norm(s)
    if not texte:
        return ""
    texte = (
        texte.replace("microgrammes", "mcg")
        .replace("microgramme", "mcg")
        .replace("µg", "mcg")
        .replace("ug", "mcg")
        .replace("milligrammes", "mg")
        .replace("milligramme", "mg")
        .replace("grammes", "g")
        .replace("gramme", "g")
        .replace("millilitres", "ml")
        .replace("millilitre", "ml")
        .replace(",", ".")
    )
    texte = re.sub(r"\s+", "", texte)
    return re.sub(r"[^a-z0-9.]+", "", texte)


def charger(path: Path) -> list[dict[str, str]]:
    """Charge le dictionnaire de normalisation depuis un fichier CSV."""
    with open(path, encoding="utf-8", newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def trouver_equivalents(
    dci: str,
    forme: str,
    dosage: str,
    dico: list[dict[str, str]],
    exclure_marque: str | None = None,
) -> list[dict[str, str]]:
    """Retourne les produits equivalents : meme DCI, meme forme et meme dosage.

    La comparaison des DCI ignore les sels et hydrates (« chlorhydrate de »,
    « sodium », etc.). La valeur renvoyee reste celle du dictionnaire.
    """
    target_dci = norm_dci(dci)
    target_forme = norm_forme(forme)
    target_dosage = norm_dosage(dosage)
    excluded_brand = norm_compact(exclure_marque) if exclure_marque else ""

    if not target_dci or not target_forme or not target_dosage:
        return []

    equivalents: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str, str, str]] = set()

    for row in dico:
        if row.get("type") != "marque":
            continue
        if norm_dci(row.get("dci")) != target_dci:
            continue
        if norm_forme(row.get("forme")) != target_forme:
            continue
        if norm_dosage(row.get("dosage")) != target_dosage:
            continue

        marque_val = row.get("marque") or row.get("alias") or ""
        if excluded_brand and norm_compact(marque_val) == excluded_brand:
            continue

        key = (
            norm_dci(row.get("dci")),
            norm_compact(marque_val),
            norm_forme(row.get("forme")),
            norm_dosage(row.get("dosage")),
        )
        if key in seen_keys:
            continue
        seen_keys.add(key)
        equivalents.append(dict(row))

    return equivalents


def _candidat(
    row: dict[str, str],
    score: float = 100.0,
    alias: str | None = None,
) -> dict[str, Any]:
    """Construit un candidat homogene a partir d'une ligne du dictionnaire."""
    return {
        "alias": row.get("alias", "") if alias is None else alias,
        "dci": row.get("dci", ""),
        "atc": row.get("atc", ""),
        "classe": row.get("classe", ""),
        "classe_thesaurus": row.get("classe_thesaurus", ""),
        "statut": row.get("statut", ""),
        "forme": row.get("forme", ""),
        "dosage": row.get("dosage", ""),
        "marque": row.get("marque", ""),
        "score": float(score),
    }


def _ligne_reference(rows: list[dict[str, str]]) -> dict[str, str]:
    """Prefere la ligne DCI canonique, sinon la premiere ligne stable."""
    return next((r for r in rows if r.get("type") == "dci"), rows[0])


def _resultat_ok(row: dict[str, str], dico: list[dict[str, str]]) -> dict[str, Any]:
    top = _candidat(row)
    eqs = trouver_equivalents(
        top["dci"],
        top.get("forme", ""),
        top.get("dosage", ""),
        dico,
        exclure_marque=(top.get("marque") or top.get("alias") or ""),
    )
    return {"statut": "ok", "candidats": [top], "equivalents": eqs}


def resoudre(saisie: str, dico: list[dict[str, str]]) -> dict[str, Any]:
    """Resout une saisie vers {statut: ok|ambigu|inconnu, candidats: [...], equivalents: [...]}.

    Une correspondance exacte (alias, marque, DCI ou DCI sans sel) est
    tranchee de facon deterministe. Les noms seulement proches restent
    signales comme ambigus, jamais tranches en silence.
    """
    query = norm(saisie)
    if not query or not dico:
        return {"statut": "inconnu", "candidats": [], "equivalents": []}

    # Correspondance exacte sur code ATC (ex. C08CA01)
    query_compact = norm_compact(saisie)
    if re.fullmatch(r"[a-z]\d{2}[a-z]{2}\d{2}", query_compact):
        atc_matches = [r for r in dico if norm_compact(r.get("atc")) == query_compact]
        if atc_matches:
            dcis_atc = {r.get("dci") for r in atc_matches if r.get("dci")}
            cands = [
                {
                    "alias": r.get("alias", ""),
                    "dci": r.get("dci", ""),
                    "atc": r.get("atc", ""),
                    "classe": r.get("classe", ""),
                    "classe_thesaurus": r.get("classe_thesaurus", ""),
                    "statut": r.get("statut", ""),
                    "forme": r.get("forme", ""),
                    "dosage": r.get("dosage", ""),
                    "marque": r.get("marque", ""),
                    "score": 100.0,
                }
                for r in atc_matches[:5]
            ]
            if len(dcis_atc) > 1:
                return {"statut": "ambigu", "candidats": cands, "equivalents": []}
            top = cands[0]
            eqs = trouver_equivalents(
                top["dci"],
                top.get("forme", ""),
                top.get("dosage", ""),
                dico,
                exclure_marque=(top.get("marque") or top.get("alias") or ""),
            )
            return {"statut": "ok", "candidats": [top], "equivalents": eqs}

    alias_map: dict[str, dict[str, str]] = {}
    marque_map: dict[str, list[dict[str, str]]] = {}
    dci_map: dict[str, list[dict[str, str]]] = {}
    alias_sans_sel: dict[str, list[dict[str, str]]] = {}

    for r in dico:
        key = norm(r.get("alias"))
        if key and key not in alias_map:
            alias_map[key] = r
        marque = norm(r.get("marque"))
        if marque:
            marque_map.setdefault(marque, []).append(r)
        dci = norm_dci(r.get("dci"))
        if dci:
            dci_map.setdefault(dci, []).append(r)
        alias_base = norm_dci(r.get("alias"))
        if alias_base:
            alias_sans_sel.setdefault(alias_base, []).append(r)

    if not alias_map:
        return {"statut": "inconnu", "candidats": [], "equivalents": []}

    # 1) Correspondance exacte prioritaire sur l'alias normalise.
    if query in alias_map:
        return _resultat_ok(alias_map[query], dico)

    # 2) Correspondance exacte sur la marque (colonne dediee).
    if query in marque_map:
        rows = marque_map[query]
        if len({norm_dci(r.get("dci")) for r in rows if r.get("dci")}) > 1:
            cands = [_candidat(r) for r in rows[:3]]
            return {"statut": "ambigu", "candidats": cands, "equivalents": []}
        return _resultat_ok(_ligne_reference(rows), dico)

    # 3) Correspondance exacte sur la DCI, sels et hydrates ignores.
    query_dci = norm_dci(saisie)
    if query_dci in dci_map:
        rows = dci_map[query_dci]
        dcis = {norm_dci(r.get("dci")) for r in rows if r.get("dci")}
        if len(dcis) > 1:
            cands = [_candidat(r) for r in rows[:3]]
            return {"statut": "ambigu", "candidats": cands, "equivalents": []}
        return _resultat_ok(_ligne_reference(rows), dico)

    # 4) Alias exact une fois le sel retire (ex. « chlorhydrate de tramadol »).
    if query_dci in alias_sans_sel:
        rows = alias_sans_sel[query_dci]
        dcis = {norm_dci(r.get("dci")) for r in rows if r.get("dci")}
        if len(dcis) > 1:
            cands = [_candidat(r) for r in rows[:3]]
            return {"statut": "ambigu", "candidats": cands, "equivalents": []}
        return _resultat_ok(_ligne_reference(rows), dico)

    # 5) Noms seulement proches : on signale sans trancher.
    res = process.extract(query, list(alias_map.keys()), scorer=fuzz.WRatio, limit=5)
    if not res or res[0][1] < 70:
        return {"statut": "inconnu", "candidats": [], "equivalents": []}

    cands: list[dict[str, Any]] = []
    for a, score, _ in res:
        cands.append(_candidat(alias_map[a], score=score, alias=a))

    top_score = cands[0]["score"]
    near_cands = [c for c in cands if (top_score - c["score"]) < SEUIL_AMBIGU]
    dcis = {c["dci"] for c in near_cands if c["dci"]}

    if len(dcis) > 1 or top_score < SEUIL_OK:
        return {"statut": "ambigu", "candidats": cands[:3], "equivalents": []}

    best = cands[0]
    eqs = trouver_equivalents(
        best["dci"],
        best.get("forme", ""),
        best.get("dosage", ""),
        dico,
        exclure_marque=(best.get("marque") or best.get("alias")),
    )
    return {"statut": "ok", "candidats": [best], "equivalents": eqs}
