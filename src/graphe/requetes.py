
"""Requêtes d'exemple et jeu de 15 questions neuves sur le graphe Pharmeazor.

    python -m src.graphe.requetes

Lit data/processed/graphe/ (produit par src.graphe.construire) et écrit
reports/graphe/requetes_exemples.md et reports/graphe/questions_nouvelles.md.
Les réponses sont calculées par le graphe ; elles restent à valider par l'équipe.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict

from src.graphe.construire import RAPPORTS, SORTIE
from src.graphe.ontologie import norm, norm_compact


class Graphe:
    def __init__(self, dossier=SORTIE):
        self.noeuds: dict[str, dict] = {}

        with open(dossier / "noeuds.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                r["proprietes"] = json.loads(r["proprietes"])
                self.noeuds[r["id"]] = r

        with open(dossier / "aretes.csv", encoding="utf-8", newline="") as f:
            self.aretes = list(csv.DictReader(f))

        self.sortantes: dict[str, list] = defaultdict(list)
        self.entrantes: dict[str, list] = defaultdict(list)

        for a in self.aretes:
            self.sortantes[a["sujet"]].append(a)
            self.entrantes[a["objet"]].append(a)

    def tous(self, type_):
        return [n for n in self.noeuds.values() if n["type"] == type_]

    def chercher(self, type_, nom):
        """Un seul nœud, sinon erreur explicite (pas de devinette)."""
        cible = norm(nom)
        trouves = [
            n for n in self.tous(type_)
            if norm(n["nom"]) == cible
        ]

        if len(trouves) != 1:
            raise LookupError(
                f"{type_} « {nom} » : {len(trouves)} résultat(s)"
            )

        return trouves[0]

    def voisins(self, id_, type_arete, sens="sortant"):
        if sens == "sortant":
            return [
                self.noeuds[a["objet"]]
                for a in self.sortantes[id_]
                if a["type"] == type_arete
            ]

        return [
            self.noeuds[a["sujet"]]
            for a in self.entrantes[id_]
            if a["type"] == type_arete
        ]

    def arete(self, id_, type_arete):
        return next(
            a for a in self.sortantes[id_]
            if a["type"] == type_arete
        )


# ---- Requête 1 : toutes les marques d'une DCI ----

def marques_de_dci(g, nom_dci):
    dci = g.chercher("DCI", nom_dci)

    return sorted(
        g.voisins(dci["id"], "MARQUE_DE_DCI", "entrant"),
        key=lambda n: n["nom"]
    )


# ---- Requête 2 : profil complet d'une marque, avec sources ----

def profil_marque(g, nom_marque):
    marque = g.chercher("Marque", nom_marque)

    dci = g.voisins(marque["id"], "MARQUE_DE_DCI")[0]
    arete = g.arete(marque["id"], "MARQUE_DE_DCI")

    return {
        "marque": marque["nom"],
        "dci": dci["nom"],
        "classe": g.voisins(
            dci["id"], "APPARTIENT_A_CLASSE"
        )[0]["nom"],
        "code_atc": g.voisins(
            dci["id"], "A_CODE_ATC"
        )[0]["nom"],
        "classe_thesaurus": dci["proprietes"]["classe_thesaurus"],
        "forme": marque["proprietes"]["forme"],
        "dosage": marque["proprietes"]["dosage"],
        "statut_nomenclature": marque["proprietes"]["statut_nomenclature"],
        "presence_algerie_documents": marque["proprietes"]["presence_algerie_documents"],
        "source_relation": f"{arete['source']} (relation {arete['id']})",
        "documents_a_l_appui": (
            arete["doc_ids"].split(";") if arete["doc_ids"] else []
        ),
    }


# ---- Requête 3 : équivalents (même DCI, même forme, même dosage) ----

def equivalents(g, nom_marque):
    marque = g.chercher("Marque", nom_marque)
    p = marque["proprietes"]

    if not norm_compact(p["forme"]) or not norm_compact(p["dosage"]):
        return None

    dci = g.voisins(marque["id"], "MARQUE_DE_DCI")[0]

    return [
        m for m in marques_de_dci(g, dci["nom"])
        if m["id"] != marque["id"]
        and norm_compact(m["proprietes"]["forme"]) == norm_compact(p["forme"])
        and norm_compact(m["proprietes"]["dosage"]) == norm_compact(p["dosage"])
    ]


def _liste(noms, max_n=10):
    if not noms:
        return "aucune"

    s = ", ".join(noms[:max_n])

    return s + (
        f" … (+{len(noms) - max_n})"
        if len(noms) > max_n else ""
    )


# ---- 15 questions neuves : réponses calculées par le graphe ----

def questions(g):

    def classe_de(dci):
        return g.voisins(
            g.chercher("DCI", dci)["id"],
            "APPARTIENT_A_CLASSE"
        )[0]["nom"]

    def marques_de_classe(classe):
        cl = g.chercher("Classe", classe)

        dcis = g.voisins(
            cl["id"],
            "APPARTIENT_A_CLASSE",
            "entrant"
        )

        

        return [
            m
            for d in dcis
            for m in marques_de_dci(g, d["nom"])
        ]

    dcis = g.tous("DCI")
    marques = g.tous("Marque")

    actives_ibu = [
        m["nom"]
        for m in marques_de_dci(g, "ibuprofène")
        if m["proprietes"]["statut_nomenclature"] == "active"
    ]

    eq_avec = [
        m for m in marques
        if equivalents(g, m["nom"])
    ]

    # Q11 : rechercher toutes les DCI ayant le nombre maximal de marques
    nb_max = max(
        len(g.voisins(d["id"], "MARQUE_DE_DCI", "entrant"))
        for d in dcis
    )

    dcis_max = [
        d for d in dcis
        if len(
            g.voisins(d["id"], "MARQUE_DE_DCI", "entrant")
        ) == nb_max
    ]

    cat_c = [
        d for d in dcis
        if g.voisins(d["id"], "A_CODE_ATC")[0]["nom"].startswith("C")
    ]

    sans_ct = [
        d for d in dcis
        if not d["proprietes"]["classe_thesaurus"]
    ]

            # TEST TEMPORAIRE
    test = marques_de_dci(g, "paracétamol")

    print("DEBUG - DCI:", g.chercher("DCI", "paracétamol")["id"])
    print("DEBUG - Nombre de marques:", len(test))
    print("DEBUG - Marques uniques:", len({m["id"] for m in test}))


    return [
        (
            "Directe",
            "Combien de marques sont rattachées à la DCI paracétamol ?",
            f"{len(marques_de_dci(g, 'paracétamol'))} marques",
            "Marque -MARQUE_DE_DCI-> DCI"
        ),

        (
            "Directe",
            "Quelle est la classe du projet de la DCI amlodipine ?",
            classe_de("amlodipine"),
            "DCI -APPARTIENT_A_CLASSE-> Classe"
        ),

        (
            "Directe",
            "Quel code ATC est associé à la DCI bisoprolol ?",
            g.voisins(
                g.chercher("DCI", "bisoprolol")["id"],
                "A_CODE_ATC"
            )[0]["nom"],
            "DCI -A_CODE_ATC-> CodeATC"
        ),

        (
            "Directe",
            "Quelle est la DCI de la marque EFFERALGAN ?",
            g.voisins(
                g.chercher("Marque", "EFFERALGAN")["id"],
                "MARQUE_DE_DCI"
            )[0]["nom"],
            "Marque -MARQUE_DE_DCI-> DCI"
        ),

        (
            "Directe",
            "Quelle est la valeur classe_thesaurus renseignée pour la DCI ramipril ?",
            g.chercher("DCI", "ramipril")["proprietes"]["classe_thesaurus"] or "valeur vide",
            "DCI (propriété classe_thesaurus)"
        ),

        (
            "Directe",
            "Quelles marques de la DCI ibuprofène sont à l'état « active » dans la nomenclature ?",
            f"{len(actives_ibu)} : {_liste(actives_ibu)}",
            "Marque (statut_nomenclature) -> DCI"
        ),

        (
            "Croisée",
            "Combien de marques sont rattachées à la classe « Antibiotiques » ?",
            f"{len(marques_de_classe('Antibiotiques'))} marques",
            "Classe <- DCI <- Marque"
        ),

        (
            "Croisée",
            "Combien de marques sont rattachées à la classe « Antihypertenseurs » ?",
            f"{len(marques_de_classe('Antihypertenseurs'))} marques",
            "Classe <- DCI <- Marque"
        ),

        # Q09 : la présence en Algérie provient du dictionnaire
        (
            "Croisée",
            "Combien de marques sont signalées comme présentes en Algérie dans le dictionnaire ?",
            f"{sum(1 for m in marques if m['proprietes']['presence_algerie_documents'] == 'oui')} marques",
            "Propriété Marque (presence_algerie_documents)"
        ),

        (
            "Croisée",
            "Combien de marques ont une équivalence (même DCI, forme et dosage renseignés) ?",
            f"{len(eq_avec)} marques",
            "MARQUE_DE_DCI + forme + dosage"
        ),

        # Q11 : toutes les DCI ex æquo sont affichées
        (
            "Croisée",
            "Quelle(s) DCI a/ont le plus grand nombre de marques, et combien ?",
            f"{_liste([d['nom'] for d in dcis_max])} ({nb_max} marques chacune)",
            "DCI <- MARQUE_DE_DCI"
        ),

        (
            "Qualité",
            "Combien de DCI ont un code ATC commençant par la lettre C ?",
            f"{len(cat_c)} DCI",
            "DCI -A_CODE_ATC-> CodeATC"
        ),

        (
            "Qualité",
            "Combien de DCI n'ont pas de valeur classe_thesaurus renseignée ?",
            f"{len(sans_ct)} DCI : {_liste([d['nom'] for d in sans_ct], 20)}",
            "DCI (propriété classe_thesaurus vide)"
        ),

        (
            "Qualité",
            "Combien de marques n'ont ni forme ni dosage renseigné ?",
            f"{sum(1 for m in marques if not m['proprietes']['forme'] and not m['proprietes']['dosage'])} marques",
            "Propriétés Marque vides"
        ),

        # Q15 : absence de correspondance dans l'index actuel
        (
            "Qualité",
            "Combien de marques n'ont aucune correspondance documentaire trouvée dans l'index actuel pour leur relation avec la DCI ?",
            f"{sum(1 for m in marques if not g.arete(m['id'], 'MARQUE_DE_DCI')['doc_ids'])} marques",
            "MARQUE_DE_DCI sans doc_ids"
        ),
    ]


def rendre(g):
    exemples = []

    m1 = marques_de_dci(g, "paracétamol")

    exemples.append((
        "Requête 1 — Toutes les marques d'une DCI : paracétamol",
        f"{len(m1)} marques ; premières : {_liste([m['nom'] for m in m1], 10)}"
    ))

    p = profil_marque(g, "DOLI-BIEN")

    exemples.append((
        "Requête 2 — Profil complet d'une marque : DOLI-BIEN",
        "\n".join(f"  - {k} : {v}" for k, v in p.items())
    ))

    eq = equivalents(g, "DOLI-BIEN")

    exemples.append((
        "Requête 3 — Équivalents de DOLI-BIEN (même DCI, forme, dosage)",
        f"{len(eq) if eq else 0} équivalents : {_liste([e['nom'] for e in (eq or [])], 15)}"
    ))

    out = [
        "# Requêtes d'exemple du graphe",
        "",
        "Résultats produits par `python -m src.graphe.requetes` sur le graphe construit.",
        ""
    ]

    for titre, resultat in exemples:
        out += [f"## {titre}", "", "```", resultat, "```", ""]

    with open(RAPPORTS / "requetes_exemples.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out))

    qs = questions(g)

    out = [
        "# Jeu de 15 questions neuves",
        "",
        "Les réponses sont calculées par le graphe. Elles doivent être validées par l'équipe avant d'être utilisées comme référence.",
        "",
        "| N° | Niveau | Question | Réponse du graphe | Chemin parcouru |",
        "|---|---|---|---|---|"
    ]

    for i, (niveau, q, r, chemin) in enumerate(qs, 1):
        out.append(f"| {i} | {niveau} | {q} | {r} | {chemin} |")

    with open(RAPPORTS / "questions_nouvelles.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    return exemples, qs


def main():
    g = Graphe()
    exemples, qs = rendre(g)

    for titre, resultat in exemples:
        print(f"\n{titre}\n{resultat}")

    print(
        f"\n{len(qs)} questions écrites dans "
        "reports/graphe/questions_nouvelles.md"
    )

    for i, (_, q, r, _) in enumerate(qs, 1):
        print(f"Q{i:02d} {q}\n     -> {r}")


if __name__ == "__main__":
    main()
