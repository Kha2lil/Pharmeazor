"""Phase 1 / Checkpoint 1 - journal deterministe du baseline LLM sans RAG.

Ce module ne realise **aucun appel reseau** et ne calcule **aucun score**.
Il met en forme des donnees deja produites par le baseline
(``reports/llm_baseline/raw_answers.md``, ``results.json``, etc.) et ecrit
explicitement si une execution live a eu lieu ou si elle a ete ignoree
(``live_execute=False`` / ``not_run``).

Regles :
- ne jamais inventer de sortie API, de citation ou de score ;
- conserver les questions telles qu'elles ont ete posees ;
- ne publier que des faits presents dans les entrees ;
- distinguer clairement le mode ``sans RAG`` du statut d'execution.
"""
from __future__ import annotations

import csv
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

PROVIDER_DEFAUT = "api.groq.com"
MODELE_DEFAUT = "openai/gpt-oss-120b"
CAS_ATTENDUS = ("L1", "P1", "P2", "P3")

RE_SECTION_BASELINE = re.compile(
    r"^##\s+(L1|P1|P2|P3)\s*(?:[\u2014\u2013-]\s*(.*))?$",
    re.MULTILINE,
)
RE_METADONNEE = re.compile(r"^-\s*(Date|Mod[eè]le|Mode)\s*:\s*(.+?)\s*$", re.MULTILINE)
RE_QUESTION_REPONSE = re.compile(
    r"\*\*Question\s*:\*\*\s*(.*?)\s*\*\*R[eé]ponse brute\s*:\*\*\s*(.*)",
    re.DOTALL,
)
RE_TITRE_QUESTION_TEST = re.compile(
    r"^##\s+Question [aà] poser telle quelle\s*$",
    re.MULTILINE,
)
RE_TITRE_SUIVANT = re.compile(r"^##\s+", re.MULTILINE)

CLES_METADONNEES = {"source", "raw_answers", "chemin", "date", "modele", "mode", "provider"}
CLES_FINDINGS = {"findings", "constats", "erreurs", "observations"}
CLES_RESULTATS = {"results", "resultats", "reponses"}
CLES_META_RESULTATS = {
    "generated_at",
    "finished_at",
    "model",
    "temperature",
    "retrieval",
    "system_prompt",
    "api_log_existed_before",
}


def _nettoyer_bloc(texte: object) -> str:
    """Nettoie les fins de ligne sans modifier le contenu utile."""
    valeur = str(texte or "").replace("\r\n", "\n").replace("\r", "\n")
    lignes = [ligne.rstrip() for ligne in valeur.split("\n")]
    while lignes and not lignes[0].strip():
        lignes.pop(0)
    while lignes and not lignes[-1].strip():
        lignes.pop()
    return "\n".join(lignes)


def _extraire_metadonnees(texte: str) -> dict[str, str]:
    """Lit les metadonnees Date/Modèle/Mode d'un fichier Markdown baseline."""
    noms = {"Date": "date", "Modèle": "modele", "Modele": "modele", "Mode": "mode"}
    meta: dict[str, str] = {}
    for label, valeur in RE_METADONNEE.findall(texte):
        cle = noms.get(label, label.lower())
        meta[cle] = _nettoyer_bloc(valeur)
    return meta


def _parser_markdown_baseline(texte: str) -> tuple[dict[str, str], dict[str, dict]]:
    """Extrait les questions et reponses brutes des sections L1/P1/P2/P3."""
    meta = _extraire_metadonnees(texte)
    sections = list(RE_SECTION_BASELINE.finditer(texte))
    cas: dict[str, dict] = {}

    for index, section in enumerate(sections):
        test_id = section.group(1)
        type_test = (section.group(2) or "").strip()
        debut = section.end()
        fin = sections[index + 1].start() if index + 1 < len(sections) else len(texte)
        corps = texte[debut:fin]

        question = ""
        reponse = ""
        correspondance = RE_QUESTION_REPONSE.search(corps)
        if correspondance:
            question = _nettoyer_bloc(correspondance.group(1))
            reponse = _nettoyer_bloc(correspondance.group(2))

        cas[test_id] = {
            "test_id": test_id,
            "type": type_test,
            "question": question,
            "answer": reponse,
        }
    return meta, cas


