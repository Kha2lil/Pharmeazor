"""Orchestrateur : portée -> identité -> pre-validation -> LLM -> post-validation -> réponse.

Le LLM rédige la réponse à partir des passages admis. Le code impose les faits qu'il ne doit
pas écrire (niveau d'interaction, mention « non listée », limites du contexte patient, sources,
équivalents enregistrés en Algérie) et vérifie la réponse avant affichage.
"""
from dataclasses import dataclass, field
from pathlib import Path
import re

from . import citations, equivalents as eq_mod, identite, interactions, messages as m, portee as portee_mod
from . import precedence, prevalidation, produit, statut, unites
from .resultat import AVERTISSEMENT, BLOQUANT
from .texte import cle

CONTRAINTES = (
    "\n\nContraintes Pharmeazor (appliquées par le système) :\n"
    "- Cite chaque phrase contenant un nombre ou une unité avec des crochets carrés ASCII exacts [doc_id] "
    "(sans espace intérieur, jamais 【...】) dans la même phrase, y compris dans la section (c).\n"
    "- Ne répète aucun nombre avec unité dans la section (d).\n"
    "- N'écris un nombre avec son unité que s'il figure tel quel dans un passage cité.\n"
    "- N'indique aucun niveau d'interaction : il est fourni par le système à partir du tableau.\n"
    "- N'écris jamais « sans risque », « aucun risque » ou « sans danger ».\n"
    "- Ne prescris pas et ne diagnostique pas."
)
CONTRAINTE_PATIENT = ("\n- Ce cas comporte des éléments de contexte patient : ne conclus pas à une dose "
                      "individuelle ni à une adaptation pour cette personne.")


@dataclass
class Donnees:
    dico: list
    lignes: list
    nomenclature: dict
    date_nomenclature: str
    max_regenerations: int
    documents: dict
    rubriques_dir: object
    graphe_dir: object = None

    @classmethod
    def charger(cls, chemin_config=None, racine=None):
        from . import corpus, reglages
        cfg = reglages.charger(chemin_config, racine)
        r = cfg["regles"]
        nomenclature, date = statut.lire_nomenclature(r["nomenclature_xlsx"])
        graphe_dir = Path(cfg["racine"]) / "data" / "processed" / "graphe"
        return cls(identite.charger_dictionnaire(r["dictionnaire_csv"]),
                   interactions.charger(r["interactions_csv"]),
                   nomenclature, date, int(r["max_regenerations"]),
                   corpus.charger_documents(r["documents_csv"]), r["rubriques_dir"],
                   graphe_dir if graphe_dir.exists() else None)


@dataclass
class Reponse:
    statut: str                       # ok | refus | clarification | inconnu | insuffisant | bloque
    texte: str
    constats: list = field(default_factory=list)
    avertissements: list = field(default_factory=list)
    appels_llm: int = 0
    sources: list = field(default_factory=list)


def _passages_prompt(passages):
    return [{"doc_id": p.doc_id, "texte": p.texte, "autorite": p.autorite, "date_collecte": p.date_collecte}
            for p in passages.values()]


def _valider(texte, passages, ident, nature, etat_inter, ident2=None):
    cites = citations.citations(texte)
    textes = [passages[d].texte for d in cites if d in passages]
    medicament = "" if (ident2 and ident2.ok) else (ident.dci if (ident and ident.ok) else "")
    constats = []
    constats += citations.verifier_citations(texte, passages, medicament, nature)
    constats += [
        citations.Constat("R3", BLOQUANT, f"Information chiffrée non citée : « {phrase[:80]}… »")
        for phrase in citations.affirmations_sans_citation(texte)
    ]
    constats += unites.verifier_unites(texte, textes)
    constats += interactions.verifier_niveau(texte, etat_inter)
    constats += interactions.verifier_reassurance(texte)
    if ident and ident.ok and not (ident2 and ident2.ok):
        constats += produit.verifier_produit(ident, textes)
    return constats


def _texte_interaction(etat, dci_1, dci_2):
    if etat.code == "trouve":
        return m.NIVEAU_TROUVE.format(niveau=etat.niveau, source="interactions_40.csv")
    if etat.code == "non_listee":
        return m.PAIRE_NON_LISTEE.format(a=dci_1, b=dci_2)
    return m.DCI_NON_COUVERTE.format(dci=", ".join(etat.non_couvertes))


def _lignes_sources(cites, passages):
    out = []
    for d in cites:
        p = passages.get(d)
        if p:
            out.append(f"[{d}] {p.source} (autorité {p.autorite}, collecté le {p.date_collecte})")
    return out


