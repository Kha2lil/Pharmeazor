# Statistiques du graphe de connaissances Pharmeazor

Généré par `python -m src.graphe.construire` à partir des fichiers réels.

## Entrées

- Lignes du dictionnaire : 2006 ({'dci': 40, 'marque': 1966})
- Documents : 2960 ({'anpp': 41, 'bdpm': 1291, 'ema': 2, 'thesaurus': 3, 'dailymed': 190, 'ansm_notice': 1291, 'afmps': 67, 'afmps_notice': 69, 'afmps_dhpc': 6})

## Nœuds

| Type | Nombre |
|---|---|
| Classe | 3 |
| CodeATC | 40 |
| DCI | 40 |
| Marque | 1966 |
| **Total** | **2049** |

## Relations

| Type | Nombre |
|---|---|
| APPARTIENT_A_CLASSE | 40 |
| A_CODE_ATC | 40 |
| MARQUE_DE_DCI | 1966 |
| **Total** | **2046** |

## Chiffres clés

- Marques distinctes : 1966
- DCI distinctes : 40
- Classes (projet) : 3
- DCI avec classe_thesaurus renseignée : 22 ; vide : 18
- Codes ATC distincts : 40
- Marques par DCI : min 10, médiane 39.5, max 154
- Relations MARQUE_DE_DCI avec au moins un document à l'appui : 1045
- Relations avec au moins un document à l'appui (toutes relations) : 1045
- Marques sans forme : 726 ; sans dosage : 697
- Statut nomenclature : {'active': 469, 'non_renouvele': 155, 'retire': 365, '(vide)': 977}
- Présence en Algérie (documents) : {'(vide)': 989, 'oui': 870, 'non': 18, 'a_verifier': 89}