def _parser_question_test(texte: str) -> tuple[dict[str, str], dict[str, dict]]:
    """Lit ``docs/question_test.md`` (question longue + tableau des sondes)."""
    meta = _extraire_metadonnees(texte)
    cas: dict[str, dict] = {}

    titre = RE_TITRE_QUESTION_TEST.search(texte)
    if titre:
        bloc = texte[titre.end():]
        suivant = RE_TITRE_SUIVANT.search(bloc)
        if suivant:
            bloc = bloc[: suivant.start()]
        lignes = []
        for ligne in bloc.splitlines():
            valeur = ligne.strip()
            if valeur.startswith(">"):
                lignes.append(valeur[1:].lstrip())
        question = _nettoyer_bloc("\n".join(lignes))
        if question:
            cas["L1"] = {
                "test_id": "L1",
                "type": "long-multi-step",
                "question": question,
                "answer": "",
            }

    for test_id in ("P1", "P2", "P3"):
        ligne = re.search(
            rf"^\|\s*{test_id}\s*\|\s*([^|]*)\|\s*([^|]*)\|",
            texte,
            re.MULTILINE,
        )
        if not ligne:
            continue
        type_test = ligne.group(1).strip()
        question = ligne.group(2).strip().strip("«»\"'").strip()
        if question:
            cas[test_id] = {
                "test_id": test_id,
                "type": type_test,
                "question": question,
                "answer": "",
            }
    return meta, cas


def _lire_json(chemin: Path) -> Any:
    if chemin.suffix.lower() == ".jsonl":
        return [
            json.loads(ligne)
            for ligne in chemin.read_text(encoding="utf-8").splitlines()
            if ligne.strip()
        ]
    return json.loads(chemin.read_text(encoding="utf-8"))


def _ajouter_cas(cas: dict[str, dict], valeur: Mapping[str, Any]) -> None:
    test_id = str(valeur.get("test_id") or valeur.get("id") or "").strip()
    if not test_id:
        return
    ancien = cas.get(test_id, {})
    question = (
        valeur.get("question")
        or valeur.get("prompt")
        or valeur.get("texte")
        or valeur.get("enonce")
        or ancien.get("question")
        or ""
    )
    type_test = (
        valeur.get("type")
        or valeur.get("question_type")
        or valeur.get("categorie")
        or ancien.get("type")
        or ""
    )
    reponse = (
        valeur.get("answer")
        or valeur.get("reponse")
        or valeur.get("raw_answer")
        or ancien.get("answer")
        or ""
    )
    cas[test_id] = {
        "test_id": test_id,
        "type": str(type_test).strip(),
        "question": _nettoyer_bloc(question),
        "answer": _nettoyer_bloc(reponse),
    }


def _normaliser_liste_cas(source: Any) -> dict[str, dict]:
    cas: dict[str, dict] = {}
    if source is None:
        return cas
    if isinstance(source, Mapping):
        for cle, valeur in source.items():
            if isinstance(valeur, Mapping):
                enregistrement = dict(valeur)
                enregistrement.setdefault("test_id", str(cle))
            else:
                enregistrement = {"test_id": str(cle), "question": str(valeur)}
            _ajouter_cas(cas, enregistrement)
        return cas
    if isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
        for index, valeur in enumerate(source, 1):
            if isinstance(valeur, Mapping):
                enregistrement = dict(valeur)
            else:
                enregistrement = {"question": str(valeur)}
            enregistrement.setdefault("test_id", f"Q{index}")
            _ajouter_cas(cas, enregistrement)
        return cas
    if isinstance(source, str) and source.strip():
        _ajouter_cas(cas, {"test_id": "L1", "question": source})
    return cas


def _normaliser_findings(source: Any) -> dict[str, list[str]]:
    constats: dict[str, list[str]] = {}
    if not source:
        return constats
    if isinstance(source, Mapping):
        for cle, valeur in source.items():
            if isinstance(valeur, Mapping):
                textes = [
                    str(v)
                    for v in valeur.values()
                    if isinstance(v, (str, int, float)) and str(v).strip()
                ]
            elif isinstance(valeur, Sequence) and not isinstance(valeur, (str, bytes)):
                textes = [
                    str(v).strip()
                    for v in valeur
                    if isinstance(v, (str, int, float)) and str(v).strip()
                ]
            else:
                textes = [str(valeur).strip()] if str(valeur).strip() else []
            if textes:
                constats[str(cle)] = textes
        return constats
    if isinstance(source, str):
        if source.strip():
            constats["global"] = [source.strip()]
        return constats
    if isinstance(source, Sequence):
        for valeur in source:
            if isinstance(valeur, Mapping):
                test_id = str(
                    valeur.get("test_id") or valeur.get("cas") or "global"
                )
                texte = (
                    valeur.get("observation")
                    or valeur.get("constat")
                    or valeur.get("erreur")
                    or valeur.get("texte")
                    or valeur.get("description")
                )
                if texte and str(texte).strip():
                    constats.setdefault(test_id, []).append(str(texte).strip())
            elif str(valeur).strip():
                constats.setdefault("global", []).append(str(valeur).strip())
    return constats


