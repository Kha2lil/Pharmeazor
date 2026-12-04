"""Ontologie minimale du graphe de connaissances Pharmeazor.

Consignes de l'enseignante : nœuds et relations chiffrés (marque, DCI, classe, ATC),
source de chaque relation, trois requêtes d'exemple, trente relations vérifiées à la main,
quinze questions neuves.

Choix retenus (à confirmer par l'équipe) :
- entités limitées à Marque, DCI, Classe et CodeATC ; la classe du Thésaurus est une
  propriété brute de la DCI (classe_thesaurus), sans entité ni relation ;
- forme et dosage sont des propriétés du nœud Marque, pas des nœuds ;
- deux statuts distincts : statut_nomenclature (active, retire, non_renouvele) et
  presence_algerie_documents (oui/non, issu du préfixe « algerie: » du dictionnaire) ;
- pas de nœud Source : la source d'une relation est portée par l'arête
  (colonne source = ligne du dictionnaire, colonne doc_ids = documents à l'appui).
"""
import re
import unicodedata

FICHIER_DICTIONNAIRE = "data/processed/dictionnaire_medicaments.csv"
FICHIER_DOCUMENTS = "data/metadata/documents.csv"

ENTITES = {
    "Marque": "Nom commercial : une ligne du dictionnaire de type « marque ».",
    "DCI": "Dénomination commune internationale : une ligne de type « dci ».",
    "Classe": "Classe thérapeutique du projet (colonne classe).",
    "CodeATC": "Code ATC (colonne atc).",
}

RELATIONS = {
    "MARQUE_DE_DCI": ("Marque", "DCI", "La marque contient la substance de la DCI."),
    "APPARTIENT_A_CLASSE": ("DCI", "Classe", "La DCI appartient à la classe du projet."),
    "A_CODE_ATC": ("DCI", "CodeATC", "La DCI porte ce code ATC."),
}

STATUTS_NOMENCLATURE = {"active", "retire", "non_renouvele"}


def norm(valeur):
    """Minuscules, sans accents, espaces unifiés."""
    texte = unicodedata.normalize("NFD", str(valeur or "").lower().strip())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texte).strip()


def norm_compact(valeur):
    """Forme comparable : minuscules, sans accents, sans ponctuation ni espaces."""
    return re.sub(r"[^a-z0-9]+", "", norm(valeur))


def slug(valeur):
    return re.sub(r"[^a-z0-9]+", "_", norm(valeur)).strip("_")


def statuts_marque(valeur):
    """Sépare le statut brut du dictionnaire en deux propriétés. Refuse toute valeur inconnue."""
    if valeur in STATUTS_NOMENCLATURE:
        return valeur, ""
    if valeur.startswith("algerie:"):
        return "", valeur.split(":", 1)[1]
    raise ValueError(f"statut inconnu dans le dictionnaire : {valeur!r}")