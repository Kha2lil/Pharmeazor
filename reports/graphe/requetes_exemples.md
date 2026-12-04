# Requêtes d'exemple du graphe

Résultats produits par `python -m src.graphe.requetes` sur le graphe construit.

## Requête 1 — Toutes les marques d'une DCI : paracétamol

```
137 marques ; premières : ACETADOL, ALGIMOL, ALGIMOL ENFANT, ALGIMOL-PEDIATRIQUE, ALPHAMOL, ANTALGAN, ANTAMOL, ANTIDOL, ASITAMOL, CETALGINE … (+127)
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
10 équivalents : ANTALGAN, DOLICRANE, DOLYC, GEMAL, PACET, PARACETAL, PARACETAMOL IVAL, PARACETAMOL PHYSIOPHARM, PARALGAN, ROSADOL
```
