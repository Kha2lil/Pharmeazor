# Démonstration des chaînes multi-étapes sur le graphe Pharmeazor

Chaque requête traverse 3 à 4 relations du graphe (`Marque -> DCI -> Classe / CodeATC`) et croise le référentiel d'interactions.

=== Chaîne 1 : Interaction entre deux marques commerciales (3 sauts) ===
Question : Y a-t-il une interaction entre les spécialités « BIPROTENS » et « AMLIBON » ?
Trace des étapes :
  [1] Identification DCI 1 : BIPROTENS --(MARQUE_DE_DCI)--> bisoprolol [Sources: graphe.json (E01001)]
  [2] Identification DCI 2 : AMLIBON --(MARQUE_DE_DCI)--> amlodipine [Sources: graphe.json (E00879)]
  [3] Vérification Thésaurus : bisoprolol + amlodipine --(INTERAGIT_AVEC)--> À prendre en compte [Sources: data/processed/interactions_40.csv (Thésaurus) [BETA-BLOQUANTS DANS L'INSUFFISANCE CARDIAQUE / DIHYDROPYRIDINES]]
Relations utilisées : MARQUE_DE_DCI, INTERAGIT_AVEC
Documents utilisés : aucun document rattaché
Sources citées : graphe.json (E01001), graphe.json (E00879), data/processed/interactions_40.csv (Thésaurus) [BETA-BLOQUANTS DANS L'INSUFFISANCE CARDIAQUE / DIHYDROPYRIDINES]
Réponse : Oui : niveau « À prendre en compte » entre bisoprolol (BIPROTENS) et amlodipine (AMLIBON). [Sources : graphe.json (E01001), graphe.json (E00879), data/processed/interactions_40.csv (Thésaurus) [BETA-BLOQUANTS DANS L'INSUFFISANCE CARDIAQUE / DIHYDROPYRIDINES]]

=== Chaîne 2 : Substitution générique + contrôle d'interaction (4 sauts) ===
Question : Quels équivalents de « CLOFENAL » existent en Algérie et sont-ils compatibles avec « spironolactone » ?
Trace des étapes :
  [1] Extraction DCI et forme : CLOFENAL --(MARQUE_DE_DCI)--> diclofénac (SOLUTION INJECTABLE IM 25MG/ML (75MG/3ML)) [Sources: graphe.json (E00232)]
  [2] Recherche équivalents actifs : diclofénac --(EQUIVALENT_DE)--> 2 spécialité(s) active(s) [Sources: graphe.json (E00234), graphe.json (E00236)]
      ! Version/Conflit : Équivalent « DICLOFENAC VIATRIS » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « FLECTOR 1 POUR CENT » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC TEVA SANTE CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC ZENTIVA » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC EG LABO CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC REF » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENACTIGO 1 POUR CENT » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENE L.P. » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « FLECTOR » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « FLECTOREFFIGEL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENACTIGO 2 % INTENSE » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC EG » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC ZYDUS » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENOPHTA » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC BIOGARAN LP » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC VIATRIS SANTE » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC CRISTERS » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC BIOGARAN » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENPLAST » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC URGO » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC TEVA » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC TEVA CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC ARROW » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC BGR » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC SANDOZ » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC TEVA CLASSICS » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENSPE » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC VIATRIS LP » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « FLECTORTISSUGELEP » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC BGR CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC SANDOZ CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « ANTALCALM » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « VOLTARENACTIGO » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC CHEMINEAU » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « ENTALGINE » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « SOLARAZE » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC ARROW CONSEIL » exclu (statut nomenclature : « non précisé »)
      ! Version/Conflit : Équivalent « DICLOFENAC SODIUM SOLUTION [APOTEX CORP.] » exclu (statut nomenclature : « non précisé »)
  [3] Classe du traitement associé : spironolactone --(APPARTIENT_A_CLASSE)--> Antihypertenseurs [Sources: graphe.json (E00077)]
  [4] Contrôle croisé : diclofénac + spironolactone --(CONTROLE_INTERACTION)--> Précaution d'emploi [Sources: data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]]
Relations utilisées : MARQUE_DE_DCI, EQUIVALENT_DE, APPARTIENT_A_CLASSE, CONTROLE_INTERACTION
Documents utilisés : aucun document rattaché
Sources citées : graphe.json (E00232), graphe.json (E00234), graphe.json (E00236), graphe.json (E00077), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]
Alertes versions / conflits : Équivalent « DICLOFENAC VIATRIS » exclu (statut nomenclature : « non précisé ») | Équivalent « FLECTOR 1 POUR CENT » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC TEVA SANTE CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC ZENTIVA » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC EG LABO CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC REF » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENACTIGO 1 POUR CENT » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENE L.P. » exclu (statut nomenclature : « non précisé ») | Équivalent « FLECTOR » exclu (statut nomenclature : « non précisé ») | Équivalent « FLECTOREFFIGEL » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENACTIGO 2 % INTENSE » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC EG » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC ZYDUS » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENOPHTA » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC BIOGARAN LP » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC VIATRIS SANTE » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC CRISTERS » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC BIOGARAN » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENPLAST » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC URGO » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC TEVA » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC TEVA CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC ARROW » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC BGR » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC SANDOZ » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC TEVA CLASSICS » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENSPE » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC VIATRIS LP » exclu (statut nomenclature : « non précisé ») | Équivalent « FLECTORTISSUGELEP » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC BGR CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC SANDOZ CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « ANTALCALM » exclu (statut nomenclature : « non précisé ») | Équivalent « VOLTARENACTIGO » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC CHEMINEAU » exclu (statut nomenclature : « non précisé ») | Équivalent « ENTALGINE » exclu (statut nomenclature : « non précisé ») | Équivalent « SOLARAZE » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC ARROW CONSEIL » exclu (statut nomenclature : « non précisé ») | Équivalent « DICLOFENAC SODIUM SOLUTION [APOTEX CORP.] » exclu (statut nomenclature : « non précisé »)
Réponse : Équivalents actifs : DICLOTHERA, VOLTAFENE. Statut avec spironolactone : Précaution d'emploi. [Sources : graphe.json (E00232), graphe.json (E00234), graphe.json (E00236), graphe.json (E00077), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES] | Versions/Conflits : Équivalent « DICLOFENAC VIATRIS » exclu (statut nomenclature : « non précisé ») ; Équivalent « FLECTOR 1 POUR CENT » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC TEVA SANTE CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC ZENTIVA » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC EG LABO CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC REF » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENACTIGO 1 POUR CENT » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENE L.P. » exclu (statut nomenclature : « non précisé ») ; Équivalent « FLECTOR » exclu (statut nomenclature : « non précisé ») ; Équivalent « FLECTOREFFIGEL » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENACTIGO 2 % INTENSE » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC EG » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC ZYDUS » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENOPHTA » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC BIOGARAN LP » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC VIATRIS SANTE » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC CRISTERS » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC BIOGARAN » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENPLAST » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC URGO » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC TEVA » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC TEVA CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC ARROW » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC BGR » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC SANDOZ » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC TEVA CLASSICS » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENSPE » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC VIATRIS LP » exclu (statut nomenclature : « non précisé ») ; Équivalent « FLECTORTISSUGELEP » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC BGR CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC SANDOZ CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « ANTALCALM » exclu (statut nomenclature : « non précisé ») ; Équivalent « VOLTARENACTIGO » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC CHEMINEAU » exclu (statut nomenclature : « non précisé ») ; Équivalent « ENTALGINE » exclu (statut nomenclature : « non précisé ») ; Équivalent « SOLARAZE » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC ARROW CONSEIL » exclu (statut nomenclature : « non précisé ») ; Équivalent « DICLOFENAC SODIUM SOLUTION [APOTEX CORP.] » exclu (statut nomenclature : « non précisé »)]

=== Chaîne 3 : Exploration d'interaction par classe thérapeutique (3 sauts) ===
Question : Un patient sous « CLOFENAL » risque-t-il une interaction avec la classe « Antihypertenseurs » ?
Trace des étapes :
  [1] DCI du traitement actuel : CLOFENAL --(MARQUE_DE_DCI)--> diclofénac [Sources: graphe.json (E00232)]
  [2] Expansion de la classe : Antihypertenseurs --(APPARTIENT_A_CLASSE (entrant))--> 14 DCI [Sources: graphe.json (E00053), graphe.json (E00055), graphe.json (E00057), graphe.json (E00059), graphe.json (E00061), graphe.json (E00063), graphe.json (E00065), graphe.json (E00067), graphe.json (E00069), graphe.json (E00071), graphe.json (E00073), graphe.json (E00075), graphe.json (E00077), graphe.json (E00079)]
  [3] Croisement systématique : diclofénac x 14 DCI --(INTERAGIT_AVEC)--> 3 alerte(s) [Sources: data/processed/interactions_40.csv (Thésaurus), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]]
Relations utilisées : MARQUE_DE_DCI, APPARTIENT_A_CLASSE (entrant), INTERAGIT_AVEC
Documents utilisés : aucun document rattaché
Sources citées : graphe.json (E00232), graphe.json (E00053), graphe.json (E00055), graphe.json (E00057), graphe.json (E00059), graphe.json (E00061), graphe.json (E00063), graphe.json (E00065), graphe.json (E00067), graphe.json (E00069), graphe.json (E00071), graphe.json (E00073), graphe.json (E00075), graphe.json (E00077), graphe.json (E00079), data/processed/interactions_40.csv (Thésaurus), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]
Réponse : 3 interaction(s) détectée(s) entre diclofénac et la classe Antihypertenseurs : hydrochlorothiazide (Précaution d'emploi), indapamide (Précaution d'emploi), spironolactone (Précaution d'emploi). [Sources : graphe.json (E00232), graphe.json (E00053), graphe.json (E00055), graphe.json (E00057), graphe.json (E00059), graphe.json (E00061), graphe.json (E00063), graphe.json (E00065), graphe.json (E00067), graphe.json (E00069), graphe.json (E00071), graphe.json (E00073), graphe.json (E00075), graphe.json (E00077), graphe.json (E00079), data/processed/interactions_40.csv (Thésaurus), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]]

=== Chaîne 4 : Recherche d'alternatives pharmacologiques (ATC) sûres (4 sauts) ===
Question : Quelles alternatives de même famille ATC que « ibuprofène » n'ont pas d'interaction connue avec « hydrochlorothiazide » ?
Trace des étapes :
  [1] Extraction famille ATC : ibuprofène --(A_CODE_ATC)--> M01AE01 (famille M01A) [Sources: graphe.json (E00004)]
  [2] DCI de même famille ATC : M01A --(MEME_FAMILLE_ATC)--> 6 DCI candidates [Sources: graphe.json (E00006), graphe.json (E00008), graphe.json (E00010), graphe.json (E00014), graphe.json (E00016), graphe.json (E00018)]
  [3] Filtrage des interactions : Candidates vs hydrochlorothiazide --(FILTRE_INTERACTION)--> 0 sûre(s) / 6 écartée(s) [Sources: data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]]
Relations utilisées : A_CODE_ATC, MEME_FAMILLE_ATC, FILTRE_INTERACTION
Documents utilisés : aucun document rattaché
Sources citées : graphe.json (E00004), graphe.json (E00006), graphe.json (E00008), graphe.json (E00010), graphe.json (E00014), graphe.json (E00016), graphe.json (E00018), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]
Réponse : Alternatives ATC (M01A) sans interaction répertoriée avec hydrochlorothiazide : aucune. Écartées : diclofénac (Précaution d'emploi), kétoprofène (Précaution d'emploi), naproxène (Précaution d'emploi), méloxicam (Précaution d'emploi). [Sources : graphe.json (E00004), graphe.json (E00006), graphe.json (E00008), graphe.json (E00010), graphe.json (E00014), graphe.json (E00016), graphe.json (E00018), data/processed/interactions_40.csv (Thésaurus) [ANTI-INFLAMMATOIRES NON STEROIDIENS / DIURETIQUES]]