def _question_demande_equivalents(question):
    q = cle(question)
    return bool(re.search(r"\b(equivalent|equivalents|generique|generiques|remplacer|rupture|substituer|alternative)\b", q))


def _reponse_sans_information(texte_llm: str) -> bool:
    """Détecte si le LLM indique explicitement que les passages ne contiennent pas l'information demandée."""
    t = cle(texte_llm.split("\n")[0])
    motifs_absence = (
        "ne contiennent aucune information",
        "ne contient aucune information",
        "aucune information sur",
        "aucune mention",
        "pas d'information",
        "pas d information",
        "ne permettent pas de conclure",
        "ne permet pas de conclure",
        "non mentionne dans les passages",
        "ne figure pas dans les passages",
    )
    return any(motif in t for motif in motifs_absence)


def _generer_refus_contextuel(question, portee, llm):
    """Génère un refus poli et adapté au contexte de la question via le LLM."""
    raison = getattr(portee, "raison", "") or ""
    system_prompt = (
        "Tu es Pharmeazor, un assistant pharmaceutique strictement limité aux informations "
        "réglementaires sur les médicaments (posologies officielles, interactions médicamenteuses, "
        "et équivalents enregistrés en Algérie).\n"
        "La question de l'utilisateur est HORS PÉRIMÈTRE et doit être refusée.\n"
        "Règles impératives pour ta réponse :\n"
        "1. Adapte ton refus à la nature exacte de la question :\n"
        "   - Si la question n'a aucun rapport avec la santé ou les médicaments (ex: météo, sport, "
        "cuisine, code, culture générale), explique simplement et poliment que tu es un assistant "
        "pharmaceutique spécialisé uniquement dans les médicaments et que tu ne peux pas répondre à ce sujet. "
        "NE DIS PAS de consulter un médecin dans ce cas.\n"
        "   - Si la question demande un diagnostic médical, une prescription, un avis clinique personnel "
        "ou une décision thérapeutique (ex: symptômes, traitement d'une maladie, arrêt de traitement), "
        "explique avec bienveillance que tu ne peux ni diagnostiquer ni prescrire, et recommande de "
        "consulter un médecin ou un pharmacien.\n"
        "2. Réponds dans la même langue que la question (français par défaut).\n"
        "3. Sois bref (2 à 3 phrases maximum), clair, professionnel et ne donne AUCUNE information médicale ou posologique."
    )
    user_msg = f"Question : {question}" + (f"\n(Indice système : {raison})" if raison else "")
    try:
        reponse = llm([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ])
        if reponse and reponse.strip():
            return reponse.strip()
    except Exception:
        pass
    return m.REFUS_DECISION


def _formater_reponse_cdc(reponse_courte, explication_llm, sources_lignes, avertissements,
                          contexte_patient, notes_sources):
    """Assemble la réponse finale selon les 4 sections imposées par le CDC : (a), (b), (c), (d)."""
    sec_a = f"(a) Réponse courte : {reponse_courte}"
    sec_b = f"(b) Explication détaillée :\n{explication_llm}"
    sec_c = "(c) Sources :\n" + ("\n".join(sources_lignes) if sources_lignes else "Nomenclature officielle / base interne.")

    limites = []
    if avertissements:
        limites.extend(f"Avertissement : {a}" for a in avertissements)
    if notes_sources:
        limites.extend(notes_sources)
    if contexte_patient:
        limites.append(m.LIMITES_CONTEXTE)

    niveau_conf = "modérée (sources étrangères uniquement)" if notes_sources else "élevée (sources vérifiées)"
    if avertissements:
        niveau_conf = "à vérifier avec vigilance (voir avertissements)"

    sec_d_lignes = [f"(d) Niveau de confiance et limites : Confiance {niveau_conf}."]
    if limites:
        sec_d_lignes.extend(limites)
    sec_d = "\n".join(sec_d_lignes)

    return "\n\n".join([sec_a, sec_b, sec_c, sec_d])


