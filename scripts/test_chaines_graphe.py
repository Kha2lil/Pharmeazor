"""Test et démonstration des chaînes multi-étapes sur le graphe Pharmeazor."""
import json
from pathlib import Path
from src.graphe.requetes import Graphe
from src.graphe import chaines as ch
from src.regles import orchestrateur as orch


def trouver_marque_pour_dci(g: Graphe, nom_dci: str) -> str:
    dci = g.chercher("DCI", nom_dci)
    marques = g.voisins(dci["id"], "MARQUE_DE_DCI", "entrant")
    if not marques:
        raise LookupError(f"Aucune marque trouvée pour {nom_dci}")
    return marques[0]["nom"]


def main():
    print("Chargement du graphe et du référentiel d'interactions...")
    g = Graphe()
    donnees = orch.Donnees.charger()

    # Sélection dynamique de marques réelles présentes dans le graphe
    m_bisoprolol = trouver_marque_pour_dci(g, "bisoprolol")
    m_amlodipine = trouver_marque_pour_dci(g, "amlodipine")
    m_diclofenac = trouver_marque_pour_dci(g, "diclofénac")

    resultats = [
        ch.chaine_interaction_deux_marques(g, donnees.lignes, m_bisoprolol, m_amlodipine),
        ch.chaine_substitution_et_controle(g, donnees.lignes, m_diclofenac, "spironolactone"),
        ch.chaine_risque_classe_therapeutique(g, donnees.lignes, m_diclofenac, "Antihypertenseurs"),
        ch.chaine_alternatives_atc_sans_interaction(g, donnees.lignes, "ibuprofène", "hydrochlorothiazide"),
    ]

    md_lines = [
        "# Démonstration des chaînes multi-étapes sur le graphe Pharmeazor",
        "",
        "Chaque requête traverse 3 à 4 relations du graphe (`Marque -> DCI -> Classe / CodeATC`) et croise le référentiel d'interactions.",
        "",
    ]

    for res in resultats:
        bloc = res.formater_chemin()
        print("\n" + "=" * 70)
        print(bloc)
        md_lines.append(bloc)
        md_lines.append("")

    Path("reports/graphe").mkdir(parents=True, exist_ok=True)
    md_path = Path("reports/graphe/chaines_multi_etapes.md")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    Path("data/evaluation").mkdir(parents=True, exist_ok=True)
    json_path = Path("data/evaluation/chaines_multi_etapes.json")
    json_path.write_text(
        json.dumps(
            [
                {
                    "titre": r.titre,
                    "question": r.question,
                    "succes": r.succes,
                    "etapes": [vars(e) for e in r.etapes],
                    "reponse_finale": r.reponse_finale,
                    "details": r.details,
                }
                for r in resultats
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print(f"Succès : {sum(1 for r in resultats if r.succes)}/{len(resultats)} chaînes multi-étapes exécutées.")
    print(f"Fichiers générés :\n  - {md_path}\n  - {json_path}")


if __name__ == "__main__":
    main()