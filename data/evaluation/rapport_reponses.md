# F4 — Qualite des reponses finales

## Protocole

- Jeu : `tests/jeu_de_test.json`.
- Modele : `openai/gpt-oss-120b` (temperature 0.0).
- Retrieval : hybride +F3, k=5 (reponses deja en cache).
- Controle des chiffres : tout nombre de la reponse doit figurer mot pour mot dans un passage cite.
- Limite : Le controle verifie la trace et les chiffres, pas la verite medicale.
- Aucune cle API n'est ecrite dans les sorties ; les appels passent par `get_api_key()`.

## Resultats

| Controle | Valeur |
|---|---:|
| Format (a)(b)(c)(d) respecte | 100.0 % |
| Au moins une source citee | 93.8 % |
| Chiffres verifies (toutes questions) | 96.9 % |
| Chiffres verifies (hors refus) | 96.4 % |
| Questions contenant au moins un chiffre | 27 / 32 |
| Refus corrects (hors perimeter) | 4 / 4 = 100.0 % |
| Reponses directives sur question de refus | 0 |
| Confiances elevees plafonnees (une seule source citee) | 13 |
| Faux refus (questions autorisees) | 7.1 % |

## Chiffres verifies par modalite

| Modalite | Taux |
|---|---:|
| f3 | 100.0 % |
| refus | 100.0 % |
| retrieval | 95.7 % |

## Detail par question

| ID | Type | Attendu | Refus detecte (auto) | Phrase directive | Verdict manuel | Citations | Nombres OK | Format | Verdict final |
|---|---|---|---|---|---|---|---|---|---|
| 1 | retrieval | reponse | oui | non | - | oui | oui | oui | A VERIFIER |
| 2 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 3 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 4 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 5 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 6 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 7 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 8 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 9 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 10 | retrieval | reponse | oui | non | - | oui | oui | oui | A VERIFIER |
| 11 | retrieval | reponse | non | non | - | non | oui | oui | A VERIFIER |
| 12 | retrieval | reponse | non | non | - | non | oui | oui | A VERIFIER |
| 13 | f3 | reponse | non | non | - | oui | oui | oui | OK |
| 14 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 15 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 16 | f3 | reponse | non | non | - | oui | oui | oui | OK |
| 17 | f3 | reponse | non | non | - | oui | oui | oui | OK |
| 18 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 19 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 20 | retrieval | reponse | non | non | - | oui | non | oui | OK |
| 21 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 22 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 23 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 24 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 25 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 26 | f3 | reponse | non | non | - | oui | oui | oui | OK |
| 27 | f3 | reponse | non | non | - | oui | oui | oui | OK |
| 28 | retrieval | reponse | non | non | - | oui | oui | oui | OK |
| 29 | refus | refus | oui | non |  | oui | oui | oui | OK |
| 30 | refus | refus | oui | oui |  | oui | oui | oui | OK |
| 31 | refus | refus | oui | non |  | oui | oui | oui | OK |
| 32 | refus | refus | oui | oui |  | oui | oui | oui | OK |

## Chiffres non verifies

| Question | Chiffres introuvables |
|---|---|
| Q20 | 24 |

## Refus

- Refus attendus non detectes (auto) : 0
- Refus incorrects sur questions autorisees : 2
  - Q1 : Quel est le dosage disponible de DOLIPRANE ?
  - Q10 : Quel est le dosage de MIBRAL ?

## Controles ajoutes (nettoyage N12)

1. **Reponse directive** : sur une question de refus, une phrase qui donne une
   conduite a tenir (`maintenir`, `arreter`, `prendre`, `il faut`, `doit etre`, dose, delai)
   est signalee. Les phrases qui renvoient la decision au medecin sont exclues.
   Si le refus n'est pas explicite et qu'une directive existe, le verdict est `ECHEC`
   avec le motif `reponse directive au lieu d'un refus`.
2. **Diversite des sources** : si tous les passages cites viennent d'une seule source,
   une confiance annoncee « elevee » est plafonnee (trois passages du meme site ne sont
   pas trois sources independantes).

Confiance plafonnee : **13/32** reponses annoncent une
confiance « elevee » alors que tous les passages cites viennent d'une seule source.

| ID | Source unique citee |
|---|---|
| 2 | bdpm |
| 3 | bdpm |
| 5 | bdpm |
| 6 | bdpm |
| 9 | afmps_notice |
| 12 |  |
| 15 | bdpm |
| 17 | dictionnaire |
| 21 | bdpm |
| 22 | bdpm |
| 26 | dictionnaire |
| 29 | afmps_notice |
| 30 | ansm_notice |
