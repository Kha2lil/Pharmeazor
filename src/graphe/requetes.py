"""Requêtes et parcours sur le graphe de connaissances Pharmeazor."""

from __future__ import annotations

import csv
import json
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

RACINE_PROJET = Path(__file__).resolve().parents[2]
CHEMIN_GRAPHE_DEFAUT = RACINE_PROJET / "data" / "processed" / "graphe" / "graphe.json"
CHEMIN_DICTIONNAIRE_DEFAUT = RACINE_PROJET / "data" / "processed" / "dictionnaire_medicaments.csv"


def _normaliser_texte(valeur: Any) -> str:
    texte = str(valeur or "").strip().lower()
    texte = unicodedata.normalize("NFD", texte)
    texte = "".join(ch for ch in texte if unicodedata.category(ch) != "Mn")
    return " ".join(texte.split())


def _premier_ou_vide(elements: list[Any] | tuple[Any, ...] | None, defaut: Any = "") -> Any:
    if not elements:
        return defaut
    return elements[0]


class Graphe:
    """Graphe orienté léger (nœuds + arêtes sortantes/entrantes) avec indexation sûre."""

    def __init__(self, chemin_graphe: str | Path | None = None) -> None:
        self.chemin = Path(chemin_graphe) if chemin_graphe else CHEMIN_GRAPHE_DEFAUT
        self.noeuds: dict[str, dict[str, Any]] = {}
        self.aretes: list[dict[str, Any]] = []
        self.sortantes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.entrantes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._par_type_et_nom: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self._par_nom: dict[str, list[dict[str, Any]]] = defaultdict(list)

        if self.chemin.exists():
            self._charger(self.chemin)

    def _charger(self, chemin: Path) -> None:
        with chemin.open("r", encoding="utf-8") as f:
            donnees = json.load(f)

        noeuds_bruts = donnees.get("noeuds") if isinstance(donnees, dict) else []
        aretes_brutes = donnees.get("aretes") if isinstance(donnees, dict) else []

        if isinstance(noeuds_bruts, dict):
            iterable_noeuds = [
                {"id": k, **(v if isinstance(v, dict) else {})}
                for k, v in noeuds_bruts.items()
            ]
        elif isinstance(noeuds_bruts, list):
            iterable_noeuds = [n for n in noeuds_bruts if isinstance(n, dict)]
        else:
            iterable_noeuds = []

        for n in iterable_noeuds:
            nid = str(n.get("id") or "").strip()
            if not nid:
                continue
            copie = {
                "id": nid,
                "type": str(n.get("type") or "").strip(),
                "nom": str(n.get("nom") or "").strip(),
                "proprietes": dict(n.get("proprietes") or {}) if isinstance(n.get("proprietes"), dict) else {},
            }
            self.noeuds[nid] = copie
            cle_nom = _normaliser_texte(copie["nom"])
            if cle_nom:
                self._par_nom[cle_nom].append(copie)
                self._par_type_et_nom[(_normaliser_texte(copie["type"]), cle_nom)].append(copie)

        if isinstance(aretes_brutes, list):
            for a in aretes_brutes:
                if not isinstance(a, dict):
                    continue
                src = str(a.get("source_id") or a.get("sujet") or a.get("source") or "").strip()
                dst = str(a.get("cible_id") or a.get("objet") or a.get("cible") or a.get("target") or "").strip()
                type_arete = str(a.get("type") or a.get("relation") or "").strip()
                if not src or not dst or not type_arete:
                    continue
                arete = {
                    "id": str(a.get("id") or ""),
                    "type": type_arete,
                    "source_id": src,
                    "cible_id": dst,
                    "source": str(a.get("origine") or a.get("source_fichier") or self.chemin.name),
                    "doc_ids": str(a.get("doc_ids") or ""),
                    "proprietes": dict(a.get("proprietes") or {}) if isinstance(a.get("proprietes"), dict) else {},
                }
                self.aretes.append(arete)
                self.sortantes[src].append(arete)
                self.entrantes[dst].append(arete)

    def tous(self, type_noeud: str) -> list[dict[str, Any]]:
        cible = _normaliser_texte(type_noeud)
        return [n for n in self.noeuds.values() if _normaliser_texte(n.get("type")) == cible]

    def chercher(self, type_noeud: str, nom: str) -> dict[str, Any]:
        cible_type = _normaliser_texte(type_noeud)
        cible_nom = _normaliser_texte(nom)
        candidats = self._par_type_et_nom.get((cible_type, cible_nom)) or []
        if not candidats and cible_nom:
            candidats = [
                n for n in self._par_nom.get(cible_nom, [])
                if not cible_type or _normaliser_texte(n.get("type")) == cible_type
            ]
        premier = _premier_ou_vide(candidats, None)
        if premier is None:
            raise LookupError(f"Nœud introuvable : type={type_noeud!r}, nom={nom!r}")
        return premier

    def voisins(
        self,
        id_noeud: str,
        type_arete: str | None = None,
        sens: str = "sortant",
    ) -> list[dict[str, Any]]:
        aretes = self.sortantes.get(id_noeud, []) if sens == "sortant" else self.entrantes.get(id_noeud, [])
        resultat: list[dict[str, Any]] = []
        for a in aretes:
            if type_arete and a.get("type") != type_arete:
                continue
            voisin_id = a.get("cible_id") if sens == "sortant" else a.get("source_id")
            voisin = self.noeuds.get(str(voisin_id or ""))
            if voisin and voisin not in resultat:
                resultat.append(voisin)
        return resultat


