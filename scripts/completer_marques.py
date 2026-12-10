"""Complète la colonne `marque_brute` de data/metadata/documents.csv à partir des
index locaux (BDPM, ANPP, DailyMed, EMA) et des textes extraits (AFMPS, ANPP, DailyMed, ANSM).

Rejouable (idempotent) : crée une sauvegarde `documents.csv.bak` avant écriture,
conserve strictement les 14 colonnes et ne modifie jamais `doc_id` ni `sha256`.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DOCS_CSV = ROOT / "data" / "metadata" / "documents.csv"
BACKUP_CSV = ROOT / "data" / "metadata" / "documents.csv.bak"
TEXTES_DIR = ROOT / "data" / "processed" / "textes"

ANPP_INDEX = ROOT / "data" / "raw" / "anpp" / "catalogue_index.json"
DAILYMED_INDEX = ROOT / "data" / "raw" / "dailymed" / "catalogue_index.json"
EMA_XLSX = ROOT / "data" / "raw" / "ema" / "medicines.xlsx"


def nettoyer_marque(val: str) -> str:
    val = re.sub(r"\s+", " ", str(val or "")).strip(" -–—:;,.")
    return val[:120]


def charger_map_anpp() -> dict[str, str]:
    if not ANPP_INDEX.exists():
        return {}
    data = json.loads(ANPP_INDEX.read_text(encoding="utf-8"))
    return {p["url"]: nettoyer_marque(p.get("marque", "")) for p in data if p.get("url") and p.get("marque")}


def charger_map_dailymed() -> dict[str, str]:
    if not DAILYMED_INDEX.exists():
        return {}
    data = json.loads(DAILYMED_INDEX.read_text(encoding="utf-8"))
    mapping = {}
    for p in data:
        titre = str(p.get("titre", ""))
        marque = titre.split("-", 1)[0] if "-" in titre else titre
        marque = nettoyer_marque(marque)
        if not marque:
            continue
        for k in ("url_pdf", "url_xml"):
            if p.get(k):
                mapping[p[k]] = marque
        if p.get("setid"):
            mapping[p["setid"]] = marque
    return mapping


def charger_map_ema() -> dict[str, str]:
    if not EMA_XLSX.exists():
        return {}
    try:
        import pandas as pd
        df = pd.read_excel(EMA_XLSX)
        mapping = {}
        for _, row in df.iterrows():
            nom = nettoyer_marque(row.get("Name of medicine", ""))
            if nom:
                mapping[nom.lower()] = nom
        return mapping
    except Exception:
        return {}


def lire_texte_doc(doc_id: str) -> str:
    p = TEXTES_DIR / f"{doc_id}.txt"
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="ignore")


def extraire_marque_depuis_texte(source: str, texte: str) -> str:
    if not texte:
        return ""
    lignes = [l.strip() for l in texte.splitlines() if l.strip()]
    if not lignes:
        return ""

    # 1. DailyMed : première ligne = "MARQUE - substance dosage..."
    if source == "dailymed":
        premiere = lignes[0]
        if "-" in premiere:
            return nettoyer_marque(premiere.split("-", 1)[0])
        return nettoyer_marque(premiere)

    # 2. AFMPS RCP (FR et NL, avec gestion des sauts de ligne après "1.")
    if source == "afmps":
        debut_texte = "\n".join(lignes[:60])
        # Cas A : "1." suivi sur la même ligne ou la ligne suivante de DENOMINATION / NAAM VAN HET GENEESMIDDEL
        m = re.search(
            r"(?:^|\n)\s*1\.?\s*(?:d[ée]nomination\s+du\s+m[ée]dicament|naam\s+van\s+het\s+geneesmiddel)\s*\n+([^\n]+)",
            debut_texte,
            re.I,
        )
        if m:
            candidat = nettoyer_marque(m.group(1))
            if candidat and not re.match(r"^2\.?\s*(?:composition|kwalitatieve)", candidat, re.I):
                return candidat

        # Cas B : Ligne contenant "- Résumé des caractéristiques" ou "- Samenvatting van de kenmerken"
        for l in lignes[:20]:
            if re.search(r"r[ée]sum[ée]\s+des\s+caract[ée]ristiques|samenvatting\s+van\s+de\s+kenmerken", l, re.I) and "-" in l:
                return nettoyer_marque(l.split("-", 1)[0])

        # Cas C : Repli sur la phrase d'indication ("<Marque> est indiqué" / "<Marque> is geïndiceerd")
        m_ind = re.search(
            r"(?:^|\n)\s*([A-ZÀ-Ÿ][A-Za-zÀ-ÿ0-9\s\-/+.,]{2,70}?)\s+(?:est\s+indiqu[ée]|is\s+ge[ïi]ndiceerd)\b",
            debut_texte,
        )
        if m_ind:
            return nettoyer_marque(m_ind.group(1))

    # 3. AFMPS Notice : ligne avant/après "Notice :" ou première ligne significative
    if source == "afmps_notice":
        for i, l in enumerate(lignes[:25]):
            if re.match(r"^notice\s*:", l, re.I) and i + 1 < len(lignes):
                return nettoyer_marque(lignes[i + 1])
        for l in lignes[:10]:
            if len(l) > 3 and not re.match(r"^(page|\d+/\d+|notice|annexe)", l, re.I):
                return nettoyer_marque(l)

    # 4. ANSM Notice (repli si URL absente de BDPM) : après "1. QU'EST-CE QUE <MARQUE> ET DANS QUELS CAS..."
    if source == "ansm_notice":
        debut_texte = " ".join(lignes[:40])
        m = re.search(
            r"1\.?\s*QU[’']EST-CE\s+QUE\s+(.+?)\s+ET\s+DANS\s+QUELS\s+CAS",
            debut_texte,
            re.I,
        )
        if m:
            return nettoyer_marque(m.group(1))
        for i, l in enumerate(lignes[:30]):
            if re.match(r"^d[ée]nomination\s+du\s+m[ée]dicament$", l, re.I) and i + 1 < len(lignes):
                if "redirection" not in lignes[i + 1].lower():
                    return nettoyer_marque(lignes[i + 1])

    # 5. ANPP : souvent en tête de page ou après "1. DENOMINATION"
    if source == "anpp":
        debut_texte = "\n".join(lignes[:40])
        m = re.search(r"(?:^|\n)\s*1\.?\s*d[ée]nomination[^\n]*\n+([^\n]+)", debut_texte, re.I)
        if m:
            return nettoyer_marque(m.group(1))
        for l in lignes[:8]:
            if len(l) > 3 and not re.match(r"^(r[ée]sum[ée]|annexe|page|\d+)", l, re.I):
                return nettoyer_marque(l)

    return ""


def main() -> None:
    if not DOCS_CSV.exists():
        raise FileNotFoundError(f"Introuvable : {DOCS_CSV}")

    with open(DOCS_CSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    # Indexer les marques BDPM par URL (même URL /CIS que ansm_notice)
    bdpm_par_url = {
        r["url"]: r["marque_brute"].strip()
        for r in rows
        if r["source"] == "bdpm" and r.get("marque_brute", "").strip()
    }

    map_anpp = charger_map_anpp()
    map_dailymed = charger_map_dailymed()
    map_ema = charger_map_ema()

    stats = {}
    for r in rows:
        src = r["source"]
        if r.get("marque_brute", "").strip():
            continue
        if src in {"thesaurus", "afmps_dhpc"}:
            continue

        marque = ""
        url = r.get("url", "")

        if src == "ansm_notice":
            marque = bdpm_par_url.get(url, "") or extraire_marque_depuis_texte(src, lire_texte_doc(r["doc_id"]))

        elif src == "anpp":
            marque = map_anpp.get(url, "") or extraire_marque_depuis_texte(src, lire_texte_doc(r["doc_id"]))

        elif src == "dailymed":
            m_sid = re.search(r"setId=([a-zA-Z0-9-]+)", url)
            sid = m_sid.group(1) if m_sid else ""
            marque = (
                map_dailymed.get(url, "")
                or map_dailymed.get(sid, "")
                or extraire_marque_depuis_texte(src, lire_texte_doc(r["doc_id"]))
            )

        elif src == "ema":
            # Ex: .../pedea-epar-product-information_en.pdf -> Pedea
            m_ema = re.search(r"/([a-z0-9-]+)-epar-product-information", url.lower())
            slug_ema = m_ema.group(1) if m_ema else ""
            marque = map_ema.get(slug_ema, "") or (slug_ema.capitalize() if slug_ema else "")

        elif src in {"afmps", "afmps_notice"}:
            marque = extraire_marque_depuis_texte(src, lire_texte_doc(r["doc_id"]))

        if marque:
            r["marque_brute"] = marque
            stats[src] = stats.get(src, 0) + 1

    # Sauvegarde de sécurité avant écrasement
    if not BACKUP_CSV.exists():
        BACKUP_CSV.write_bytes(DOCS_CSV.read_bytes())

    with open(DOCS_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print("Complétion de marque_brute terminée :")
    for src, nb in sorted(stats.items()):
        print(f"  - {src:<14} : +{nb} lignes complétées")
    restants = sum(1 for r in rows if not r.get("marque_brute", "").strip())
    print(f"Total lignes encore vides (thesaurus / dhpc / non détectées) : {restants} / {len(rows)}")


if __name__ == "__main__":
    main()
