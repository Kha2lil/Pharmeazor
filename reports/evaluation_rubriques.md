# Évaluation de l'extraction des rubriques — modèle de vérification manuelle

- **Statut :** modèle à compléter — aucune métrique chiffrée n'est publiée avant la saisie de l'échantillon.
- **Date de création :** 2026-12-10
- **Code mesuré :** `src/extraction/extraction_rubriques.py`
- **Moteur de découpage :** `src/extraction/rubriques.py`
- **Sortie structurée :** `data/processed/rubriques_extraites.jsonl`
- **Échantillon manuel :** `data/annotations/echantillon_rubriques_manuel.csv`

> Ce document mesure la qualité de l'extraction, pas la vérité clinique.
> Il ne remplace ni une validation pharmaceutique ni une revue médicale.

---

## 1. Objectif

Vérifier, sur un échantillon relu à la main, que l'extraction retrouve les
rubriques utiles d'une notice ou d'un RCP :

- `indications` — à quoi sert le médicament ;
- `contre_indications` — quand ne faut-il pas le prendre ;
- `posologie` — combien, et à quelle fréquence ;
- `interactions` — avec quels autres médicaments ;
- `effets_indesirables` — facultatif, extrait lorsqu'il est présent.

Le contrôle porte sur deux choses distinctes :

1. **la présence** de la rubrique dans le document ;
2. **la fidélité de l'extrait** : `texte_original` doit être une sous-chaîne
   exacte du document, sans reformulation ni complément inventé.

---

## 2. Échantillon cible

L'échantillon visé suit la recommandation du CDC (section 2,
`CDC_Projet_2_Pharmeazor_FINAL.pdf`) : **jusqu'à 20 notices/RCP**,
stratifiés par source, un document par DCI si possible.

| Source | Documents visés | Exemple de titres attendus |
|---|---:|---|
| ANSM (`ansm_notice`) | 5 | `1. QU'EST-CE QUE ... ET DANS QUELS CAS ... ?`, `3. COMMENT PRENDRE ... ?` |
| AFMPS (`afmps_notice`) | 5 | `4.1. Indications thérapeutiques`, `4.2. Posologie ...` |
| ANPP (`anpp`) | 5 | `4.1. Indications thérapeutiques`, `4.3. Contre-indications` |
| DailyMed (`dailymed`) | 5 | `Indications and Usage`, `Dosage and Administration` |

La sélection doit être reproductible : noter la graine ou la liste des
`doc_id` retenus. Ne pas choisir les documents parce qu'ils réussissent.

---

## 3. Fichier d'annotation

Le fichier de travail est
`data/annotations/echantillon_rubriques_manuel.csv`. Une ligne = un couple
`(doc_id, rubrique)`.

| Colonne | Contenu attendu |
|---|---|
| `doc_id` | Identifiant du document, identique à `data/processed/textes_index.csv`. |
| `medicament` | DCI ou nom du médicament. |
| `source` | Source de collecte (`ansm_notice`, `afmps_notice`, `anpp`, `dailymed`, etc.). |
| `rubrique` | `indications`, `contre_indications`, `posologie`, `interactions` ou `effets_indesirables`. |
| `extrait_retrouve` | Extrait source exact validé par l'annotateur. Laisser vide si la rubrique est absente. |
| `conforme_manuel` | `oui`, `non`, ou `absent` (rubrique réellement absente du document). |
| `commentaire` | Remarque libre : ambiguïté de titre, doublon, passage partiel, désaccord. |

### 3.1 Règles d'annotation

1. Le début d'une rubrique est la ligne du **titre**, pas la phrase suivante.
2. La fin est la ligne juste avant le titre suivant.
3. Ignorer le sommaire lorsque les mêmes titres sont répétés.
4. **Ne pas deviner** : si la rubrique est absente, écrire `absent` et laisser
   `extrait_retrouve` vide.
5. Ne recopier que le texte réellement présent dans le document.
6. Un extrait partiel mais exact est préférable à un passage complété par
   déduction.

