"""Construction du graphe de connaissances à partir du dictionnaire existant.

    python -m src.graphe.construire

Lit data/processed/dictionnaire_medicaments.csv et data/metadata/documents.csv (lecture seule),
écrit data/processed/graphe/ et reports/graphe/. Rien n'est inventé : une relation
sans ligne source n'est jamais créée.
"""
from __future__ import annotations

import csv
import json
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from src.graphe.ontologie import (ENTITES, FICHIER_DICTIONNAIRE, FICHIER_DOCUMENTS,
                                  RELATIONS, norm, slug, statuts_marque)

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "data" / "processed" / "graphe"
RAPPORTS = ROOT / "reports" / "graphe"
GRAINE = 42


def lire_dictionnaire(chemin):
    """Renvoie [(numéro de ligne physique, ligne)] ; la ligne 1 est l'en-tête."""
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        lignes = []
        for ligne in lecteur:
            lignes.append((lecteur.line_num, {k: (v or "").strip() for k, v in ligne.items() if k}))
    return lignes


def index_documents(chemin):
    """(DCI normalisée, marque normalisée) -> identifiants de documents."""
    index = defaultdict(list)
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            marque = norm(r.get("marque_brute"))
            if marque:
                index[(norm(r["medicament"]), marque)].append(r["doc_id"])
    return index


def construire(dictionnaire, index_docs):
    noeuds: dict[str, dict] = {}
    aretes: list[dict] = []

    def noeud(id_, type_, nom, proprietes):
        if id_ not in noeuds:
            noeuds[id_] = {"id": id_, "type": type_, "nom": nom, "proprietes": proprietes}
        return id_

    def arete(type_, sujet, objet, source, doc_ids=()):
        aretes.append({"id": f"E{len(aretes) + 1:05d}", "type": type_, "sujet": sujet,
                       "objet": objet, "source": source, "doc_ids": ";".join(doc_ids),
                       "nb_docs": len(doc_ids)})

    def source(ligne):
        return f"{FICHIER_DICTIONNAIRE}:L{ligne}"

    # 1. Nœuds DCI et leurs relations de classe et d'ATC
    dci_par_cle: dict[str, str] = {}
    for ligne, r in dictionnaire:
        if r["type"] != "dci":
            continue
        cle = norm(r["dci"])
        if cle in dci_par_cle:
            raise ValueError(f"DCI en double : {r['dci']} (ligne {ligne})")
        if not (r["classe"] and r["atc"]):
            raise ValueError(f"DCI sans classe ou sans ATC : {r['dci']} (ligne {ligne})")
        id_dci = noeud(f"DCI-{slug(r['dci'])}", "DCI", r["dci"],
                       {"presence_algerie": r["statut"],
                        "classe_thesaurus": r["classe_thesaurus"]})
        dci_par_cle[cle] = id_dci

        id_classe = noeud(f"CL-{slug(r['classe'])}", "Classe", r["classe"], {})
        arete("APPARTIENT_A_CLASSE", id_dci, id_classe, source(ligne))

        id_atc = noeud(f"ATC-{r['atc']}", "CodeATC", r["atc"], {})
        arete("A_CODE_ATC", id_dci, id_atc, source(ligne))

    # 2. Nœuds Marque et relation MARQUE_DE_DCI (source + documents à l'appui)
    for ligne, r in dictionnaire:
        if r["type"] != "marque":
            continue
        nom_marque = r["marque"] or r["alias"]
        if not nom_marque:
            raise ValueError(f"marque sans nom (ligne {ligne})")
        cle = norm(r["dci"])
        if cle not in dci_par_cle:
            raise ValueError(f"marque « {nom_marque} » rattachée à une DCI absente (ligne {ligne})")
        statut_nomenclature, presence = statuts_marque(r["statut"])
        id_marque = noeud(f"MQ-L{ligne:05d}", "Marque", nom_marque, {
            "alias": r["alias"], "forme": r["forme"], "dosage": r["dosage"],
            "statut_nomenclature": statut_nomenclature,
            "presence_algerie_documents": presence,
        })
        doc_ids = index_docs.get((cle, norm(nom_marque)), [])
        arete("MARQUE_DE_DCI", id_marque, dci_par_cle[cle], source(ligne), doc_ids)

    return noeuds, aretes


