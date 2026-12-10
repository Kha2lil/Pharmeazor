"""F4 - Ablation +F3 : normalise la question avant le retrieval.

Important : +F3 signifie ici « passer la question par le dictionnaire
normalise », PAS filtrer les produits selon leur presence en Algerie.
La citation de reference reste inchangée : seule la requete est modifiee.
Aucun appel API n'est fait ici.
"""
from __future__ import annotations

import re

from src.config import ROOT
from src.normalisation.matcher import (
    charger,
    norm,
    norm_compact,
    resoudre,
    trouver_equivalents,
)
from src.normalisation.requetes import developper_requete

DICTIONNAIRE = ROOT / "data" / "processed" / "dictionnaire_medicaments.csv"
STATUTS_ACTIFS = {"active", "algerie:oui", "oui"}
RE_ATC = re.compile(r"(?<![A-Za-z0-9])[A-Z]\d{2}[A-Z]{2}\d{2}(?![A-Za-z0-9])")


def charger_dictionnaire() -> list[dict[str, str]]:
    """Charge le dictionnaire F3 deja construit par l'equipe."""
    return charger(DICTIONNAIRE)


def _remplacer_alias(question: str, dico: list[dict[str, str]]) -> tuple[str, list[dict]]:
    """Remplace les noms commerciaux actifs par leur DCI, sans deviner."""
    paires: list[tuple[str, str]] = []
    deja_vus: set[tuple[str, str]] = set()

    lignes = [
        ligne for ligne in dico
        if ligne.get("type") == "marque"
        and ligne.get("statut", "").casefold() in STATUTS_ACTIFS
        and len(ligne.get("alias", "")) >= 3
    ]
    for ligne in lignes:
        alias = ligne["alias"].strip()
        cle = (norm(alias), norm(ligne.get("dci", "")))
        if cle in deja_vus:
            continue
        deja_vus.add(cle)
        solution = resoudre(alias, dico)
        if solution["statut"] != "ok" or not solution["candidats"]:
            continue
        dci = solution["candidats"][0].get("dci", "").strip()
        if not dci or norm(dci) == norm(alias):
            continue
        paires.append((alias, dci))

    # Les alias les plus longs d'abord : evite de remplacer « PARACETAMOL »
    # dans « PARACETAMOL PHYSIOPHARM ».
    paires.sort(key=lambda paire: (-len(paire[0]), paire[0].casefold()))

    texte = question
    traces: list[dict] = []
    for alias, dci in paires:
        motif = re.compile(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", re.IGNORECASE)

        def remplacer(fait: re.Match[str]) -> str:
            traces.append({
                "alias": fait.group(0),
                "dci": dci,
                "regle": "alias actif -> DCI",
            })
            return dci

        texte, _ = motif.subn(remplacer, texte)
    return texte, traces


def _remplacer_atc(question: str, dico: list[dict[str, str]]) -> tuple[str, list[dict]]:
    """Remplace un code ATC non ambigu par la DCI correspondante."""
    traces: list[dict] = []

    def remplacer(fait: re.Match[str]) -> str:
        code = fait.group(0)
        solution = resoudre(code, dico)
        if solution["statut"] != "ok" or not solution["candidats"]:
            return code
        dcis = {c.get("dci", "").strip() for c in solution["candidats"] if c.get("dci", "").strip()}
        if len(dcis) != 1:
            return code
        dci = dcis.pop()
        traces.append({"alias": code, "dci": dci, "regle": "ATC non ambigu -> DCI"})
        return dci

    return RE_ATC.sub(remplacer, question), traces


def normaliser_question(
    question: str,
    dico: list[dict[str, str]] | None = None,
    *,
    developper: bool = True,
) -> tuple[str, list[dict]]:
    """Renvoie (question normalisee, traces auditables).

    La normalisation des medicaments (alias -> DCI, ATC -> DCI) reste la
    seule source de traces. L'expansion de rubrique est volontairement
    separee : elle ne cree pas de faux passage F3 et peut etre desactivee.
    """
    if dico is None:
        dico = charger_dictionnaire()
    texte, traces = _remplacer_alias(question, dico)
    texte, traces_atc = _remplacer_atc(texte, dico)
    if developper:
        texte, _ = developper_requete(texte)
    return texte, traces + traces_atc


def construire_passage_f3(
    question: str,
    dico: list[dict[str, str]] | None = None,
) -> dict | None:
    """Cree un passage citables a partir du dictionnaire F3 pour une question F3.

    Ce passage n'est pas une reponse ecrite a l'avance : il contient uniquement
    les donnees resolues par le dictionnaire (DCI, ATC, classe, equivalents).
    """
    if dico is None:
        dico = charger_dictionnaire()
    _, traces = normaliser_question(question, dico)
    if not traces:
        return None

    blocs: list[str] = []
    for trace in traces:
        alias, dci = trace["alias"], trace["dci"]
        ligne = next(
            (r for r in dico if norm_compact(r.get("atc", "")) == norm_compact(alias)),
            None,
        )
        if ligne is None:
            ligne = next((r for r in dico if norm(r.get("alias", "")) == norm(alias)), None)
        if ligne is None:
            continue

        equivalents = trouver_equivalents(
            dci, ligne.get("forme", ""), ligne.get("dosage", ""), dico
        )
        noms_eq = sorted({e.get("alias", "") for e in equivalents if e.get("alias")})[:8]
        blocs.append(
            f"{alias} -> DCI : {dci}. "
            f"Code ATC : {ligne.get('atc', '') or 'non renseigne'}. "
            f"Classe : {ligne.get('classe', '') or ligne.get('classe_thesaurus', '') or 'non renseignee'}. "
            f"Forme : {ligne.get('forme', '') or 'non renseignee'}. "
            f"Dosage : {ligne.get('dosage', '') or 'non renseigne'}. "
            f"Statut : {ligne.get('statut', '') or 'non renseigne'}. "
            f"Equivalents meme forme/dosage : {', '.join(noms_eq) if noms_eq else 'aucun reference'}."
        )

    if not blocs:
        return None
    return {
        "doc_id": "dictionnaire",
        "chunk_id": "dictionnaire:f3",
        "source": "dictionnaire",
        "autorite": 2,
        "date_collecte": "referentiel local",
        "medicament": "",
        "rubrique": "normalisation",
        "texte": "\n".join(blocs),
    }