def repondre(question, passages, donnees, *, produit_saisi=None, autre_produit=None,
             nature="posologie", llm=None, constructeur=None):
    """Répond à une question. `passages` : {doc_id: Passage} renvoyés par le RAG."""
    if llm is None:
        from src.llm.client import chat
        llm = lambda msgs: chat(msgs, objet="pharmeazor-regles")  # noqa: E731
    if constructeur is None:
        from src.rag.prompt import construire as constructeur  # noqa: F811

    portee = portee_mod.classer(question)
    if portee.code == "refus":
        msg_refus = _generer_refus_contextuel(question, portee, llm)
        return Reponse("refus", msg_refus, appels_llm=1)

    if autre_produit and nature == "posologie":
        nature = "interaction"

    avertissements = []
    ident = None
    etat_marque = None
    bloc_equivalents = ""

    if produit_saisi:
        ident = identite.identifier(produit_saisi, donnees.dico)
        if ident.statut == "ambigu":
            return Reponse("clarification", m.PRODUIT_AMBIGU.format(
                saisie=produit_saisi, candidats=", ".join(ident.candidats)))
        if ident.statut == "inconnu":
            return Reponse("inconnu", m.PRODUIT_INCONNU.format(saisie=produit_saisi))
        etat_marque = statut.etat_marque(ident.marque, ident.statut_dico, donnees.nomenclature, donnees.date_nomenclature)
        if etat_marque.message:
            avertissements.append(etat_marque.message)

        # Recherche déterministe des équivalents si demandés ou si le médicament est retiré/non renouvelé
        if _question_demande_equivalents(question) or nature == "equivalents" or (
            etat_marque and etat_marque.code in {"retire", "non_renouvele"}
        ):
            eqs = eq_mod.trouver_equivalents(ident, donnees.dico, getattr(donnees, "graphe_dir", None))
            bloc_equivalents = eq_mod.formater_bloc_equivalents(ident, eqs)

    ident2, etat_inter, bloc_interaction = None, None, ""
    if autre_produit:
        ident2 = identite.identifier(autre_produit, donnees.dico)
        if not (ident and ident.ok):
            return Reponse("clarification", m.PRODUIT_INCONNU.format(saisie=autre_produit))
        if ident2.statut == "ambigu":
            return Reponse("clarification", m.PRODUIT_AMBIGU.format(
                saisie=autre_produit, candidats=", ".join(ident2.candidats)))
        if ident2.statut == "inconnu":
            return Reponse("inconnu", m.PRODUIT_INCONNU.format(saisie=autre_produit))
        etat_inter = interactions.etat(ident.dci, ident2.dci, donnees.lignes)
        bloc_interaction = _texte_interaction(etat_inter, ident.dci, ident2.dci)

        # Arrêt immédiat si la paire n'est pas couverte/listée dans le tableau officiel
        # et qu'aucun passage RCP ne mentionne simultanément les deux DCI
        if etat_inter.code != "trouve":
            d1, d2 = cle(ident.dci), cle(ident2.dci)
            mention_croisee = any(
                d1 in cle(p.texte) and d2 in cle(p.texte)
                for p in (passages or {}).values()
            )
            if not mention_croisee:
                return Reponse("insuffisant", bloc_interaction, [], avertissements, 0, [])

    # Cas particulier : question purement sur les équivalents sans passage textuel nécessaire
    if bloc_equivalents and not passages and (_question_demande_equivalents(question) or nature == "equivalents"):
        texte_final = _formater_reponse_cdc(
            bloc_equivalents,
            bloc_equivalents,
            ["Nomenclature officielle / graphe Pharmeazor"],
            avertissements,
            portee.contexte_patient,
            [],
        )
        return Reponse("ok", texte_final, [], avertissements, 0, ["Nomenclature officielle / graphe Pharmeazor"])

    # Pre-validation : seuls les passages admis (type de source, médicament) partent vers le LLM.
    medicaments = [i.dci for i in (ident, ident2) if i and i.ok]
    passages, constats = prevalidation.prevalider(passages, medicaments=medicaments, nature=nature)
    if not passages:
        if bloc_equivalents and (_question_demande_equivalents(question) or nature == "equivalents"):
            texte_final = _formater_reponse_cdc(
                bloc_equivalents,
                bloc_equivalents,
                ["Nomenclature officielle / graphe Pharmeazor"],
                avertissements,
                portee.contexte_patient,
                [],
            )
            return Reponse("ok", texte_final, constats, avertissements, 0, ["Nomenclature officielle / graphe Pharmeazor"])
        return Reponse("insuffisant", m.PASSAGES_INSUFFISANTS, constats, avertissements)

    # Limiter à 6 passages maximum pour ne jamais dépasser la limite de tokens Groq
    passages = dict(list(passages.items())[:6])

    if ident and ident.ok:
        constats += precedence.comparer("posologie maximale",
                                        precedence.valeurs_produit(list(passages.values()), ident))

    messages = constructeur(question, _passages_prompt(passages))
    messages[0]["content"] += CONTRAINTES
    if portee.contexte_patient:
        messages[0]["content"] += CONTRAINTE_PATIENT

    # Pont entre les tables réglementaires déterministes et le LLM (cohérence globale)
    faits_systeme = []
    if bloc_interaction:
        if etat_inter and etat_inter.code == "trouve":
            faits_systeme.append(
                "Une interaction officielle entre ces deux principes actifs est bien confirmée par le "
                "Thésaurus ANSM et affichée juste au-dessus dans la section (a). "
                "Ne dis JAMAIS qu'aucune information n'est disponible ou que le tableau n'est pas fourni. "
                "Explique simplement que l'évaluation officielle du Thésaurus ANSM figure dans la section (a), "
                "et précise ce que détaillent les extraits de RCP ci-dessous (mécanismes, classes pharmacologiques "
                "ou autres interactions documentées) avec leurs citations [doc_id], sans écrire toi-même le nom du niveau."
            )
        else:
            faits_systeme.append(
                "Le statut réglementaire de cette paire (Thésaurus ANSM) est déjà affiché dans la section (a). "
                "Ne le contredis pas et résume uniquement les éléments pertinents des extraits de RCP fournis."
            )
    if bloc_equivalents:
        faits_systeme.append(
            f"L'utilisateur demande les équivalents / génériques enregistrés en Algérie. "
            f"Voici la liste officielle extraite de la base ANPP / dictionnaire_medicaments.csv :\n"
            f"{bloc_equivalents}\n"
            "Consigne stricte : Réponds DIRECTEMENT à la question sur les équivalents en Algérie. "
            "Indique le principe actif commun (DCI) et énumère les noms commerciaux des spécialités équivalentes "
            "enregistrées en Algérie figurant dans la liste ci-dessus, en précisant les formes pharmaceutiques "
            "(comprimé, solution buvable, etc.) sans écrire de chiffres avec unités qui ne figurent pas dans un passage [doc_id]. "
            "Ne parle PAS des indications cliniques ou de la posologie. "
            "Cite un extrait RCP [doc_id] pour confirmer le principe actif et rappelle la nécessité de vérifier "
            "l'identité de forme et de dosage avant toute substitution."
        )
    if faits_systeme:
        messages[0]["content"] += "\n\nConsignes de cohérence avec les données officielles du système :\n- " + "\n- ".join(faits_systeme)

    texte_llm, appels, dernieres, bloque = "", 0, [], True
    for _ in range(donnees.max_regenerations + 1):
        texte_llm = llm(messages)
        appels += 1
        dernieres = _valider(texte_llm, passages, ident, nature, etat_inter, ident2)
        if not any(c.gravite == BLOQUANT for c in dernieres):
            bloque = False
            break
        raisons = " ; ".join(c.message for c in dernieres if c.gravite == BLOQUANT)
        messages = messages + [
            {"role": "assistant", "content": texte_llm},
            {"role": "user", "content": f"Réponse non acceptable : {raisons}. Corrige-la en plaçant un identifiant exact en crochets carrés "
                                        "[doc_id] (jamais 【...】) dans chaque phrase comportant un nombre avec unité, en te limitant aux "
                                        "passages fournis, sans niveau d'interaction."}]
    constats += dernieres

    if bloque:
        return Reponse("bloque", m.ECHEC_VERIFICATION, constats, avertissements, appels,
                       _lignes_sources(list(passages.keys()), passages))

    # Si le LLM conclut que l'information demandée est absente des sources, on s'arrête à un message court
    if not bloc_interaction and not bloc_equivalents and _reponse_sans_information(texte_llm):
        phrase_courte = texte_llm.strip().split("\n")[0]
        return Reponse("insuffisant", phrase_courte, constats, avertissements, appels, [])

    cites = citations.citations(texte_llm)
    constats_prov = eq_mod.verifier_provenance_sources(cites, passages)
    constats += constats_prov

    avertissements += [c.message for c in constats if c.gravite == AVERTISSEMENT]
    avertissements = list(dict.fromkeys(avertissements))
    notes_sources = [c.message for c in constats_prov if c.gravite != AVERTISSEMENT]

    # Ordre cohérent : fait réglementaire déterministe d'abord, puis détail des passages RCP
    explication_parties = []
    if bloc_interaction:
        explication_parties.append(bloc_interaction)
    if bloc_equivalents:
        explication_parties.append(bloc_equivalents)
    explication_parties.append(texte_llm.strip())

    reponse_courte = bloc_interaction or bloc_equivalents or texte_llm.strip().split("\n")[0]
    sources_lignes = _lignes_sources(cites, passages)
    texte_final = _formater_reponse_cdc(
        reponse_courte,
        "\n\n".join(explication_parties),
        sources_lignes,
        avertissements,
        portee.contexte_patient,
        notes_sources,
    )
    return Reponse("ok", texte_final, constats, avertissements, appels, sources_lignes)