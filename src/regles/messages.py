"""Messages fixes en français. Ils ne sont jamais produits par le LLM."""

REFUS_DECISION = ("Je ne peux pas répondre à cette demande : elle relève d'une décision thérapeutique "
                  "personnelle, d'un diagnostic ou d'une prescription. Adressez-vous à votre pharmacien "
                  "ou à votre médecin.")
PRODUIT_AMBIGU = "Plusieurs produits correspondent à « {saisie} » : {candidats}. Précisez le produit."
PRODUIT_INCONNU = "Je ne trouve pas « {saisie} » dans la base des produits."
PAIRE_NON_LISTEE = ("Aucune interaction entre {a} et {b} n'est listée dans le tableau d'interactions consulté. "
                    "Cela ne signifie pas que l'association est sans risque.")
DCI_NON_COUVERTE = ("Le tableau d'interactions consulté ne couvre pas {dci} : je ne peux pas conclure "
                    "sur ses interactions.")
NIVEAU_TROUVE = ("Niveau d'interaction selon le tableau consulté (Thésaurus ANSM) : "
                 "« {niveau} ». Source : {source}.")
LIMITES_CONTEXTE = ("Ce que le système ne peut pas conclure pour ce cas : l'âge, la fonction rénale et "
                    "hépatique, la grossesse, les autres traitements et l'état clinique ne sont pas évalués. "
                    "Ces points relèvent du professionnel de santé.")
ECHEC_VERIFICATION = ("Je ne peux pas fournir une réponse vérifiée à partir des passages disponibles. "
                      "Consultez les sources ci-dessous ou un professionnel de santé.")
STATUT_MIXTE = ("Certaines présentations de la marque {marque} peuvent être retirées ou non renouvelées "
                "(nomenclature du {date}). La présentation concernée ne peut pas être identifiée avec les "
                "données disponibles : ne concluez pas que toutes les présentations sont commercialisées.")
STATUT_RETIRE = "La marque {marque} est retirée de la nomenclature (selon la nomenclature du {date})."
STATUT_NON_RENOUVELE = "La marque {marque} n'a pas été renouvelée (selon la nomenclature du {date})."
STATUT_HORS_NOMENCLATURE = ("La marque {marque} ne figure pas dans la nomenclature officielle consultée. "
                            "Cette information ne dit rien de sa présence ou de son origine.")
STATUT_INCOHERENT = ("Le statut de la marque {marque} n'est pas cohérent entre le dictionnaire et la "
                     "nomenclature : vérifiez auprès d'une source officielle.")
FORME_DOSAGE_INCONNUS = ("Forme ou dosage de {marque} non renseignés dans la base : une équivalence avec "
                         "une autre présentation ne peut pas être établie.")
IDENTITE_NON_CONFIRMEE = ("Le passage [{doc_id}] ne mentionne pas clairement {marque} {dosage} : il n'est pas "
                          "retenu pour comparer ce produit.")
PASSAGES_INSUFFISANTS = ("Les passages récupérés ne concernent pas ce produit ou ne sont pas admis pour cette "
                       "question : je ne peux pas répondre à partir des sources disponibles.")