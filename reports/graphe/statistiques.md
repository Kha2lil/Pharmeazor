# Statistiques du graphe de connaissances Pharmeazor

Généré par `python -m src.graphe.construire` à partir des fichiers réels.

## Entrées

- Lignes du dictionnaire : 1719 ({'dci': 40, 'marque': 1679})
- Documents : 2960 ({'anpp': 41, 'bdpm': 1291, 'ema': 2, 'thesaurus': 3, 'dailymed': 190, 'ansm_notice': 1291, 'afmps': 67, 'afmps_notice': 69, 'afmps_dhpc': 6})

## Nœuds

| Type | Nombre |
|---|---|
| Classe | 3 |
| CodeATC | 40 |
| DCI | 40 |
| Marque | 1679 |
| **Total** | **1762** |

## Relations

| Type | Nombre |
|---|---|
| APPARTIENT_A_CLASSE | 40 |
| A_CODE_ATC | 40 |
| MARQUE_DE_DCI | 1679 |
| **Total** | **1759** |

## Chiffres clés

- Marques distinctes : 1679
- DCI distinctes : 40
- Classes (projet) : 3
- DCI avec classe_thesaurus renseignée : 22 ; vide : 18
- Codes ATC distincts : 40
- Marques par DCI : min 4, médiane 33.0, max 143
- Relations MARQUE_DE_DCI avec au moins un document à l'appui : 742
- Relations avec au moins un document à l'appui (toutes relations) : 742
- Marques sans forme : 690 ; sans dosage : 499
- Statut nomenclature : {'active': 469, 'non_renouvele': 155, 'retire': 365, '(vide)': 690}
- Présence en Algérie (documents) : {'(vide)': 989, 'oui': 683, 'non': 7}
