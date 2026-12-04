# Jeu de 15 questions neuves

Les réponses sont calculées par le graphe. Elles doivent être validées par l'équipe avant d'être utilisées comme référence.

| N° | Niveau | Question | Réponse du graphe | Chemin parcouru |
|---|---|---|---|---|
| 1 | Directe | Combien de marques sont rattachées à la DCI paracétamol ? | 137 marques | Marque -MARQUE_DE_DCI-> DCI |
| 2 | Directe | Quelle est la classe du projet de la DCI amlodipine ? | Antihypertenseurs | DCI -APPARTIENT_A_CLASSE-> Classe |
| 3 | Directe | Quel code ATC est associé à la DCI bisoprolol ? | C07AB07 | DCI -A_CODE_ATC-> CodeATC |
| 4 | Directe | Quelle est la DCI de la marque EFFERALGAN ? | paracétamol | Marque -MARQUE_DE_DCI-> DCI |
| 5 | Directe | Quelle est la valeur classe_thesaurus renseignée pour la DCI ramipril ? | MEDICAMENTS ABAISSANT LA PRESSION ARTERIELLE | DCI (propriété classe_thesaurus) |
| 6 | Directe | Quelles marques de la DCI ibuprofène sont à l'état « active » dans la nomenclature ? | 39 : ADFEN, ADVIFEN, ALGIFEN, ANTALFEN, ARDIL, BUTAFEN, BUTAFEN LP, CALMOFEN, GELFEN 5%, HUBIFEN … (+29) | Marque (statut_nomenclature) -> DCI |
| 7 | Croisée | Combien de marques sont rattachées à la classe « Antibiotiques » ? | 629 marques | Classe <- DCI <- Marque |
| 8 | Croisée | Combien de marques sont rattachées à la classe « Antihypertenseurs » ? | 353 marques | Classe <- DCI <- Marque |
| 9 | Croisée | Combien de marques sont signalées comme présentes en Algérie dans le dictionnaire ? | 683 marques | Propriété Marque (presence_algerie_documents) |
| 10 | Croisée | Combien de marques ont une équivalence (même DCI, forme et dosage renseignés) ? | 716 marques | MARQUE_DE_DCI + forme + dosage |
| 11 | Croisée | Quelle(s) DCI a/ont le plus grand nombre de marques, et combien ? | diclofénac (143 marques chacune) | DCI <- MARQUE_DE_DCI |
| 12 | Qualité | Combien de DCI ont un code ATC commençant par la lettre C ? | 14 DCI | DCI -A_CODE_ATC-> CodeATC |
| 13 | Qualité | Combien de DCI n'ont pas de valeur classe_thesaurus renseignée ? | 18 DCI : acide acétylsalicylique, amoxicilline, amoxicilline + acide clavulanique, azithromycine, céfixime, ceftriaxone, céfuroxime, ciprofloxacine, clarithromycine, clindamycine, cotrimoxazole (sulfaméthoxazole + triméthoprime), doxycycline, gentamicine, lévofloxacine, métronidazole, néfopam, paracétamol, paracétamol + codéine | DCI (propriété classe_thesaurus vide) |
| 14 | Qualité | Combien de marques n'ont ni forme ni dosage renseigné ? | 499 marques | Propriétés Marque vides |
| 15 | Qualité | Combien de marques n'ont aucune correspondance documentaire trouvée dans l'index actuel pour leur relation avec la DCI ? | 937 marques | MARQUE_DE_DCI sans doc_ids |