def echantillon_verification(noeuds, aretes, total=30):
    """30 relations tirées au sort (graine fixe), réparties par type. Rien n'est marqué vérifié."""
    rng = random.Random(GRAINE)
    plan = [
        ("MARQUE_DE_DCI avec documents", lambda a: a["type"] == "MARQUE_DE_DCI" and a["nb_docs"] > 0, 12),
        ("MARQUE_DE_DCI sans document", lambda a: a["type"] == "MARQUE_DE_DCI" and a["nb_docs"] == 0, 8),
        ("APPARTIENT_A_CLASSE", lambda a: a["type"] == "APPARTIENT_A_CLASSE", 5),
        ("A_CODE_ATC", lambda a: a["type"] == "A_CODE_ATC", 5),
    ]
    consignes = {
        "MARQUE_DE_DCI": "La marque est-elle bien vendue sous cette DCI ? Vérifier la ligne source et, si présents, les documents doc_ids.",
        "APPARTIENT_A_CLASSE": "La DCI appartient-elle à cette classe du projet ? Vérifier la ligne source.",
        "A_CODE_ATC": "Le code ATC est-il correct pour cette DCI ? Le dictionnaire ne cite pas de source officielle : vérifier dans une source ATC.",
    }
    choisies, manques = [], []
    for etiquette, filtre, n in plan:
        pool = sorted((a for a in aretes if filtre(a)), key=lambda a: a["id"])
        k = min(n, len(pool))
        if k < n:
            manques.append(f"{etiquette} : {k} disponibles sur {n} demandées")
        choisies += [(etiquette, a) for a in rng.sample(pool, k)]

    lignes = []
    for etiquette, a in choisies:
        lignes.append({
            "echantillon": etiquette, "id_arete": a["id"], "type": a["type"],
            "sujet": noeuds[a["sujet"]]["nom"], "objet": noeuds[a["objet"]]["nom"],
            "source": a["source"], "doc_ids": a["doc_ids"],
            "a_verifier": consignes[a["type"]],
            "statut": "non vérifiée",
            "resultat_verification": "", "verifie_par": "", "date_verification": "", "commentaire": "",
        })
    lignes.sort(key=lambda l: (l["type"], l["id_arete"]))
    return lignes[:total], manques


def statistiques(noeuds, aretes, dictionnaire, documents):
    types_noeuds = Counter(n["type"] for n in noeuds.values())
    types_aretes = Counter(a["type"] for a in aretes)
    marques = [n for n in noeuds.values() if n["type"] == "Marque"]
    par_dci = Counter(a["objet"] for a in aretes if a["type"] == "MARQUE_DE_DCI")
    tailles = list(par_dci.values())
    aretes_mdci = [a for a in aretes if a["type"] == "MARQUE_DE_DCI"]
    return {
        "lignes_dictionnaire": len(dictionnaire),
        "lignes_dictionnaire_par_type": dict(Counter(r["type"] for _, r in dictionnaire)),
        "documents": len(documents),
        "documents_par_source": dict(Counter(r["source"] for r in documents)),
        "noeuds_total": len(noeuds),
        "noeuds_par_type": dict(types_noeuds),
        "aretes_total": len(aretes),
        "aretes_par_type": dict(types_aretes),
        "marques_distinctes": len({n["nom"] for n in marques}),
        "dci_distinctes": types_noeuds["DCI"],
        "classes_distinctes": types_noeuds["Classe"],
        "dci_avec_classe_thesaurus": sum(1 for n in noeuds.values() if n["type"] == "DCI" and n["proprietes"]["classe_thesaurus"]),
        "dci_sans_classe_thesaurus": sum(1 for n in noeuds.values() if n["type"] == "DCI" and not n["proprietes"]["classe_thesaurus"]),
        "codes_atc_distincts": types_noeuds["CodeATC"],
        "marques_par_dci_min": min(tailles), "marques_par_dci_max": max(tailles),
        "marques_par_dci_mediane": statistics.median(tailles),
        "marques_avec_document": sum(1 for a in aretes_mdci if a["nb_docs"] > 0),
        "relations_avec_document": sum(1 for a in aretes if a["nb_docs"] > 0),
        "marques_sans_forme": sum(1 for n in marques if not n["proprietes"]["forme"]),
        "marques_sans_dosage": sum(1 for n in marques if not n["proprietes"]["dosage"]),
        "statut_nomenclature": dict(Counter(n["proprietes"]["statut_nomenclature"] or "(vide)" for n in marques)),
        "presence_algerie_documents": dict(Counter(n["proprietes"]["presence_algerie_documents"] or "(vide)" for n in marques)),
    }


