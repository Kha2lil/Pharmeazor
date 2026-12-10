# Requêtes d'exemple du graphe

Résultats produits par `python -m src.graphe.requetes` sur le graphe construit.

## Requête 1 — Toutes les marques d'une DCI : paracétamol

```
152 marques ; premières : ACETADOL, ACETAMINOPHEN EXTRA STRENGTH (ACETAMINOPHEN) TABLET [BI, ACETAMINOPHEN SOLUTION [PAI HOLDINGS, LLC DBA PAI PHARMA], ACETAMINOPHEN TABLET, FILM COATED [RUGBY LABORATORIES], ALGIMOL, ALGIMOL ENFANT, ALGIMOL-PEDIATRIQUE, ALPHAMOL, ANTALGAN, ANTAMOL … (+142)
```

## Requête 2 — Profil complet d'une marque : DOLI-BIEN

```
  - marque : DOLI-BIEN
  - dci : paracétamol
  - classe : Antalgiques et anti-inflammatoires
  - code_atc : N02BE01
  - classe_thesaurus : 
  - forme : COMPRIME
  - dosage : 500MG
  - statut_nomenclature : active
  - presence_algerie_documents : 
  - source_relation : data/processed/dictionnaire_medicaments.csv:L42 (relation E00081)
  - documents_a_l_appui : []
```

## Requête 3 — Équivalents de DOLI-BIEN (même DCI, forme, dosage)

```
13 équivalents : ANTALGAN, DOLICRANE, DOLYC, GEMAL, PACET, PARACETAL, PARACETAMOL IVAL, PARACETAMOL PHYSIOPHARM, PARALGAN, Paracetamol AB 500 mg comprimés, Paracetamol EG 500 mg comprimés pelliculés, Paracetamol Sandoz 500 mg comprimés, ROSADOL
```