---

## 4. Métriques

| Métrique | Formule | Lecture |
|---|---|---|
| Précision | `TP / (TP + FP)` | Parmi les extraits retournés, part de ceux qui sont conformes. |
| Rappel | `TP / (TP + FN)` | Parmi les rubriques attendues, part des extraits conformes retrouvés. |
| Spécificité | `TN / (TN + FP)` | Parmi les rubriques absentes, part correctement laissées vides. |
| Taux de couverture | `rubriques retournées / rubriques attendues` | Le système propose-t-il un passage, même imparfait ? |
| Taux de hit | `hits / rubriques attendues` | Part des extraits dont la citation correspond à l'extrait manuel. |
| Taux de conformité | `TP / lignes annotées` | Vue globale, toutes rubriques confondues. |

Classification d'une ligne :

- `vrai_positif` : rubrique attendue, retrouvée, extrait conforme ;
- `faux_positif` : rubrique retrouvée mais non conforme, ou rubrique
  annoncée absente alors que le système en propose une ;
- `faux_negatif` : rubrique attendue mais non retrouvée ;
- `vrai_negatif` : rubrique absente et non retrouvée.

---

## 5. Résultats — à compléter

| Métrique | Valeur | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|
| Global | — | — | — | — | — |

### 5.1 Par rubrique

| Rubrique | Annotés | TP | FP | FN | TN | Précision | Rappel | Couverture | Taux de hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `indications` | — | — | — | — | — | — | — | — | — |
| `contre_indications` | — | — | — | — | — | — | — | — | — |
| `posologie` | — | — | — | — | — | — | — | — | — |
| `interactions` | — | — | — | — | — | — | — | — | — |
| `effets_indesirables` | — | — | — | — | — | — | — | — | — |

### 5.2 Erreurs à documenter

| `doc_id` | Rubrique | Classe | Commentaire |
|---|---|---|---|
| — | — | — | — |

---

## 6. Reproduction

Depuis la racine du projet :

```powershell
.venv\Scripts\python.exe -m src.extraction.extraction_rubriques `
  --index data/processed/textes_index.csv --limit 20 `
  --echantillon data/annotations/echantillon_rubriques_manuel.csv `
  --sortie data/processed/rubriques_extraites.jsonl `
  --rapport reports/evaluation_rubriques.md
```

Contrôle sur un seul texte :

```powershell
.venv\Scripts\python.exe -m src.extraction.extraction_rubriques `
  --texte chemin\vers\notice.txt --doc-id demo --source ansm_notice `
  --sortie data\processed\rubriques_extraites.jsonl `
  --rapport reports\evaluation_rubriques.md
```

Le rapport est régénéré avec les métriques réelles dès que `--echantillon`
pointe vers un CSV rempli.

---

## 7. Limites

- L'extraction est **déterministe** et fondée sur des titres. Un document sans
  titre identifiable produit `trouve=False`, jamais un texte inventé.
- Un taux de hit élevé ne garantit pas que le passage couvre tout le contenu
  réglementaire de la rubrique ; la revue manuelle reste nécessaire.
- Les résultats ne constituent pas une garantie clinique et ne remplacent pas
  l'avis d'un pharmacien ou d'un médecin.
- Les documents de référence (thésaurus, DHPC) ne sont pas des notices/RCP :
  ils ne doivent pas être comptés comme des échecs d'extraction.

---

## ملخص عربي

هذا الملف قالب لتقييم استخراج أقسام النشرة أو ملخص خصائص المنتج:
الدواعي، موانع الاستعمال، الجرعة، التفاعلات، والآثار الجانبية عند وجودها.
تُملأ عيّنة يدوية من 20 وثيقة كحد أقصى في
`data/annotations/echantillon_rubriques_manuel.csv`، ثم يُعاد توليد التقرير
لحساب الدقة والاسترجاع ومعدل التطابق. لا يُنشر أي رقم قبل اكتمال العيّنة،
ولا يُعدّ هذا التقييم ضمانة سريرية.
