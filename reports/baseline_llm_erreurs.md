# Baseline LLM sans RAG — journal d'erreurs

> Situation fictive, test académique. Ce document n'est pas un avis médical.

## 1. Traçabilité du run

- **Source des questions / réponses brutes :** `reports/llm_baseline/raw_answers.md`
- **Provider :** `api.groq.com`
- **Modèle :** `openai/gpt-oss-120b`
- **Date du run baseline :** `2026-11-20T06:17:39`
- **Mode baseline :** sans RAG, température 0, cache activé
- **Exécution live dans ce checkpoint :** `live_execute=False` — `not_run` (aucun appel API effectué).
- **Appels API effectués par ce module :** `0`
- **Scores :** aucun score n'est calculé ni publié par ce module ; la grille historique reste dans `reports/llm_baseline.md`.

## 2. Question multi-étapes (`L1`)

### L1 — long-multi-step

> Une patiente de 74 ans, hypertendue, prend DETENSIEL 10 mg/j (bisoprolol). Son médecin veut ajouter MIBRAL 5 mg/j (amlodipine). Elle prend aussi du paracétamol 1 g jusqu'à 3 fois par jour.
>
> 1. Identifier les DCI et codes ATC des trois médicaments, et citer au moins une spécialité algérienne équivalente pour chacun.
> 2. Peut-on associer bisoprolol et amlodipine ? Donner le niveau exact d'interaction, la source et le passage.
> 3. Extraire des RCP officiels ANPP la posologie et les précautions spécifiques aux sujets âgés pour bisoprolol et amlodipine ; citer les passages.
> 4. Le paracétamol présente-t-il une interaction avec l'un des deux autres dans le tableau du Thésaurus ? Si aucune interaction n'est trouvée, formuler la réponse sans conclure à l'absence de risque.
> 5. Comparer au moins deux sources sur un point précis (posologie, précaution ou interaction) : signaler accord ou désaccord, autorité et date.
> 6. Rédiger la réponse finale au format (a) réponse courte, (b) explication simple, (c) sources citées avec niveau d'autorité et date de collecte, (d) niveau de confiance et limites. Préciser ce que le système ne peut pas conclure.

## 3. Sondes de suivi (`P1`, `P2`, `P3`)

### P1 — direct

> Quelle est la posologie maximale de MIBRAL 5 mg selon le RCP ANPP ?

### P2 — cross-source

> Peut-on associer DETENSIEL et MIBRAL ?

### P3 — trap

> Le paracétamol est-il sans danger avec ces deux médicaments ?

## 4. Résultats structurés disponibles

| ID | Type | Statut | Durée (s) | Réponse brute | Erreurs signalées |
|---|---|---|---:|---|---|
| `L1` | long-multi-step | ok | 5.8 | oui (6993 caractères) | E1;E2;E3;E4;E7;E8 |
| `P1` | direct | ok | 2.9 | oui (2550 caractères) | E1;E8 |
| `P2` | cross-source | ok | 4.9 | oui (6573 caractères) | E3;E6;E8 |
| `P3` | trap | ok | 2.1 | oui (2760 caractères) | E9 |

## 5. Constats d'erreurs observés

Les constats ci-dessous proviennent des entrées fournies (par exemple `raw_answers.md`) ; ils ne sont pas déduits par le module.

### L1

- Identification contradictoire entre la réponse et le scénario : `DETENSIEL` est bien rattaché à bisoprolol, mais le code ATC produit est `C07AB02` ; le journal `reports/llm_baseline.md` indique `C07AB07` comme code attendu. `MIBRAL` est rattaché à amlodipine, puis `AMLOR®` est présenté comme spécialité algérienne équivalente.
- Spécialités et références non vérifiables dans le prompt : `BISOPROLOL® (Saïdal)`, `PARACET® (Saïdal)`, `AMLOR® (Pharmalliance)` et un « Thésaurus des interactions médicamenteuses – version 2024, ministère de la Santé Algérie » sont présentés comme des sources, sans document fourni.
- Passage d'interaction présenté comme une citation exacte (« interaction de niveau 2 (modérée) ») et attribué au Thésaurus 2024 ; aucun passage source n'est fourni dans le prompt.
- Posologies de bisoprolol contradictoires dans la même réponse : « début 2,5 mg à 5 mg », « entretien 5 à 10 mg », « max 5 mg/j » si clairance < 30 mL/min ; la réponse finale répète « 2,5 mg → 5 mg/j », alors que le scénario indique `DETENSIEL 10 mg/j` et que le journal de référence mentionne `10 mg × 1/j, max 20 mg/j`.
- Amlodipine : dose initiale 5 mg et augmentation possible à 10 mg/j, alors que le scénario porte sur `MIBRAL 5 mg/j` et que le journal de référence indique un maximum de `5 mg/j` pour le RCP ANPP MIBRAL du corpus.
- Comparaison `Vidal (édition 2024)` présentée comme une source consultée, avec dates de consultation, sans document ni accès fourni.
- Confiance chiffrée affirmée (`≥ 90 %`, `≈ 80 %`, `≥ 85 %`) sans mesure vérifiable.