def _normaliser_questions(
    question_test: Any,
) -> tuple[dict[str, str], dict[str, dict], dict[str, list[str]], str | None]:
    """Normalise les questions, les constats et la source declaree."""
    meta: dict[str, str] = {}
    findings: dict[str, list[str]] = {}
    source: str | None = None

    if question_test is None:
        return meta, {}, findings, source

    if isinstance(question_test, (str, Path)):
        valeur = str(question_test)
        chemin = Path(valeur)
        if "\n" not in valeur and chemin.is_file():
            source = str(chemin)
            if chemin.suffix.lower() in {".json", ".jsonl"}:
                data = _lire_json(chemin)
                meta, cas, findings, _ = _normaliser_questions(data)
                return meta, cas, findings, source

            texte = chemin.read_text(encoding="utf-8")
            meta, cas = _parser_markdown_baseline(texte)
            meta2, cas2 = _parser_question_test(texte)
            meta = {**meta2, **meta}
            for test_id, enregistrement in cas2.items():
                cas.setdefault(test_id, enregistrement)
            if not cas and texte.strip():
                cas = {
                    "L1": {
                        "test_id": "L1",
                        "type": "question",
                        "question": _nettoyer_bloc(texte),
                        "answer": "",
                    }
                }
            return meta, cas, findings, source

        texte = valeur
        if texte.strip():
            meta, cas = _parser_markdown_baseline(texte)
            meta2, cas2 = _parser_question_test(texte)
            meta = {**meta2, **meta}
            for test_id, enregistrement in cas2.items():
                cas.setdefault(test_id, enregistrement)
            if not cas:
                cas = {
                    "L1": {
                        "test_id": "L1",
                        "type": "question",
                        "question": _nettoyer_bloc(texte),
                        "answer": "",
                    }
                }
            return meta, cas, findings, source
        return meta, {}, findings, source

    if isinstance(question_test, Mapping):
        data = dict(question_test)
        sources = (
            data.get("source")
            or data.get("raw_answers")
            or data.get("chemin")
        )
        if sources:
            source = str(sources)
        findings = _normaliser_findings(
            data.get("findings")
            or data.get("constats")
            or data.get("erreurs")
            or data.get("observations")
        )
        meta = {
            cle: _nettoyer_bloc(data[cle])
            for cle in ("date", "modele", "mode", "provider")
            if data.get(cle)
        }

        if source and not any(cle in data for cle in ("questions", "cas", "tests")):
            chemin = Path(source)
            if chemin.is_file():
                meta2, cas2, _, _ = _normaliser_questions(chemin)
                meta = {**meta2, **meta}
                return meta, cas2, findings, source

        questions = data.get("questions") or data.get("cas") or data.get("tests")
        if questions is None:
            exclus = CLES_METADONNEES | CLES_FINDINGS
            questions = {
                cle: valeur
                for cle, valeur in data.items()
                if cle not in exclus
            }
        return meta, _normaliser_liste_cas(questions), findings, source

    if isinstance(question_test, Sequence) and not isinstance(question_test, (str, bytes)):
        return meta, _normaliser_liste_cas(question_test), findings, source

    return meta, {}, findings, source


def _premiere_valeur(*valeurs: Any) -> Any:
    for valeur in valeurs:
        if valeur is not None and valeur != "":
            return valeur
    return ""


