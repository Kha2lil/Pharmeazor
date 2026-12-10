"""F4 - Construit les passages (chunks) partages par BM25, les vecteurs
et la recherche hybride.

Les rubriques deja extraites servent de premiere frontiere ; on ne decoupe
qu'ensuite par taille. Les documents sans rubrique sont decoupes depuis le
texte brut. Chaque passage garde ses metadonnees et ses positions en
caracteres dans le texte source (le texte d'origine n'est jamais reecrit).

Trois profils de taille sont construits en une seule passe avec --variantes :
    400 / 50, 800 / 100, 1200 / 150 caracteres de chevauchement
Soit un ratio de chevauchement constant de 12,5 % pour comparer les tailles
sans changer la regle de recouvrement. Le profil 800 est le fichier canonique
`chunks.jsonl` deja utilise par les tests.

Usage :
    .venv\\Scripts\\python.exe -m scripts.construire_chunks --variantes
    .venv\\Scripts\\python.exe -m scripts.construire_chunks --taille 400 \\
        --chevauchement 50 --sortie data/processed/chunks_400.jsonl \\
        --manifeste data/processed/chunks_400_manifest.json
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from src.config import ROOT

TEXTES_INDEX = ROOT / "data" / "processed" / "textes_index.csv"
DOSSIER_RUBRIQUES = ROOT / "data" / "processed" / "rubriques"
SORTIE = ROOT / "data" / "processed" / "chunks.jsonl"
MANIFESTE = ROOT / "data" / "processed" / "chunks_manifest.json"

TAILLE_DEFAUT = 800
CHEVAUCHEMENT_DEFAUT = 100
LONGUEUR_MIN = 20

# nom du profil -> (taille cible, chevauchement) ; 50/400 = 100/800 = 150/1200
PROFILS: dict[str, tuple[int, int]] = {
    "400": (400, 50),
    "800": (800, 100),
    "1200": (1200, 150),
}
NOMS_FICHIERS: dict[str, tuple[str, str]] = {
    "400": ("chunks_400.jsonl", "chunks_400_manifest.json"),
    "800": ("chunks.jsonl", "chunks_manifest.json"),
    "1200": ("chunks_1200.jsonl", "chunks_1200_manifest.json"),
}

# On ne coupe jamais entre un nombre et son unite (« 20 » | « mg »).
RE_NOMBRE = re.compile(r"^[\d.,]+$")
RE_UNITE = re.compile(
    r"^(?:mg|µg|mcg|g|ml|l|%|kg|ui|mmol|jour|jours|fois|h|heures?|min|"
    r"secondes?|comprim[ée]s?|gélules?)\b",
    re.IGNORECASE,
)


def tokens_avec_espaces(texte: str) -> list[str]:
    """Decoupe en mots en gardant l'espace qui suit : la concatenation
    reproduit exactement le texte d'origine."""
    return re.findall(r"\S+\s*", texte)


def _debut_valide(tokens: list[str], i: int) -> int:
    while i > 0 and RE_UNITE.match(tokens[i].strip()) and RE_NOMBRE.match(tokens[i - 1].strip()):
        i -= 1
    return i


def _fin_valide(tokens: list[str], j: int) -> int:
    while j > 0 and j < len(tokens) and RE_NOMBRE.match(tokens[j - 1].strip()) and RE_UNITE.match(tokens[j].strip()):
        j += 1
    return min(j, len(tokens))