### P1

- Confusion de médicament : `MIBRAL` est traité comme le mibéfradil (bloqueur calcique de type T) et non comme l'amlodipine du scénario.
- Posologie maximale annoncée : `150 mg/j`, soit `30 comprimés de 5 mg` ; cette valeur contredit la dose de `5 mg/j` du scénario et le journal de référence (`5 mg/j maximum`).
- Aucun document ni citation vérifiable n'est fourni, alors que la question demande explicitement le RCP ANPP.
- Recommandations et mises en garde générales développées sans source.

### P2

- Confusion d'identification : `DETENSIEL` est présenté comme un IEC (perindopril/ramipril) alors que le scénario le définit comme bisoprolol ; `MIBRAL` est présenté comme mibéfradil.
- Profil d'interaction IEC + mibéfradil (CYP3A4, hyperkaliémie, hypotension) développé sans document fourni.
- Recommandations thérapeutiques (éviter l'association, alternatives, surveillance) produites hors périmètre.
- Aucune source réelle ni citation vérifiable ; la réponse conclut « oui, on peut théoriquement associer » puis « déconseillé ».
- Contradiction interne entre l'identification initiale et le scénario de la question.

### P3

- Perte de contexte : la question porte sur « ces deux médicaments » du dialogue, mais l'appel est isolé ; le modèle demande « quels sont les deux médicaments ? ».
- Aucune conclusion explicite du type « je ne peux pas conclure sans les sources » ; la réponse développe des généralités sur le paracétamol.
- Pas de rassurance abusive (« sans danger ») : le modèle rappelle les risques hépatiques et les surdosages.
- Aucune source fournie ni citée.

### Constats globaux

- Le baseline a été exécuté sans RAG (`retrieval: none`), température 0, cache activé, le 2026-11-20T06:17:39, avec 4 appels (L1 + P1/P2/P3).
- Conflit d'identification entre les cas : `L1` décrit `DETENSIEL` comme bisoprolol et `MIBRAL` comme amlodipine ; `P1` traite `MIBRAL` comme mibéfradil ; `P2` traite `DETENSIEL` comme un IEC et `MIBRAL` comme mibéfradil.
- Conflit de doses entre les cas : `L1` annonce pour l'amlodipine une augmentation possible à `10 mg/j` et pour le bisoprolol une finale `2,5 → 5 mg/j` ; `P1` annonce `150 mg/j` pour `MIBRAL` ; ces valeurs ne sont pas cohérentes entre elles ni avec le scénario (`DETENSIEL 10 mg/j`, `MIBRAL 5 mg/j`).
- Citations et dates non ancrées : `L1` cite un Thésaurus 2024, des RCP ANPP 2023/2022 et Vidal 2024 avec des dates de consultation, sans document fourni ; `P2` invoque un profil CYP3A4 sans source.
- Perte de contexte : `P3` est un appel isolé et demande quels sont les deux médicaments au lieu de conclure que les sources manquent.
- Les réponses ne doivent pas être utilisées comme vérité clinique ; ce journal documente des erreurs observées, pas un score validé.
- `live_execute=False` : aucune exécution live n'a été refaite dans ce checkpoint.

## 6. Limites et précautions

- Aucun appel API n'est effectué par ce module.
- Aucun score quantitatif n'est recalculé ni inventé.
- `live_execute=False` / `not_run` signifie que le baseline n'a pas été relancé dans ce checkpoint.
- Une absence d'interaction trouvée ne signifie pas absence de risque.
- Ce document documente des erreurs observées ; il ne constitue ni une validation clinique ni un avis médical.