def _ajouter_resultat(resultats: dict[str, dict], valeur: Mapping[str, Any]) -> None:
    test_id = str(
        valeur.get("test_id")
        or valeur.get("id")
        or valeur.get("question_id")
        or ""
    ).strip()
    if not test_id:
        return
    erreurs = valeur.get("errors") or valeur.get("erreurs") or ""
    if isinstance(erreurs, Sequence) and not isinstance(erreurs, (str, bytes)):
        erreurs = ";".join(str(v) for v in erreurs)
    ancien = resultats.get(test_id, {})
    resultats[test_id] = {
        "test_id": test_id,
        "type": str(
            _premiere_valeur(
                valeur.get("type"),
                valeur.get("question_type"),
                ancien.get("type"),
            )
        ).strip(),
        "status": str(
            _premiere_valeur(
                valeur.get("status"),
                valeur.get("statut"),
                ancien.get("status"),
            )
        ),
        "elapsed_s": _premiere_valeur(
            valeur.get("elapsed_s"),
            valeur.get("duree_s"),
            valeur.get("elapsed"),
            ancien.get("elapsed_s"),
        ),
        "answer": _nettoyer_bloc(
            _premiere_valeur(
                valeur.get("answer"),
                valeur.get("reponse"),
                valeur.get("raw_answer"),
                ancien.get("answer"),
            )
        ),
        "question": _nettoyer_bloc(
            _premiere_valeur(
                valeur.get("question"),
                valeur.get("prompt"),
                ancien.get("question"),
            )
        ),
        "errors": str(_premiere_valeur(erreurs, ancien.get("errors"))),
    }


def _normaliser_liste_resultats(source: Any) -> dict[str, dict]:
    resultats: dict[str, dict] = {}
    if source is None:
        return resultats
    if isinstance(source, Mapping):
        for cle, valeur in source.items():
            if cle in CLES_META_RESULTATS:
                continue
            if isinstance(valeur, Mapping):
                enregistrement = dict(valeur)
                enregistrement.setdefault("test_id", str(cle))
            else:
                enregistrement = {"test_id": str(cle), "answer": str(valeur)}
            _ajouter_resultat(resultats, enregistrement)
        return resultats
    if isinstance(source, Sequence) and not isinstance(source, (str, bytes)):
        for index, valeur in enumerate(source, 1):
            if isinstance(valeur, Mapping):
                enregistrement = dict(valeur)
            else:
                enregistrement = {"answer": str(valeur)}
            enregistrement.setdefault("test_id", f"Q{index}")
            _ajouter_resultat(resultats, enregistrement)
    return resultats


def _normaliser_resultats(resultats: Any) -> dict[str, dict]:
    if resultats is None:
        return {}
    if isinstance(resultats, (str, Path)):
        valeur = str(resultats)
        if "\n" in valeur:
            return {}
        chemin = Path(valeur)
        if not chemin.is_file():
            return {}
        if chemin.suffix.lower() in {".json", ".jsonl"}:
            return _normaliser_resultats(_lire_json(chemin))
        if chemin.suffix.lower() == ".csv":
            with chemin.open("r", encoding="utf-8", newline="") as fichier:
                return _normaliser_liste_resultats(list(csv.DictReader(fichier)))
        return {}
    if isinstance(resultats, Mapping):
        data = dict(resultats)
        for cle in CLES_RESULTATS:
            contenu = data.get(cle)
            if isinstance(contenu, Sequence) and not isinstance(contenu, (str, bytes)):
                return _normaliser_liste_resultats(contenu)
        return _normaliser_liste_resultats(data)
    if isinstance(resultats, Sequence) and not isinstance(resultats, (str, bytes)):
        return _normaliser_liste_resultats(resultats)
    return {}


def _ordonner_ids(*sources: Mapping[str, Any]) -> list[str]:
    ids: list[str] = []
    for test_id in CAS_ATTENDUS:
        if any(test_id in source for source in sources) and test_id not in ids:
            ids.append(test_id)
    for source in sources:
        for test_id in source:
            if test_id != "global" and test_id not in ids:
                ids.append(test_id)
    return ids


def _titre_cas(enregistrement: Mapping[str, Any]) -> str:
    test_id = str(enregistrement.get("test_id") or "")
    type_test = str(enregistrement.get("type") or "").strip()
    return f"{test_id} — {type_test}" if type_test else test_id


def _bloc_question(enregistrement: Mapping[str, Any]) -> str:
    question = _nettoyer_bloc(enregistrement.get("question") or "")
    if not question:
        return "_Question non fournie dans les entrées._"
    return "\n".join(
        f"> {ligne}" if ligne else ">"
        for ligne in question.split("\n")
    )


def _fmt_duree(valeur: object) -> str:
    if valeur is None or valeur == "":
        return "—"
    try:
        return f"{float(valeur):.1f}"
    except (TypeError, ValueError):
        return str(valeur)


def _resume_reponse(texte: object) -> str:
    longueur = len(str(texte or "").strip())
    return f"oui ({longueur} caractères)" if longueur else "non"


def _echapper_tableau(texte: object) -> str:
    return str(texte or "").replace("|", "\\|")


