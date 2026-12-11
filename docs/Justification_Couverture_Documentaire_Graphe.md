# PROJET PHARMEAZOR — NOTE MÉTHODOLOGIQUE & CONTRÔLE QUALITÉ

**Objet :** Traçabilité des relations du Graphe de Connaissances et justification des 921 spécialités sans document individuel  
**Module :** C5 — Construction et vérification du graphe (`noeuds.csv`, `aretes.csv`, `graphe.json`)

---

## 1. Synthèse de l'état actuel du graphe

Lors du contrôle qualité de la base relationnelle du graphe (`data/processed/graphe/aretes.csv`), l'ensemble des **2 046 relations** a été systématiquement doté d'une source explicite (colonne `source`) et confronté aux **2 960 documents médicaux** indexés dans `data/metadata/documents.csv`. Cette mise à jour a permis d'augmenter significativement la couverture documentaire par rapport à la version précédente (passant de `742` à **1 045 relations** directement appuyées par des documents).

| Type de relation | Total relations | Avec document(s) | Sans document (`nb_docs = 0`) |
| :--- | :---: | :---: | :---: |
| `MARQUE_DE_DCI` (Spécialité → DCI) | 1 966 | **1 045** (53,2 %) | **921** (46,8 %) |
| `APPARTIENT_A_CLASSE` (DCI → Classe) | 40 | 0 | 40 *(ontologique)* |
| `A_CODE_ATC` (DCI → Code ATC) | 40 | 0 | 40 *(ontologique)* |
| **TOTAL GÉNÉRAL** | **2 046** | **1 045 (51,1 %)** | **1 001 (48,9 %)** |

---

## 2. Pourquoi 921 relations `MARQUE_DE_DCI` n'ont-elles pas de document ?

Une vérification croisée rigoureuse entre le dictionnaire des médicaments (`dictionnaire_medicaments.csv`) et l'index documentaire (`documents.csv`) démontre que l'absence de `doc_ids` sur ces 921 relations ne résulte d'aucune erreur de normalisation ni d'un défaut d'appariement algorithmique, mais d'une **asymétrie structurelle entre les sources de données** :

1. **Composition du corpus documentaire (2 960 documents) :**  
   La quasi-totalité des notices et RCP indexés provient des autorités réglementaires étrangères — France (`BDPM` : 1 291 ; `ANSM notices` : 1 291), États-Unis (`DailyMed` : 190) et Belgique (`AFMPS` : 142) — tandis que l'Agence Nationale des Produits Pharmaceutiques algérienne (`ANPP`) ne dispose que de **41 documents textuels** dans le corpus.
2. **Origine des 921 spécialités sans document :**  
   Ces 921 entrées proviennent exclusivement de la **nomenclature nationale algérienne** (tableau CSV `ANPP`). Il s'agit de marques locales ou enregistrées en Algérie (ex. : `DOLI-BIEN`, `DOLYC`, `EXPANDOL`, `MIGRAMOL`, `PARACETAL`, `ROSADOL`) pour lesquelles aucune notice individuelle n'est publiée dans les bases internationales (`BDPM`, `DailyMed`, `AFMPS`).
3. **Respect strict du principe anti-hallucination (« Rien n'est inventé ») :**  
   Conformément aux règles d'intégrité scientifique du projet, le script de construction (`construire.py`) n'associe une relation à un document que si le nom exact de la spécialité (`marque_brute`) figure dans le document. Attribuer la notice d'un médicament français (ex. `DOLIPRANE`) à une spécialité algérienne (ex. `DOLI-BIEN`) constituerait une erreur pharmaceutique majeure (excipients, présentations et conditions d'enregistrement distincts).

---

## 3. Répartition des 1 966 spécialités selon leur statut et leur couverture documentaire

| Statut dans le dictionnaire | Total spécialités | Avec document(s) | Sans document (Nomenclature seule) |
| :--- | :---: | :---: | :---: |
| `algerie:oui` | 870 | **870** (100 %) | 0 |
| `algerie:a_verifier` | 89 | **89** (100 %) | 0 |
| `algerie:non` | 18 | **18** (100 %) | 0 |
| `active` *(Nomenclature ANPP)* | 469 | 43 | **426** |
| `retire` *(Nomenclature ANPP)* | 365 | 20 | **345** |
| `non_renouvele` *(Nomenclature ANPP)* | 155 | 5 | **150** |
| **TOTAL `MARQUE_DE_DCI`** | **1 966** | **1 045** | **921** |

> **Traçabilité complète :** Chaque relation sans document dans `aretes.csv` conserve un pointeur explicite vers son origine exacte via la colonne `source` (ex. : `data/processed/dictionnaire_medicaments.csv:L42`), permettant de retrouver immédiatement la ligne correspondante dans la nomenclature et son statut réglementaire.

---

## 4. Pertinence et utilité opérationnelle de ces 921 entrées dans Pharmeazor

Bien qu'elles ne possèdent pas de notice individuelle, la conservation de ces 921 spécialités dans le graphe est indispensable au bon fonctionnement du système pharmaceutique :

* **Reconnaissance d'entités locales (NER) :** Permet d'identifier immédiatement toute spécialité algérienne saisie par un patient ou un pharmacien (ex. `DOLI-BIEN`) et de la relier à sa DCI, son dosage et sa forme galénique.
* **Accès indirect aux preuves cliniques via la DCI :** Par transitivité dans le graphe (`Spécialité → MARQUE_DE_DCI → DCI`), le moteur RAG accède à l'ensemble des documents cliniques et réglementaires associés à la substance active (contre-indications, posologie, interactions).
* **Calcul des équivalents thérapeutiques en Algérie :** Garantit la proposition d'alternatives commerciales réellement enregistrées sur le marché algérien en cas de rupture de stock d'une spécialité de référence.
* **Contrôle du statut réglementaire :** Permet de distinguer les spécialités actives (`426`) des spécialités retirées (`345`) ou non renouvelées (`150`) dans la nomenclature nationale.

---

### Conclusion du contrôle qualité

La structure du graphe est cohérente, sans doublon d'identifiant (`0` doublon sur `id`) ni erreur de comptage (`0` écart entre `len(doc_ids)` et `nb_docs` sur les 2 046 arêtes). Les **1 045 relations documentées** et les **921 relations issues de la nomenclature ANPP** sont toutes explicitement tracées vers leur source d'origine.