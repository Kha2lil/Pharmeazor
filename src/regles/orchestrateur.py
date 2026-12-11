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
        return Reponse("refus", m.REFUS_DECISION)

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
        return Reponse("insuffisant", m.PASSAGES_INSUFFISANTS, constats)

    # Limiter à 6 passages maximum pour ne jamais dépasser la limite de tokens Groq
    passages = dict(list(passages.items())[:6])

    if ident and ident.ok:
        constats += precedence.comparer("posologie maximale",
                                        precedence.valeurs_produit(list(passages.values()), ident))

    messages = constructeur(question, _passages_prompt(passages))
    messages[0]["content"] += CONTRAINTES
    if portee.contexte_patient:
        messages[0]["content"] += CONTRAINTE_PATIENT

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

    cites = citations.citations(texte_llm)
    constats_prov = eq_mod.verifier_provenance_sources(cites, passages)
    constats += constats_prov

    avertissements += [c.message for c in constats if c.gravite == AVERTISSEMENT]
    avertissements = list(dict.fromkeys(avertissements))
    notes_sources = [c.message for c in constats_prov if c.gravite != AVERTISSEMENT]

    explication_parties = [texte_llm.strip()]
    if bloc_interaction:
        explication_parties.append(bloc_interaction)
    if bloc_equivalents:
        explication_parties.append(bloc_equivalents)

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