def ecrire(noeuds, aretes, stats, verif, manques):
    SORTIE.mkdir(parents=True, exist_ok=True)
    RAPPORTS.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "noeuds.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "nom", "proprietes"])
        for n in sorted(noeuds.values(), key=lambda n: (n["type"], n["id"])):
            w.writerow([n["id"], n["type"], n["nom"], json.dumps(n["proprietes"], ensure_ascii=False)])
    colonnes = ["id", "type", "sujet", "objet", "source", "doc_ids", "nb_docs"]
    with open(SORTIE / "aretes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(aretes)
    with open(SORTIE / "graphe.json", "w", encoding="utf-8") as f:
        json.dump({"ontologie": {"entites": ENTITES,
                                 "relations": {k: {"sujet": v[0], "objet": v[1], "sens": v[2]}
                                               for k, v in RELATIONS.items()}},
                   "noeuds": list(noeuds.values()), "aretes": aretes},
                  f, ensure_ascii=False, indent=1)
    with open(RAPPORTS / "statistiques.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    with open(RAPPORTS / "verification_30_relations.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(verif[0].keys()))
        w.writeheader()
        w.writerows(verif)
    with open(RAPPORTS / "statistiques.md", "w", encoding="utf-8") as f:
        f.write(rendre_markdown(stats, manques))


def rendre_markdown(s, manques):
    lignes = ["# Statistiques du graphe de connaissances Pharmeazor", "",
              "Généré par `python -m src.graphe.construire` à partir des fichiers réels.", "",
              "## Entrées", "",
              f"- Lignes du dictionnaire : {s['lignes_dictionnaire']} "
              f"({s['lignes_dictionnaire_par_type']})",
              f"- Documents : {s['documents']} ({s['documents_par_source']})", "",
              "## Nœuds", "", "| Type | Nombre |", "|---|---|"]
    lignes += [f"| {t} | {n} |" for t, n in sorted(s["noeuds_par_type"].items())]
    lignes += [f"| **Total** | **{s['noeuds_total']}** |", "",
               "## Relations", "", "| Type | Nombre |", "|---|---|"]
    lignes += [f"| {t} | {n} |" for t, n in sorted(s["aretes_par_type"].items())]
    lignes += [f"| **Total** | **{s['aretes_total']}** |", "",
               "## Chiffres clés", "",
               f"- Marques distinctes : {s['marques_distinctes']}",
               f"- DCI distinctes : {s['dci_distinctes']}",
               f"- Classes (projet) : {s['classes_distinctes']}",
               f"- DCI avec classe_thesaurus renseignée : {s['dci_avec_classe_thesaurus']} ; vide : {s['dci_sans_classe_thesaurus']}",
               f"- Codes ATC distincts : {s['codes_atc_distincts']}",
               f"- Marques par DCI : min {s['marques_par_dci_min']}, "
               f"médiane {s['marques_par_dci_mediane']}, max {s['marques_par_dci_max']}",
               f"- Relations MARQUE_DE_DCI avec au moins un document à l'appui : {s['marques_avec_document']}",
               f"- Relations avec au moins un document à l'appui (toutes relations) : {s['relations_avec_document']}",
               f"- Marques sans forme : {s['marques_sans_forme']} ; sans dosage : {s['marques_sans_dosage']}",
               f"- Statut nomenclature : {s['statut_nomenclature']}",
               f"- Présence en Algérie (documents) : {s['presence_algerie_documents']}", ""]
    if manques:
        lignes += ["## Échantillon incomplet", ""] + [f"- {m}" for m in manques] + [""]
    return "\n".join(lignes)


def main():
    dictionnaire = lire_dictionnaire(ROOT / FICHIER_DICTIONNAIRE)
    documents = list(csv.DictReader(open(ROOT / FICHIER_DOCUMENTS, encoding="utf-8-sig", newline="")))
    index = index_documents(ROOT / FICHIER_DOCUMENTS)
    noeuds, aretes = construire(dictionnaire, index)

    # Contrôles internes : rien n'est créé sans source ni extrémité
    assert all(a["source"] for a in aretes), "relation sans source"
    assert all(a["sujet"] in noeuds and a["objet"] in noeuds for a in aretes), "arête pendante"
    nb_marques_dico = sum(1 for _, r in dictionnaire if r["type"] == "marque")
    assert sum(1 for a in aretes if a["type"] == "MARQUE_DE_DCI") == nb_marques_dico

    stats = statistiques(noeuds, aretes, dictionnaire, documents)
    verif, manques = echantillon_verification(noeuds, aretes)
    ecrire(noeuds, aretes, stats, verif, manques)
    print(rendre_markdown(stats, manques))
    print(f"Fichiers écrits dans {SORTIE.relative_to(ROOT)} et {RAPPORTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()