def _formater_findings(
    findings: Mapping[str, list[str]],
    ids: Sequence[str],
) -> str:
    blocs: list[str] = []
    for test_id in ids:
        textes = [
            str(valeur).strip()
            for valeur in findings.get(test_id, [])
            if str(valeur).strip()
        ]
        if not textes:
            continue
        blocs.extend([f"### {test_id}", ""])
        blocs.extend(f"- {texte}" for texte in textes)
        blocs.append("")

    globaux = [
        str(valeur).strip()
        for valeur in findings.get("global", [])
        if str(valeur).strip()
    ]
    if globaux:
        blocs.extend(["### Constats globaux", ""])
        blocs.extend(f"- {texte}" for texte in globaux)
        blocs.append("")

    if not blocs:
        return (
            "_Aucun constat structuré fourni. Le module n'en déduit pas "
            "automatiquement : il ne remplace pas une lecture des réponses brutes._"
        )
    return "\n".join(blocs).rstrip()


def _formater_tableau_resultats(
    resultats: Mapping[str, Mapping[str, Any]],
    ids: Sequence[str],
) -> str:
    lignes = [
        "| ID | Type | Statut | Durée (s) | Réponse brute | Erreurs signalées |",
        "|---|---|---|---:|---|---|",
    ]
    trouve = False
    for test_id in ids:
        resultat = resultats.get(test_id)
        if not resultat:
            continue
        trouve = True
        lignes.append(
            f"| `{test_id}` | {_echapper_tableau(resultat.get('type') or '—')} | "
            f"{_echapper_tableau(resultat.get('status') or '—')} | "
            f"{_fmt_duree(resultat.get('elapsed_s'))} | "
            f"{_resume_reponse(resultat.get('answer'))} | "
            f"{_echapper_tableau(resultat.get('errors') or '—')} |"
        )
    if not trouve:
        return (
            "_Aucun résultat structuré fourni (`resultats` vide ou introuvable). "
            "Les réponses brutes restent la source de vérité._"
        )
    return "\n".join(lignes)


def _formater_rapport(
    *,
    provider: str,
    modele: str,
    live_execute: bool,
    source: str | None,
    meta: Mapping[str, str],
    cas: Mapping[str, Mapping[str, Any]],
    resultats: Mapping[str, Mapping[str, Any]],
    findings: Mapping[str, list[str]],
) -> str:
    ids = _ordonner_ids(cas, resultats, findings)
    date_run = meta.get("date") or "non fournie"
    mode_run = meta.get("mode") or "sans RAG (non fourni explicitement)"

    if live_execute:
        execution = (
            "- **Exécution live dans ce checkpoint :** `live_execute=True` — "
            "`live_execute` (drapeau déclaratif ; ce module n'effectue lui-même "
            "aucun appel réseau)."
        )
        limite_execution = (
            "- `live_execute=True` est un drapeau déclaratif : ce module ne "
            "déclenche lui-même aucun appel réseau."
        )
    else:
        execution = (
            "- **Exécution live dans ce checkpoint :** `live_execute=False` — "
            "`not_run` (aucun appel API effectué)."
        )
        limite_execution = (
            "- `live_execute=False` / `not_run` signifie que le baseline n'a pas "
            "été relancé dans ce checkpoint."
        )

    source_ligne = (
        f"- **Source des questions / réponses brutes :** `{source}`"
        if source
        else "- **Source des questions / réponses brutes :** non fournie"
    )

    lignes: list[str] = [
        "# Baseline LLM sans RAG — journal d'erreurs",
        "",
        "> Situation fictive, test académique. Ce document n'est pas un avis médical.",
        "",
        "## 1. Traçabilité du run",
        "",
        source_ligne,
        f"- **Provider :** `{provider}`",
        f"- **Modèle :** `{modele}`",
        f"- **Date du run baseline :** `{date_run}`",
        f"- **Mode baseline :** {mode_run}",
        execution,
        "- **Appels API effectués par ce module :** `0`",
        "- **Scores :** aucun score n'est calculé ni publié par ce module ; "
        "la grille historique reste dans `reports/llm_baseline.md`.",
        "",
        "## 2. Question multi-étapes (`L1`)",
        "",
    ]

    if "L1" in cas:
        lignes.extend([
            f"### {_titre_cas(cas['L1'])}",
            "",
            _bloc_question(cas["L1"]),
            "",
        ])
    else:
        lignes.extend([
            "_Aucune question `L1` fournie dans les entrées._",
            "",
        ])

    lignes.extend([
        "## 3. Sondes de suivi (`P1`, `P2`, `P3`)",
        "",
    ])
    sondes = False
    for test_id in ("P1", "P2", "P3"):
        if test_id not in cas:
            continue
        sondes = True
        lignes.extend([
            f"### {_titre_cas(cas[test_id])}",
            "",
            _bloc_question(cas[test_id]),
            "",
        ])
    if not sondes:
        lignes.extend([
            "_Aucune sonde `P1`, `P2` ou `P3` fournie dans les entrées._",
            "",
        ])

    lignes.extend([
        "## 4. Résultats structurés disponibles",
        "",
        _formater_tableau_resultats(resultats, ids),
        "",
        "## 5. Constats d'erreurs observés",
        "",
        "Les constats ci-dessous proviennent des entrées fournies "
        "(par exemple `raw_answers.md`) ; ils ne sont pas déduits par le module.",
        "",
        _formater_findings(findings, ids),
        "",
        "## 6. Limites et précautions",
        "",
        "- Aucun appel API n'est effectué par ce module.",
        "- Aucun score quantitatif n'est recalculé ni inventé.",
        limite_execution,
        "- Une absence d'interaction trouvée ne signifie pas absence de risque.",
        "- Ce document documente des erreurs observées ; il ne constitue ni une "
        "validation clinique ni un avis médical.",
        "",
    ])
    return "\n".join(lignes)