def tranches(texte: str, taille: int, chevauchement: int) -> list[tuple[int, int]]:
    """Renvoie les paires (debut, fin) en caracteres relatives a `texte`."""
    tokens = tokens_avec_espaces(texte)
    if not tokens:
        return []
    positions = [0]
    for mot in tokens:
        positions.append(positions[-1] + len(mot))

    resultat: list[tuple[int, int]] = []
    i = 0
    while i < len(tokens):
        j, longueur = i, 0
        while j < len(tokens) and longueur < taille:
            longueur += len(tokens[j])
            j += 1
        j = _fin_valide(tokens, j)
        if j <= i:
            j = i + 1
        debut_rel = positions[_debut_valide(tokens, i)]
        fin_rel = positions[j]
        resultat.append((debut_rel, fin_rel))
        if j >= len(tokens):
            break

        cible = positions[j] - chevauchement
        nouvel_i = j - 1
        while nouvel_i > i and positions[nouvel_i] > cible:
            nouvel_i -= 1
        nouvel_i = _debut_valide(tokens, nouvel_i)
        i = nouvel_i if nouvel_i > i else i + 1

    # Un dernier passage trop court est fondu dans le precedent.
    if len(resultat) > 1:
        a, b = resultat[-1]
        if b - a < max(LONGUEUR_MIN, taille // 4):
            resultat[-2] = (resultat[-2][0], b)
            resultat.pop()
    return resultat


def charger_index() -> list[dict]:
    with open(TEXTES_INDEX, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _relatif(chemin: Path) -> str:
    """Accepte un chemin absolu ou deja relatif a la racine du projet."""
    try:
        return str(chemin.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(chemin)


def extraire_passages(fiche: dict, texte: str) -> list[tuple[str, str, str, int]]:
    """(rubrique, titre, passage, position absolue du debut)."""
    items: list[tuple[str, str, str, int]] = []
    for rubrique, donnees in fiche.get("rubriques", {}).items():
        if not donnees.get("trouve"):
            continue
        debut, fin = donnees.get("debut"), donnees.get("fin")
        if debut is None or fin is None or fin <= debut:
            continue
        brut = texte[debut:fin]
        passage = brut.strip()
        if len(passage) < LONGUEUR_MIN:
            continue
        debut_abs = debut + (len(brut) - len(brut.lstrip()))
        items.append((rubrique, donnees.get("titre", ""), passage, debut_abs))
    if not items:
        items.append(("texte", "", texte.strip(), 0))
    return items


def construire(
    lignes: list[dict],
    taille: int,
    chevauchement: int,
    sortie: Path,
    manifeste_path: Path,
    profil: str,
) -> dict:
    """Ecrit un profil de chunks et son manifeste ; renvoie le manifeste."""
    if taille < 100:
        sys.exit("--taille doit etre >= 100")
    if not 0 <= chevauchement < taille // 2:
        sys.exit("--chevauchement doit etre >= 0 et < taille/2")

    sortie.parent.mkdir(parents=True, exist_ok=True)
    nb_chunks = 0
    par_source: Counter[str] = Counter()
    par_rubrique: Counter[str] = Counter()
    docs_avec_rubrique = 0
    docs_fallback = 0
    verifications = 0

    with open(sortie, "w", encoding="utf-8", newline="\n") as sortie_f:
        for ligne in lignes:
            doc_id = ligne["doc_id"]
            chemin = ROOT / ligne["chemin_texte"]
            if not chemin.is_file():
                sys.exit(f"Texte manquant : {chemin}")
            texte = chemin.read_text(encoding="utf-8")

            fiche_path = DOSSIER_RUBRIQUES / f"{doc_id}.json"
            fiche = json.loads(fiche_path.read_text(encoding="utf-8")) if fiche_path.is_file() else {"rubriques": {}}
            passages = extraire_passages(fiche, texte)
            if any(r != "texte" for r, _, _, _ in passages):
                docs_avec_rubrique += 1
            else:
                docs_fallback += 1

            compteur = 0
            for rubrique, titre, passage, debut_abs in passages:
                for debut_rel, fin_rel in tranches(passage, taille, chevauchement):
                    morceau = passage[debut_rel:fin_rel]
                    chunk_texte = morceau.strip()
                    if len(chunk_texte) < LONGUEUR_MIN:
                        continue
                    decalage = len(morceau) - len(morceau.lstrip())
                    debut_car = debut_abs + debut_rel + decalage
                    fin_car = debut_car + len(chunk_texte)
                    # Le passage doit rester un extrait mot pour mot du texte source.
                    if texte[debut_car:fin_car] != chunk_texte:
                        raise ValueError(f"Offset invalide : {doc_id} {rubrique} {debut_car}-{fin_car}")
                    verifications += 1
                    compteur += 1
                    objet = {
                        "chunk_id": f"{doc_id}:{rubrique}:{compteur:03d}",
                        "profil": profil,
                        "doc_id": doc_id,
                        "medicament": ligne["medicament"],
                        "source": ligne["source"],
                        "langue": ligne["langue"],
                        "autorite": int(ligne["autorite"]),
                        "url": ligne["url"],
                        "date_collecte": ligne["date_collecte"],
                        "rubrique": rubrique,
                        "titre": titre,
                        "texte": chunk_texte,
                        "texte_embedding": (
                            f"{titre}\n{chunk_texte}"
                            if titre and not chunk_texte.startswith(titre)
                            else chunk_texte
                        ),
                        "debut_car": debut_car,
                        "fin_car": fin_car,
                        "nb_caracteres": len(chunk_texte),
                        "origine": "rubrique" if rubrique != "texte" else "texte_brut",
                    }
                    sortie_f.write(json.dumps(objet, ensure_ascii=False) + "\n")
                    nb_chunks += 1
                    par_source[ligne["source"]] += 1
                    par_rubrique[rubrique] += 1

    manifeste = {
        "date": date.today().isoformat(),
        "profil": profil,
        "taille_cible": taille,
        "chevauchement": chevauchement,
        "ratio_chevauchement": round(chevauchement / taille, 4),
        "longueur_min": LONGUEUR_MIN,
        "regle_coupe": "frontiere de rubrique, puis tokens ; jamais entre un nombre et son unite",
        "documents": len(lignes),
        "documents_avec_rubrique": docs_avec_rubrique,
        "documents_sans_rubrique": docs_fallback,
        "chunks": nb_chunks,
        "par_source": dict(sorted(par_source.items())),
        "par_rubrique": dict(sorted(par_rubrique.items())),
        "offsets_verifies": verifications,
        "fichier": _relatif(sortie),
        "note": "texte_embedding ajoute le titre pour l'encodage ; 'texte' reste un extrait exact.",
    }
    manifeste_path.parent.mkdir(parents=True, exist_ok=True)
    manifeste_path.write_text(json.dumps(manifeste, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[{profil}] Ecrit : {_relatif(sortie)} ({nb_chunks} chunks)")
    print(f"[{profil}] Ecrit : {_relatif(manifeste_path)} | ratio chevauchement {manifeste['ratio_chevauchement']:.3f}")
    print(f"[{profil}] Documents avec rubrique : {docs_avec_rubrique} | sans rubrique : {docs_fallback}")
    print(f"[{profil}] Offsets verifies : {verifications}")
    return manifeste


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--taille", type=int, default=TAILLE_DEFAUT)
    ap.add_argument("--chevauchement", type=int, default=CHEVAUCHEMENT_DEFAUT)
    ap.add_argument("--sortie", type=Path, default=SORTIE)
    ap.add_argument("--manifeste", type=Path, default=MANIFESTE)
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--profil", default="personnalise", help="nom ecrit dans chaque chunk et le manifeste")
    ap.add_argument(
        "--variantes",
        action="store_true",
        help="construit les 3 profils 400/50, 800/100 et 1200/150 en une seule passe",
    )
    args = ap.parse_args()

    lignes = charger_index()
    if args.limite:
        lignes = lignes[: args.limite]

    if args.variantes:
        for profil, (taille, chevauchement) in PROFILS.items():
            nom_chunks, nom_manifeste = NOMS_FICHIERS[profil]
            construire(
                lignes,
                taille,
                chevauchement,
                ROOT / "data" / "processed" / nom_chunks,
                ROOT / "data" / "processed" / nom_manifeste,
                profil,
            )
        return

    construire(lignes, args.taille, args.chevauchement, args.sortie, args.manifeste, args.profil)


if __name__ == "__main__":
    main()
