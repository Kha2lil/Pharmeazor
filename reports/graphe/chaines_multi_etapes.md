# Démonstration des chaînes multi-étapes sur le graphe Pharmeazor

Chaque requête traverse 3 à 4 relations du graphe (`Marque -> DCI -> Classe / CodeATC`) et croise le référentiel d'interactions.

### Chaîne 1 : Interaction entre deux marques commerciales (3 sauts)
**Question :** Y a-t-il une interaction entre les spécialités « BIPROTENS » et « AMLIBON » ?
**Chaîne multi-étapes :**
  1. [BIPROTENS] --(MARQUE_DE_DCI)--> [bisoprolol] (Identification DCI 1)
  2. [AMLIBON] --(MARQUE_DE_DCI)--> [amlodipine] (Identification DCI 2)
  3. [bisoprolol + amlodipine] --(INTERAGIT_AVEC)--> [À prendre en compte] (Vérification Thésaurus)
**Conclusion :** Oui : niveau « À prendre en compte » entre bisoprolol (BIPROTENS) et amlodipine (AMLIBON).

### Chaîne 2 : Substitution générique + contrôle d'interaction (4 sauts)
**Question :** Quels équivalents de « CLOFENAL » existent en Algérie et sont-ils compatibles avec « spironolactone » ?
**Chaîne multi-étapes :**
  1. [CLOFENAL] --(MARQUE_DE_DCI)--> [diclofénac (SOLUTION INJECTABLE IM 25MG/ML (75MG/3ML))] (Extraction DCI et forme)
  2. [diclofénac] --(EQUIVALENT_DE)--> [2 spécialité(s) active(s)] (Recherche équivalents actifs)
  3. [spironolactone] --(APPARTIENT_A_CLASSE)--> [Antihypertenseurs] (Classe du traitement associé)
  4. [diclofénac + spironolactone] --(CONTROLE_INTERACTION)--> [Précaution d'emploi] (Contrôle croisé)
**Conclusion :** Équivalents actifs : DICLOTHERA, VOLTAFENE. Statut avec spironolactone : Précaution d'emploi.

### Chaîne 3 : Exploration d'interaction par classe thérapeutique (3 sauts)
**Question :** Un patient sous « CLOFENAL » risque-t-il une interaction avec la classe « Antihypertenseurs » ?
**Chaîne multi-étapes :**
  1. [CLOFENAL] --(MARQUE_DE_DCI)--> [diclofénac] (DCI du traitement actuel)
  2. [Antihypertenseurs] --(APPARTIENT_A_CLASSE (entrant))--> [14 DCI] (Expansion de la classe)
  3. [diclofénac x 14 DCI] --(INTERAGIT_AVEC)--> [3 alerte(s)] (Croisement systématique)
**Conclusion :** 3 interaction(s) détectée(s) entre diclofénac et la classe Antihypertenseurs : hydrochlorothiazide (Précaution d'emploi), indapamide (Précaution d'emploi), spironolactone (Précaution d'emploi).

### Chaîne 4 : Recherche d'alternatives pharmacologiques (ATC) sûres (4 sauts)
**Question :** Quelles alternatives de même famille ATC que « ibuprofène » n'ont pas d'interaction connue avec « hydrochlorothiazide » ?
**Chaîne multi-étapes :**
  1. [ibuprofène] --(A_CODE_ATC)--> [M01AE01 (famille M01A)] (Extraction famille ATC)
  2. [M01A] --(MEME_FAMILLE_ATC)--> [6 DCI candidates] (DCI de même famille ATC)
  3. [Candidates vs hydrochlorothiazide] --(FILTRE_INTERACTION)--> [0 sûre(s) / 6 écartée(s)] (Filtrage des interactions)
**Conclusion :** Alternatives ATC (M01A) sans interaction répertoriée avec hydrochlorothiazide : aucune. Écartées : célécoxib (Précaution d'emploi), diclofénac (Précaution d'emploi), kétoprofène (Précaution d'emploi), méloxicam (Précaution d'emploi).