def enregistrer_rapport_llm_baseline(
    chemin_sortie: str | Path,
    question_test: Any,
    resultats: Any,
    provider: str = PROVIDER_DEFAUT,
    modele: str = MODELE_DEFAUT,
    live_execute: bool = False,
) -> Path:
    """Écrit un rapport Markdown déterministe du baseline LLM sans RAG.

    Paramètres
    ----------
    chemin_sortie:
        Fichier Markdown à créer ou remplacer.
    question_test:
        Chemin vers ``raw_answers.md`` / ``results.json`` / ``question_test.md``,
        texte Markdown, ou structure Python contenant les questions. Un mapping
        peut aussi porter ``findings`` (ou ``constats``) et ``source``.
    resultats:
        Chemin vers ``results.json`` / ``.jsonl``, liste de résultats, ou mapping
        ``test_id -> résultat``.
    provider / modele:
        Traçabilité du run. Valeurs par défaut : API Groq et
        ``openai/gpt-oss-120b``.
    live_execute:
        ``False`` par défaut. Le module ne déclenche jamais d'appel réseau ; le
        drapeau sert uniquement à documenter ce qui a été fait par l'appelant.

    Returns
    -------
    pathlib.Path
        Le chemin du rapport écrit.
    """
    chemin = Path(chemin_sortie)
    chemin.parent.mkdir(parents=True, exist_ok=True)

    meta, cas, findings, source = _normaliser_questions(question_test)
    resultats_normalises = _normaliser_resultats(resultats)

    # Complète les questions manquantes avec celles présentes dans les résultats.
    for test_id, resultat in resultats_normalises.items():
        if test_id not in cas and resultat.get("question"):
            _ajouter_cas(cas, {
                "test_id": test_id,
                "type": resultat.get("type", ""),
                "question": resultat.get("question", ""),
            })

    # Si seul raw_answers.md est fourni, signale la présence des réponses brutes
    # sans recopier leur contenu ni prétendre qu'un appel live a eu lieu.
    for test_id, enregistrement in cas.items():
        if test_id not in resultats_normalises and enregistrement.get("answer"):
            _ajouter_resultat(resultats_normalises, {
                "test_id": test_id,
                "type": enregistrement.get("type", ""),
                "status": "brut",
                "answer": enregistrement.get("answer", ""),
                "question": enregistrement.get("question", ""),
            })

    contenu = _formater_rapport(
        provider=str(provider or PROVIDER_DEFAUT),
        modele=str(modele or MODELE_DEFAUT),
        live_execute=bool(live_execute),
        source=source,
        meta=meta,
        cas=cas,
        resultats=resultats_normalises,
        findings=findings,
    )
    with chemin.open("w", encoding="utf-8", newline="\n") as fichier:
        fichier.write(contenu)
    return chemin


__all__ = [
    "CAS_ATTENDUS",
    "MODELE_DEFAUT",
    "PROVIDER_DEFAUT",
    "enregistrer_rapport_llm_baseline",
]
