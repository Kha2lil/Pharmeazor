"""F2 - Extraction structurée des rubriques et évaluation manuelle.

Ce module ajoute une couche stable au-dessus du moteur déterministe
``src.extraction.rubriques`` :

- ``RUBRIQUES_CIBLES`` : rubriques recherchées dans les notices et RCP ;
- ``extraire_rubriques_document`` : renvoie des enregistrements structurés
  (rubrique, titre, bornes en caractères, ``texte_original`` exact et
  provenance) ;
- ``evaluer_echantillon_manuel`` : compare un échantillon annoté à la main
  (CSV ou JSON) aux extractions et calcule précision, rappel et taux de
  correspondance ;
- un point d'entrée CLI : ``python -m src.extraction.extraction_rubriques``.

Règle de base : aucun texte n'est inventé. ``texte_original`` est toujours
une sous-chaîne exacte du document source. Une rubrique absente est marquée
``trouve=False`` avec une raison, jamais remplie par une supposition.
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
from typing import Iterable, Mapping, Sequence

from src.config import ROOT
from src.extraction.rubriques import (
    classer_ligne,
    extraire_rubriques as _extraire_rubriques_texte,
    normaliser as _normaliser_texte,
)

# Rubriques cibles. La cinquième est optionnelle : elle est extraite si le
# document la contient, sans être exigée pour juger une notice complète.
RUBRIQUES_CIBLES = (
    "indications",
    "contre_indications",
    "posologie",
    "interactions",
    "effets_indesirables",
)
RUBRIQUES_OBLIGATOIRES = RUBRIQUES_CIBLES[:4]

# Variantes de titres rencontrées dans les notices françaises, les RCP et
# les documents anglophones. Elles servent de garde-fou documentaire et de
# détection de titre lisible ; l'extraction réelle reste celle du moteur
# ``src.extraction.rubriques``, qui gère aussi les numéros RCP et les
# titres en question des notices patient.
VARIANTES_TITRES: dict[str, tuple[str, ...]] = {
    "indications": (
        "indications therapeutiques",
        "indications and usage",
        "indications",
        "dans quels cas est-il utilise",
        "what is",
    ),
    "contre_indications": (
        "contre-indications",
        "contre indications",
        "contraindications",
        "ne prenez jamais",
        "n'utilisez jamais",
        "do not use",
    ),
    "posologie": (
        "posologie et mode d'administration",
        "posologie et mode d'emploi",
        "posologie",
        "dosage and administration",
        "comment prendre",
        "directions",
    ),
    "interactions": (
        "interactions medicamenteuses",
        "interactions avec d'autres medicaments",
        "autres medicaments",
        "drug interactions",
        "interactions",
    ),
    "effets_indesirables": (
        "effets indesirables",
        "effets secondaires",
        "side effects",
        "adverse reactions",
    ),
}

# Valeurs textuelles acceptées dans les annotations manuelles.
VRAI_KEYS = {"oui", "yes", "true", "1", "conforme", "ok", "valide", "correct", "present"}
FAUX_KEYS = {
    "non", "no", "false", "0", "non_conforme", "incorrect", "invalide",
    "absent", "absente", "manquant", "manquante",
}
ABSENT_KEYS = {"absent", "absente", "manquant", "manquante"}

# Les anciens échantillons annotés utilisent des lignes préfixées
# (`00038 | ...`), parfois concaténées sans retour à la ligne. On retire ce
# préfixe uniquement pour comparer les extraits.
RE_PREFIXE_LIGNE = re.compile(r"\d{5}\s*\|\s?")


# ---------------------------------------------------------------------------
# Normalisation et détection de titres
# ---------------------------------------------------------------------------
def normaliser_cle(valeur: object) -> str:
    """Normalise une rubrique ou un jugement en clé stable (``contre_indications``)."""
    texte = _normaliser_texte(str(valeur or ""))
    return re.sub(r"[^a-z0-9]+", "_", texte).strip("_")


def detecter_rubrique_titre(ligne: str) -> str | None:
    """Renvoie la rubrique visée par un titre, ou ``None``.

    Le moteur principal reste ``classer_ligne``. Cette fonction ajoute une
    lecture explicite des variantes documentaires (``POSOLOGIE ET MODE
    D'ADMINISTRATION``, ``INTERACTIONS MEDICAMENTEUSES``, etc.).
    """
    rubrique, _, _, _ = classer_ligne(ligne)
    if rubrique in RUBRIQUES_CIBLES:
        return rubrique
    if rubrique == "__stop__":
        return None
    texte = _normaliser_texte(str(ligne or ""))
    if not texte or len(texte) > 160 or texte.endswith("."):
        return None
    for cible, variantes in VARIANTES_TITRES.items():
        if any(variante in texte for variante in variantes):
            return cible
    return None


# ---------------------------------------------------------------------------
# Extraction structurée
# ---------------------------------------------------------------------------
def _autorite(valeur: object) -> object:
    """Conserve l'autorité d'origine, en convertissant les nombres textuels."""
    if valeur is None or valeur == "":
        return ""
    try:
        return int(valeur)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return valeur


def _provenance(metadonnees: Mapping[str, object] | None) -> dict:
    meta = dict(metadonnees or {})
    return {
        "doc_id": str(meta.get("doc_id") or ""),
        "medicament": str(meta.get("medicament") or ""),
        "source": str(meta.get("source") or ""),
        "autorite": _autorite(meta.get("autorite")),
        "date_collecte": str(meta.get("date_collecte") or ""),
    }


def _bornes_lignes(texte: str, debut: int, fin: int) -> tuple[int, int]:
    """Numéros de ligne (1-based) du début et de la dernière ligne du passage."""
    debut = max(0, min(int(debut), len(texte)))
    fin = max(debut, min(int(fin), len(texte)))
    ligne_debut = texte.count("\n", 0, debut) + 1
    ligne_fin = texte.count("\n", 0, max(debut, fin - 1)) + 1
    return ligne_debut, ligne_fin


def _echec(base: dict, raison: str, titre: str = "", methode: str = "") -> dict:
    return {
        **base,
        "titre": titre,
        "methode": methode,
        "trouve": False,
        "raison": raison,
        "debut": None,
        "fin": None,
        "longueur": 0,
        "ligne_debut": None,
        "ligne_fin": None,
        "texte_original": "",
    }


def extraire_rubriques_document(
    texte: str,
    metadonnees: Mapping[str, object] | None = None,
    *,
    rubriques: Sequence[str] = RUBRIQUES_CIBLES,
    date_extraction: str | None = None,
) -> dict:
    """Extrait les rubriques d'un document et renvoie une fiche structurée.

    Chaque enregistrement contient la provenance (``doc_id``, ``medicament``,
    ``source``, ``autorite``, ``date_collecte``), le titre reconnu, les
    positions ``debut``/``fin`` en caractères, les lignes correspondantes et
    ``texte_original``. Ce dernier est la sous-chaîne brute du document :
    il n'est jamais reconstruit ni reformulé.
    """
    texte = str(texte or "")
    base_provenance = _provenance(metadonnees)
    resultat = _extraire_rubriques_texte(texte) if texte.strip() else {}
    enregistrements: list[dict] = []

    for cible in rubriques:
        rubrique = normaliser_cle(cible)
        if rubrique not in RUBRIQUES_CIBLES:
            continue
        base = {**base_provenance, "rubrique": rubrique}
        info = resultat.get(rubrique) or {}
        if not info.get("trouve"):
            enregistrements.append(_echec(
                base,
                str(info.get("raison") or "titre introuvable"),
                str(info.get("titre") or ""),
                str(info.get("methode") or ""),
            ))
            continue

        try:
            debut = int(info["debut"])
            fin = int(info["fin"])
        except (KeyError, TypeError, ValueError):
            enregistrements.append(_echec(base, "bornes absentes ou invalides"))
            continue

        if not (0 <= debut < fin <= len(texte)):
            enregistrements.append(_echec(base, "bornes hors du document"))
            continue

        original = texte[debut:fin]
        if not original.strip():
            enregistrements.append(_echec(base, "passage vide"))
            continue

        ligne_debut, ligne_fin = _bornes_lignes(texte, debut, fin)
        enregistrements.append({
            **base,
            "titre": str(info.get("titre") or ""),
            "methode": str(info.get("methode") or ""),
            "trouve": True,
            "raison": "",
            "debut": debut,
            "fin": fin,
            "longueur": len(original),
            "ligne_debut": ligne_debut,
            "ligne_fin": ligne_fin,
            "texte_original": original,
        })

    fiche = {
        **base_provenance,
        "date_extraction": date_extraction or date.today().isoformat(),
        "rubriques": enregistrements,
    }
    fiche["nb_trouvees"] = sum(1 for r in enregistrements if r["trouve"])
    fiche["nb_obligatoires_trouvees"] = sum(
        1 for r in enregistrements
        if r["trouve"] and r["rubrique"] in RUBRIQUES_OBLIGATOIRES
    )
    fiche["rubriques_manquantes"] = [
        r["rubrique"] for r in enregistrements if not r["trouve"]
    ]
    return fiche


# ---------------------------------------------------------------------------
# Lecture des extractions et des annotations
# ---------------------------------------------------------------------------
def _booleen(valeur: object, defaut: bool = False) -> bool:
    if isinstance(valeur, bool):
        return valeur
    if valeur is None:
        return defaut
    cle = normaliser_cle(valeur)
    if cle in VRAI_KEYS:
        return True
    if cle in FAUX_KEYS:
        return False
    return defaut


def _jugement(valeur: object) -> bool | None:
    if valeur is None or str(valeur).strip() == "":
        return None
    cle = normaliser_cle(valeur)
    if cle in VRAI_KEYS:
        return True
    if cle in FAUX_KEYS:
        return False
    return None


def _lire_table(chemin: Path | str) -> list[dict]:
    """Lit un CSV, un JSONL ou un JSON en liste de dictionnaires."""
    p = Path(chemin)
    if not p.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {p}")
    suffixe = p.suffix.lower()
    if suffixe == ".csv":
        with p.open(encoding="utf-8-sig", newline="") as f:
            return [dict(ligne) for ligne in csv.DictReader(f)]
    if suffixe in {".jsonl", ".ndjson"}:
        lignes = []
        for num, brute in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not brute.strip():
                continue
            try:
                lignes.append(json.loads(brute))
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON invalide ligne {num} de {p} : {exc}") from exc
        return lignes
    if suffixe == ".json":
        donnees = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(donnees, list):
            return [d for d in donnees if isinstance(d, dict)]
        if isinstance(donnees, dict):
            for cle in ("annotations", "lignes", "rows", "echantillon", "documents"):
                valeur = donnees.get(cle)
                if isinstance(valeur, list):
                    return [d for d in valeur if isinstance(d, dict)]
            return [donnees]
    raise ValueError(f"Format non pris en charge : {p.suffix or '(sans extension)'}")


def _texte_annotation(ligne: Mapping[str, object]) -> str:
    for cle in ("extrait_retrouve", "texte_original", "text_original", "passage"):
        valeur = ligne.get(cle)
        if valeur is not None and str(valeur).strip():
            return str(valeur)
    return ""


def _extrait_comparable(texte: object) -> str:
    """Normalise un extrait pour la comparaison, sans préfixes de ligne."""
    return _normaliser_texte(RE_PREFIXE_LIGNE.sub(" ", str(texte or "")))


def _presence_manuelle(ligne: Mapping[str, object]) -> bool:
    """Présence attendue selon l'annotation, sans confondre « non » et « absent »."""
    for cle in ("present_manuel", "present", "attendu", "existe"):
        if cle in ligne and str(ligne.get(cle) or "").strip():
            jugement = _jugement(ligne.get(cle))
            if jugement is not None:
                return jugement
    # « absent » est explicite et prime sur un extrait laissé par erreur.
    for cle in ("conforme_manuel", "trouve"):
        if normaliser_cle(ligne.get(cle)) in ABSENT_KEYS:
            return False
    return True


def _records_depuis_document(document: Mapping[str, object]) -> list[dict]:
    """Développe une fiche document (``rubriques`` dict ou liste) en enregistrements."""
    doc_id = str(document.get("doc_id") or "")
    rubriques = document.get("rubriques")
    base = {k: v for k, v in document.items() if k != "rubriques"}
    records: list[dict] = []
    if isinstance(rubriques, Mapping):
        for rubrique, info in rubriques.items():
            if isinstance(info, Mapping):
                records.append({**base, **dict(info), "doc_id": str(info.get("doc_id") or doc_id), "rubrique": rubrique})
    elif isinstance(rubriques, list):
        for info in rubriques:
            if isinstance(info, Mapping):
                records.append({**base, **dict(info), "doc_id": str(info.get("doc_id") or doc_id)})
    elif document.get("rubrique"):
        records.append(dict(document))
    return records


def _ajouter_extraction(index: dict[tuple[str, str], dict], record: Mapping[str, object]) -> None:
    doc_id = str(record.get("doc_id") or "").strip()
    rubrique = normaliser_cle(record.get("rubrique"))
    if not doc_id or rubrique not in RUBRIQUES_CIBLES:
        return
    texte = record.get("texte_original")
    if texte is None:
        texte = record.get("passage", "")
    texte = str(texte or "")
    trouve = record.get("trouve")
    if trouve is None:
        trouve = bool(texte.strip())
    index[(doc_id, rubrique)] = {
        **dict(record),
        "doc_id": doc_id,
        "rubrique": rubrique,
        "trouve": _booleen(trouve, bool(texte.strip())),
        "texte_original": texte if _booleen(trouve, bool(texte.strip())) else "",
    }


def _indexer_extractions(extractions: object) -> dict[tuple[str, str], dict]:
    """Indexe des extractions de formats variés par ``(doc_id, rubrique)``."""
    index: dict[tuple[str, str], dict] = {}

    if extractions is None:
        return index

    if isinstance(extractions, (str, Path)):
        chemin = Path(extractions)
        if chemin.is_dir():
            records: list[dict] = []
            for fichier in sorted(chemin.glob("*.json")):
                donnees = json.loads(fichier.read_text(encoding="utf-8"))
                if isinstance(donnees, Mapping):
                    donnees = dict(donnees)
                    donnees.setdefault("doc_id", fichier.stem)
                    records.extend(_records_depuis_document(donnees))
                elif isinstance(donnees, list):
                    records.extend(d for d in donnees if isinstance(d, Mapping))
            return _indexer_extractions(records)
        return _indexer_extractions(_lire_table(chemin))

    if isinstance(extractions, (list, tuple, set)):
        for element in extractions:
            if not isinstance(element, Mapping):
                continue
            if "rubriques" in element:
                for record in _records_depuis_document(element):
                    _ajouter_extraction(index, record)
            else:
                _ajouter_extraction(index, element)
        return index

    if isinstance(extractions, Mapping):
        if "rubriques" in extractions:
            for record in _records_depuis_document(extractions):
                _ajouter_extraction(index, record)
            return index
        for cle, valeur in extractions.items():
            if isinstance(cle, tuple) and len(cle) == 2:
                record = dict(valeur) if isinstance(valeur, Mapping) else {}
                record.setdefault("doc_id", cle[0])
                record.setdefault("rubrique", cle[1])
                _ajouter_extraction(index, record)
            elif isinstance(cle, str):
                if isinstance(valeur, Mapping):
                    if "rubrique" in valeur:
                        record = dict(valeur)
                        record.setdefault("doc_id", cle)
                        _ajouter_extraction(index, record)
                    else:
                        for rubrique, info in valeur.items():
                            if isinstance(info, Mapping):
                                record = dict(info)
                                record.setdefault("doc_id", cle)
                                record.setdefault("rubrique", rubrique)
                                _ajouter_extraction(index, record)
                elif isinstance(valeur, list):
                    for info in valeur:
                        if isinstance(info, Mapping):
                            record = dict(info)
                            record.setdefault("doc_id", cle)
                            _ajouter_extraction(index, record)
        return index

    raise TypeError(f"Format d'extractions non pris en charge : {type(extractions)!r}")


# ---------------------------------------------------------------------------
# Évaluation de l'échantillon manuel
# ---------------------------------------------------------------------------
def _ratio(numerateur: int, denominateur: int) -> float | None:
    return None if denominateur == 0 else numerateur / denominateur


def _compteurs(details: Sequence[Mapping[str, object]]) -> dict:
    compteur = Counter(str(d["classification"]) for d in details)
    tp = compteur["vrai_positif"]
    fp = compteur["faux_positif"]
    fn = compteur["faux_negatif"]
    tn = compteur["vrai_negatif"]
    reference_presente = sum(1 for d in details if d["present_manuel"])
    retournees = sum(1 for d in details if d["trouve"])
    hits = sum(1 for d in details if d["hit"])
    return {
        "n": len(details),
        "n_reference_present": reference_presente,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": _ratio(tp, tp + fp),
        "rappel": _ratio(tp, tp + fn),
        "specificite": _ratio(tn, tn + fp),
        "taux_couverture": _ratio(retournees, reference_presente),
        "taux_hit": _ratio(hits, reference_presente),
        "taux_conformite": _ratio(tp, len(details)),
    }


def evaluer_echantillon_manuel(
    annotations: Iterable[Mapping[str, object]] | Path | str,
    extractions: object = None,
) -> dict:
    """Compare un échantillon vérifié à la main aux extractions.

    ``annotations`` accepte une liste de dictionnaires ou un chemin CSV/JSONL/
    JSON. Colonnes minimales : ``doc_id``, ``rubrique`` et
    ``conforme_manuel``. ``extrait_retrouve`` (ou ``texte_original``) est
    l'extrait que l'annotateur a validé. ``present_manuel`` est optionnel :
    absent, il est déduit de la présence d'un extrait ; la valeur ``absent``
    dans ``conforme_manuel``/``trouve`` marque une rubrique réellement absente.

    Classification par ligne annotée :

    - ``vrai_positif`` : rubrique attendue et retrouvée, extrait conforme ;
    - ``faux_positif`` : rubrique retrouvée mais non conforme, ou rubrique
      annoncée absente alors que le système en propose une ;
    - ``faux_negatif`` : rubrique attendue mais non retrouvée ;
    - ``vrai_negatif`` : rubrique absente et non retrouvée.

    La précision vaut ``TP/(TP+FP)``, le rappel ``TP/(TP+FN)``. Le taux de
    couverture vaut ``rubriques retournées / rubriques attendues`` ; le taux
    de hit compare, parmi les rubriques attendues, la citation extraite à
    l'extrait manuel (correspondance normalisée, sans accents ni casse).
    """
    if isinstance(annotations, (str, Path)):
        lignes = _lire_table(annotations)
    elif isinstance(annotations, Mapping):
        lignes = [dict(annotations)]
    else:
        lignes = [dict(ligne) for ligne in annotations if isinstance(ligne, Mapping)]
    index = _indexer_extractions(extractions)

    details: list[dict] = []
    for ligne in lignes:
        doc_id = str(ligne.get("doc_id") or "").strip()
        rubrique = normaliser_cle(ligne.get("rubrique"))
        if not doc_id or rubrique not in RUBRIQUES_CIBLES:
            continue

        extraction = index.get((doc_id, rubrique), {})
        present_manuel = _presence_manuelle(ligne)
        trouve = _booleen(
            extraction.get("trouve"),
            bool(str(extraction.get("texte_original") or "").strip()),
        )
        conforme = _jugement(ligne.get("conforme_manuel"))
        if conforme is None:
            conforme = _jugement(ligne.get("conforme"))

        if present_manuel and trouve:
            classification = "faux_positif" if conforme is False else "vrai_positif"
        elif trouve and not present_manuel:
            classification = "faux_positif"
        elif not trouve and present_manuel:
            classification = "faux_negatif"
        else:
            classification = "vrai_negatif"

        extrait_annote = _texte_annotation(ligne)
        extrait_systeme = str(extraction.get("texte_original") or "")
        if present_manuel and trouve and conforme is not False and extrait_annote:
            annote = _extrait_comparable(extrait_annote)
            systeme = _extrait_comparable(extrait_systeme)
            hit = bool(annote) and bool(systeme) and (
                annote in systeme or systeme in annote
            )
        elif present_manuel and trouve and conforme is not False:
            hit = True
        else:
            hit = False

        details.append({
            "doc_id": doc_id,
            "medicament": str(ligne.get("medicament") or extraction.get("medicament") or ""),
            "source": str(ligne.get("source") or extraction.get("source") or ""),
            "rubrique": rubrique,
            "present_manuel": present_manuel,
            "trouve": trouve,
            "conforme_manuel": conforme,
            "classification": classification,
            "hit": hit,
            "commentaire": str(ligne.get("commentaire") or ""),
        })

    resume = {
        "statut": "ok" if details else "aucune_annotation",
        **_compteurs(details),
    }
    par_rubrique: dict[str, dict] = {}
    for rubrique in RUBRIQUES_CIBLES:
        sous_ensemble = [d for d in details if d["rubrique"] == rubrique]
        if sous_ensemble:
            par_rubrique[rubrique] = _compteurs(sous_ensemble)
    resume["par_rubrique"] = par_rubrique
    resume["details"] = details
    return resume


# ---------------------------------------------------------------------------
# Chunks déjà produits (mode alternatif)
# ---------------------------------------------------------------------------
def extraire_depuis_chunks(chemin: Path | str, limit: int = 0) -> list[dict]:
    """Transforme des chunks existants en fiches de rubriques structurées.

    Ce mode ne ré-extrait pas le texte : il réutilise les champs ``rubrique``
    et ``texte`` déjà présents dans un JSONL de chunks. Il est utile pour un
    contrôle rapide d'un pipeline existant. ``limit`` borne le nombre de
    chunks lus (0 = tous).
    """
    documents: dict[str, dict] = {}
    with Path(chemin).open(encoding="utf-8") as f:
        for numero, ligne in enumerate(f, 1):
            if not ligne.strip():
                continue
            if limit and numero > limit:
                break
            try:
                chunk = json.loads(ligne)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON invalide ligne {numero} de {chemin} : {exc}") from exc

            rubrique = normaliser_cle(chunk.get("rubrique"))
            doc_id = str(chunk.get("doc_id") or "")
            texte = str(chunk.get("texte") or chunk.get("texte_embedding") or "")
            if rubrique not in RUBRIQUES_CIBLES or not doc_id or not texte.strip():
                continue

            fiche = documents.setdefault(doc_id, {
                **_provenance(chunk),
                "date_extraction": date.today().isoformat(),
                "rubriques": [],
            })
            record = {
                **_provenance(chunk),
                "rubrique": rubrique,
                "titre": str(chunk.get("titre") or ""),
                "methode": "chunk_existant",
                "trouve": True,
                "raison": "",
                "debut": chunk.get("debut_car"),
                "fin": chunk.get("fin_car"),
                "longueur": len(texte),
                "ligne_debut": None,
                "ligne_fin": None,
                "texte_original": texte,
                "chunk_id": str(chunk.get("chunk_id") or ""),
            }
            for i, existant in enumerate(fiche["rubriques"]):
                if existant["rubrique"] == rubrique:
                    if len(record["texte_original"]) > len(existant["texte_original"]):
                        fiche["rubriques"][i] = record
                    break
            else:
                fiche["rubriques"].append(record)

    resultat = []
    for fiche in documents.values():
        fiche["rubriques"].sort(key=lambda r: RUBRIQUES_CIBLES.index(r["rubrique"]))
        fiche["nb_trouvees"] = len(fiche["rubriques"])
        fiche["nb_obligatoires_trouvees"] = sum(
            1 for r in fiche["rubriques"] if r["rubrique"] in RUBRIQUES_OBLIGATOIRES
        )
        fiche["rubriques_manquantes"] = [
            r for r in RUBRIQUES_CIBLES
            if r not in {x["rubrique"] for x in fiche["rubriques"]}
        ]
        resultat.append(fiche)
    return resultat


# ---------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------
def _fmt(valeur: float | None) -> str:
    return "—" if valeur is None else f"{valeur:.3f}"


def _resume_corpus(documents: Sequence[Mapping[str, object]]) -> dict:
    par_rubrique = Counter()
    documents_complets = 0
    for document in documents:
        trouvees = {
            str(r["rubrique"]): bool(r.get("trouve"))
            for r in document.get("rubriques", [])  # type: ignore[union-attr]
        }
        for rubrique in RUBRIQUES_CIBLES:
            if trouvees.get(rubrique):
                par_rubrique[rubrique] += 1
        if all(trouvees.get(r) for r in RUBRIQUES_OBLIGATOIRES):
            documents_complets += 1
    return {
        "documents": len(documents),
        "par_rubrique": dict(par_rubrique),
        "documents_complets": documents_complets,
    }


def ecrire_rapport(
    chemin: Path | str,
    documents: Sequence[Mapping[str, object]],
    evaluation: Mapping[str, object] | None = None,
    *,
    echantillon: str | Path | None = None,
    sortie: str | Path | None = None,
) -> Path:
    """Écrit le rapport Markdown de suivi de l'extraction F2."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    resume = _resume_corpus(documents)
    today = date.today().isoformat()

    lignes: list[str] = [
        "# Évaluation de l'extraction des rubriques — vérification manuelle",
        "",
        f"**Date :** {today}  ",
        f"**Documents traités :** {resume['documents']}  ",
        f"**Sortie structurée :** `{sortie or 'data/processed/rubriques_extraites.jsonl'}`  ",
        f"**Échantillon manuel :** `{echantillon or 'non fourni'}`  ",
        "",
        "> Ce rapport mesure la qualité de l'extraction, pas la vérité clinique.",
        "> Il ne remplace ni une validation pharmaceutique ni une revue médicale.",
        "",
        "## 1. Corpus extrait",
        "",
        "| Rubrique | Documents où elle est trouvée |",
        "|---|---:|",
    ]
    for rubrique in RUBRIQUES_CIBLES:
        lignes.append(f"| `{rubrique}` | {resume['par_rubrique'].get(rubrique, 0)} |")
    lignes.extend([
        "",
        f"Documents avec les quatre rubriques obligatoires : "
        f"**{resume['documents_complets']} / {resume['documents']}**.",
        "",
        "## 2. Échantillon manuel",
        "",
        "L'échantillon cible jusqu'à 20 notices/RCP stratifiés par source "
        "(ANSM, AFMPS, ANPP, DailyMed), un document par DCI si possible.",
        "La vérité de référence est saisie dans "
        "`data/annotations/echantillon_rubriques_manuel.csv`.",
        "",
        "### 2.1 Colonnes du fichier d'annotation",
        "",
        "| Colonne | Contenu attendu |",
        "|---|---|",
        "| `doc_id` | Identifiant du document, identique à `textes_index.csv`. |",
        "| `medicament` | DCI ou nom du médicament. |",
        "| `source` | Source de collecte (`ansm_notice`, `anpp`, `dailymed`, etc.). |",
        "| `rubrique` | `indications`, `contre_indications`, `posologie`, `interactions` ou `effets_indesirables`. |",
        "| `extrait_retrouve` | Extrait source exact validé par l'annotateur (laisser vide si absent). |",
        "| `conforme_manuel` | `oui`, `non`, ou `absent` (rubrique réellement absente). |",
        "| `commentaire` | Remarque libre, désaccord, ambiguïté de titre. |",
        "",
        "### 2.2 Règles d'annotation",
        "",
        "1. Le début d'une rubrique est la ligne du **titre**, pas la phrase suivante.",
        "2. La fin est la ligne juste avant le titre suivant.",
        "3. Ignorer le sommaire quand les mêmes titres sont répétés.",
        "4. **Ne pas deviner** : si la rubrique est absente, écrire `absent`.",
        "5. Ne recopier que le texte réellement présent dans le document.",
        "",
        "## 3. Métriques",
        "",
        "| Métrique | Valeur | Définition |",
        "|---|---:|---|",
    ])

    if evaluation and evaluation.get("statut") == "ok":
        lignes.extend([
            f"| Précision | {_fmt(evaluation.get('precision'))} | TP / (TP + FP) |",
            f"| Rappel | {_fmt(evaluation.get('rappel'))} | TP / (TP + FN) |",
            f"| Spécificité | {_fmt(evaluation.get('specificite'))} | TN / (TN + FP) |",
            f"| Taux de couverture | {_fmt(evaluation.get('taux_couverture'))} | Rubriques retournées / attendues |",
            f"| Taux de hit | {_fmt(evaluation.get('taux_hit'))} | Extraits conformes / rubriques attendues |",
            f"| Taux de conformité | {_fmt(evaluation.get('taux_conformite'))} | TP / lignes annotées |",
            "",
            f"Lignes annotées : **{evaluation.get('n')}** — "
            f"TP={evaluation.get('tp')}, FP={evaluation.get('fp')}, "
            f"FN={evaluation.get('fn')}, TN={evaluation.get('tn')}.",
        ])
    else:
        lignes.extend([
            "| Précision | — | TP / (TP + FP) |",
            "| Rappel | — | TP / (TP + FN) |",
            "| Spécificité | — | TN / (TN + FP) |",
            "| Taux de couverture | — | Rubriques retournées / attendues |",
            "| Taux de hit | — | Extraits conformes / rubriques attendues |",
            "| Taux de conformité | — | TP / lignes annotées |",
            "",
            "**Aucune métrique chiffrée n'est publiée** tant que l'échantillon "
            "manuel n'est pas rempli et fourni via `--echantillon`.",
        ])

    lignes.extend([
        "",
        "## 4. Résultats par rubrique",
        "",
        "| Rubrique | Annotés | TP | FP | FN | TN | Précision | Rappel | Couverture | Taux de hit |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    par_rubrique = (evaluation or {}).get("par_rubrique", {}) if evaluation else {}
    for rubrique in RUBRIQUES_CIBLES:
        stats = par_rubrique.get(rubrique)
        if stats:
            lignes.append(
                f"| `{rubrique}` | {stats['n']} | {stats['tp']} | {stats['fp']} | "
                f"{stats['fn']} | {stats['tn']} | {_fmt(stats['precision'])} | "
                f"{_fmt(stats['rappel'])} | {_fmt(stats['taux_couverture'])} | "
                f"{_fmt(stats['taux_hit'])} |"
            )
        else:
            lignes.append(f"| `{rubrique}` | — | — | — | — | — | — | — | — | — |")

    if evaluation and evaluation.get("details"):
        lignes.extend([
            "",
            "## 5. Détail des lignes évaluées",
            "",
            "| doc_id | rubrique | Présence manuelle | Trouvé | Conforme | Classe | Hit |",
            "|---|---|:---:|:---:|:---:|---|---:|",
        ])
        for detail in list(evaluation["details"])[:40]:
            lignes.append(
                f"| `{detail['doc_id']}` | `{detail['rubrique']}` | "
                f"{'oui' if detail['present_manuel'] else 'non'} | "
                f"{'oui' if detail['trouve'] else 'non'} | "
                f"{_fmt_judgement(detail.get('conforme_manuel'))} | "
                f"`{detail['classification']}` | "
                f"{'oui' if detail['hit'] else 'non'} |"
            )
        if len(evaluation["details"]) > 40:
            lignes.append("")
            lignes.append("_Seules les 40 premières lignes sont affichées._")
    else:
        lignes.extend([
            "",
            "## 5. Détail des lignes évaluées",
            "",
            "Aucune ligne détaillée : l'échantillon manuel n'a pas été fourni "
            "ou ne contient aucune ligne exploitable.",
        ])

    lignes.extend([
        "",
        "## 6. Reproduction",
        "",
        "```powershell",
        ".venv\\Scripts\\python.exe -m src.extraction.extraction_rubriques "
        "--index data/processed/textes_index.csv --limit 20 "
        "--echantillon data/annotations/echantillon_rubriques_manuel.csv "
        "--sortie data/processed/rubriques_extraites.jsonl "
        "--rapport reports/evaluation_rubriques.md",
        "```",
        "",
        "## 7. Limites",
        "",
        "- L'extraction est déterministe et fondée sur des titres : un document "
        "sans titre identifiable produit `trouve=False`, jamais un texte inventé.",
        "- Les résultats ci-dessus ne constituent pas une garantie clinique.",
        "- Un `taux de hit` élevé ne prouve pas que le passage couvre tout le "
        "contenu réglementaire de la rubrique ; la revue manuelle reste requise.",
        "",
        "---",
        "",
        "## ملخص عربي",
        "",
        "هذا التقرير يوثّق استخراج أقسام النشرة (الدواعي، موانع الاستعمال، "
        "الجرعة، التفاعلات، والآثار الجانبية عند وجودها) ويقارنها بعيّنة "
        "يدوية. لا يُنشر أي رقم قبل تعبئة العيّنة، ولا يُعدّ هذا التقرير "
        "ضمانة سريرية.",
        "",
    ])

    chemin.write_text("\n".join(lignes), encoding="utf-8")
    return chemin


def _fmt_judgement(valeur: object) -> str:
    if valeur is True:
        return "oui"
    if valeur is False:
        return "non"
    return "—"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _lire_index(chemin: Path | str) -> list[dict]:
    with Path(chemin).open(encoding="utf-8-sig", newline="") as f:
        return [dict(ligne) for ligne in csv.DictReader(f)]


def _paires_depuis_index(chemin: Path | str, limit: int = 0) -> list[tuple[Path, dict]]:
    lignes = _lire_index(chemin)
    if limit:
        lignes = lignes[:limit]
    paires: list[tuple[Path, dict]] = []
    for ligne in lignes:
        chemin_texte = str(ligne.get("chemin_texte") or "")
        if not chemin_texte:
            continue
        texte = Path(chemin_texte)
        if not texte.is_absolute():
            texte = ROOT / texte
        if not texte.is_file():
            print(f"Attention : texte manquant, ignoré : {texte}", file=sys.stderr)
            continue
        paires.append((texte, ligne))
    return paires


def _paires_depuis_dossier(
    dossier: Path | str,
    *,
    index: Path | str | None = None,
    limit: int = 0,
) -> list[tuple[Path, dict]]:
    metadonnees: dict[str, dict] = {}
    if index and Path(index).is_file():
        metadonnees = {str(l.get("doc_id")): l for l in _lire_index(index)}
    fichiers = sorted(Path(dossier).glob("*.txt"))
    if limit:
        fichiers = fichiers[:limit]
    paires: list[tuple[Path, dict]] = []
    for fichier in fichiers:
        meta = dict(metadonnees.get(fichier.stem, {}))
        meta.setdefault("doc_id", fichier.stem)
        paires.append((fichier, meta))
    return paires


def _ecrire_jsonl(chemin: Path | str, documents: Sequence[Mapping[str, object]]) -> Path:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="\n") as f:
        for document in documents:
            f.write(json.dumps(document, ensure_ascii=False) + "\n")
    return chemin


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Extrait les rubriques des notices/RCP et évalue un échantillon manuel."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--texte", help="Fichier texte unique à traiter.")
    source.add_argument("--textes", help="Dossier de fichiers .txt à traiter.")
    source.add_argument("--chunks", help="JSONL de chunks existants à convertir.")
    parser.add_argument(
        "--index",
        default=str(ROOT / "data" / "processed" / "textes_index.csv"),
        help="Index des textes (doc_id, chemin_texte, provenance).",
    )
    parser.add_argument("--limit", type=int, default=0, help="Nombre maximum de documents/chunks.")
    parser.add_argument("--doc-id", default="", help="doc_id pour --texte.")
    parser.add_argument("--medicament", default="", help="Médicament pour --texte.")
    parser.add_argument(
        "--source", "--source-doc", dest="source_doc", default="",
        help="Source pour --texte.",
    )
    parser.add_argument("--autorite", default="", help="Autorité pour --texte.")
    parser.add_argument("--date-collecte", default="", help="Date de collecte pour --texte.")
    parser.add_argument(
        "--sortie",
        default=str(ROOT / "data" / "processed" / "rubriques_extraites.jsonl"),
        help="Fichier JSONL de sortie.",
    )
    parser.add_argument(
        "--echantillon",
        default="",
        help="CSV/JSON de vérification manuelle (facultatif).",
    )
    parser.add_argument(
        "--rapport",
        default=str(ROOT / "reports" / "evaluation_rubriques.md"),
        help="Rapport Markdown de sortie.",
    )
    args = parser.parse_args(argv)

    documents: list[dict] = []
    if args.chunks:
        documents = extraire_depuis_chunks(args.chunks, limit=args.limit)
    else:
        if args.texte:
            paires = [(Path(args.texte), {
                "doc_id": args.doc_id or Path(args.texte).stem,
                "medicament": args.medicament,
                "source": args.source_doc,
                "autorite": args.autorite,
                "date_collecte": args.date_collecte,
            })]
        elif args.textes:
            paires = _paires_depuis_dossier(
                args.textes, index=args.index, limit=args.limit
            )
        else:
            index = Path(args.index)
            if index.is_file():
                paires = _paires_depuis_index(index, limit=args.limit)
            else:
                par_defaut = ROOT / "data" / "processed" / "textes"
                if not par_defaut.is_dir():
                    parser.error(
                        "Aucune source trouvée : fournir --texte, --textes, --chunks "
                        "ou un --index valide."
                    )
                paires = _paires_depuis_dossier(par_defaut, index=index, limit=args.limit)

        for chemin_texte, meta in paires:
            texte = chemin_texte.read_text(encoding="utf-8")
            documents.append(extraire_rubriques_document(texte, meta))

    if not documents:
        parser.error("Aucun document traité.")

    sortie = _ecrire_jsonl(args.sortie, documents)

    evaluation = None
    if args.echantillon:
        if Path(args.echantillon).is_file():
            evaluation = evaluer_echantillon_manuel(args.echantillon, documents)
        else:
            print(
                f"Attention : échantillon introuvable, rapport sans métriques : "
                f"{args.echantillon}",
                file=sys.stderr,
            )

    rapport = ecrire_rapport(
        args.rapport,
        documents,
        evaluation,
        echantillon=args.echantillon or None,
        sortie=sortie,
    )

    print(f"Documents traités : {len(documents)}")
    print(f"Sortie : {sortie}")
    print(f"Rapport : {rapport}")
    if evaluation:
        print(
            "Échantillon : "
            f"n={evaluation['n']} precision={_fmt(evaluation['precision'])} "
            f"rappel={_fmt(evaluation['rappel'])} hit={_fmt(evaluation['taux_hit'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