def marques_de_dci(g: Graphe, dci_nom: str) -> list[dict[str, Any]]:
    """Retourne les marques rattachées à une DCI sans lever d'erreur si absente."""
    try:
        dci_noeud = g.chercher("DCI", dci_nom)
    except LookupError:
        return []
    return g.voisins(dci_noeud["id"], "MARQUE_DE_DCI", sens="entrant")


def profil_marque(g: Graphe, marque_nom: str) -> dict[str, str]:
    """Extrait le profil d'une marque avec protection contre les listes/clés manquantes."""
    noeud = g.chercher("Marque", marque_nom)
    props = noeud.get("proprietes") if isinstance(noeud.get("proprietes"), dict) else {}
    voisins_dci = g.voisins(noeud["id"], "MARQUE_DE_DCI", sens="sortant")
    premier_dci = _premier_ou_vide(voisins_dci, {})
    dci_nom = str(
        props.get("dci")
        or (premier_dci.get("nom") if isinstance(premier_dci, dict) else "")
        or ""
    ).strip()

    return {
        "marque": str(noeud.get("nom") or marque_nom),
        "dci": dci_nom,
        "forme": str(props.get("forme") or props.get("forme_pharmaceutique") or "").strip(),
        "dosage": str(props.get("dosage") or "").strip(),
        "statut_nomenclature": str(props.get("statut_nomenclature") or "").strip(),
    }


def equivalents(g: Graphe, marque_nom: str) -> list[dict[str, Any]]:
    """Retourne les spécialités équivalentes (même DCI, forme et dosage) sans lever d'erreur."""
    try:
        profil = profil_marque(g, marque_nom)
    except LookupError:
        return []

    cible_nom = _normaliser_texte(marque_nom)
    cible_dci = _normaliser_texte(profil.get("dci"))
    cible_forme = _normaliser_texte(profil.get("forme"))
    cible_dosage = _normaliser_texte(profil.get("dosage"))

    if not cible_dci:
        return []

    resultats: list[dict[str, Any]] = []
    for m in g.tous("Marque"):
        if _normaliser_texte(m.get("nom")) == cible_nom:
            continue
        m_props = m.get("proprietes") if isinstance(m.get("proprietes"), dict) else {}
        voisins_dci = g.voisins(m["id"], "MARQUE_DE_DCI", sens="sortant")
        premier_dci = _premier_ou_vide(voisins_dci, {})
        m_dci = _normaliser_ou_vide(
            m_props.get("dci") or (premier_dci.get("nom") if isinstance(premier_dci, dict) else "")
        )
        if m_dci != cible_dci:
            continue

        m_forme = _normaliser_texte(m_props.get("forme") or m_props.get("forme_pharmaceutique"))
        m_dosage = _normaliser_texte(m_props.get("dosage"))

        if cible_forme and m_forme and m_forme != cible_forme:
            continue
        if cible_dosage and m_dosage and m_dosage != cible_dosage:
            continue

        resultats.append(m)

    return resultats


def _normaliser_ou_vide(val: Any) -> str:
    return _normaliser_texte(val)


def charger_dictionnaire(chemin_csv: str | Path | None = None) -> list[dict[str, str]]:
    chemin = Path(chemin_csv) if chemin_csv else CHEMIN_DICTIONNAIRE_DEFAUT
    if not chemin.exists():
        return []
    with chemin.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))