"""Orchestrateur : portée -> identité -> pre-validation -> LLM -> post-validation -> réponse.

Le LLM rédige la réponse à partir des passages admis. Le code impose les faits qu'il ne doit
pas écrire (niveau d'interaction, mention « non listée », limites du contexte patient, sources)
et vérifie la réponse avant affichage. Une réponse bloquante est régénérée au plus
`max_regenerations` fois ; si elle échoue encore, elle n'est jamais affichée.
"""
from dataclasses import dataclass, field

from . import citations, identite, interactions, messages as m, portee as portee_mod
from . import precedence, prevalidation, produit, statut, unites
from .resultat import AVERTISSEMENT, BLOQUANT
from .texte import cle

CONTRAINTES = (
    "\n\nContraintes Pharmeazor (appliquées par le système) :\n"
    "- Cite chaque affirmation avec son identifiant [doc_id] parmi les passages fournis.\n"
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

    @classmethod
    def charger(cls, chemin_config=None, racine=None):
        from . import corpus, reglages
        cfg = reglages.charger(chemin_config, racine)
        r = cfg["regles"]
        nomenclature, date = statut.lire_nomenclature(r["nomenclature_xlsx"])
        return cls(identite.charger_dictionnaire(r["dictionnaire_csv"]),
                   interactions.charger(r["interactions_csv"]),
                   nomenclature, date, int(r["max_regenerations"]),
                   corpus.charger_documents(r["documents_csv"]), r["rubriques_dir"])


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


def _valider(texte, passages, ident, nature, etat_inter):
    cites = citations.citations(texte)
    textes = [passages[d].texte for d in cites if d in passages]
    medicament = ident.dci if (ident and ident.ok) else ""
    constats = []
    constats += citations.verifier_citations(texte, passages, medicament, nature)
    constats += [
        citations.Constat("R3", BLOQUANT, f"Information chiffrée non citée : « {phrase[:80]}… »")
        for phrase in citations.affirmations_sans_citation(texte)
    ]
    constats += unites.verifier_unites(texte, textes)
    constats += interactions.verifier_niveau(texte, etat_inter)
    constats += interactions.verifier_reassurance(texte)
    if ident and ident.ok:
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
    if produit_saisi:
        ident = identite.identifier(produit_saisi, donnees.dico)
        if ident.statut == "ambigu":
            return Reponse("clarification", m.PRODUIT_AMBIGU.format(
                saisie=produit_saisi, candidats=", ".join(ident.candidats)))
        if ident.statut == "inconnu":
            return Reponse("inconnu", m.PRODUIT_INCONNU.format(saisie=produit_saisi))
        etat = statut.etat_marque(ident.marque, ident.statut_dico, donnees.nomenclature, donnees.date_nomenclature)
        if etat.message:
            avertissements.append(etat.message)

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

    # Pre-validation : seuls les passages admis (type de source, médicament) partent vers le LLM.
    medicaments = [i.dci for i in (ident, ident2) if i and i.ok]
    passages, constats = prevalidation.prevalider(passages, medicaments=medicaments, nature=nature)
    if not passages:
        return Reponse("insuffisant", m.PASSAGES_INSUFFISANTS, constats)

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
        dernieres = _valider(texte_llm, passages, ident, nature, etat_inter)
        if not any(c.gravite == BLOQUANT for c in dernieres):
            bloque = False
            break
        raisons = " ; ".join(c.message for c in dernieres if c.gravite == BLOQUANT)
        messages = messages + [
            {"role": "assistant", "content": texte_llm},
            {"role": "user", "content": f"Réponse non acceptable : {raisons}. Corrige-la en te limitant aux "
                                        "passages fournis, avec leurs identifiants, sans niveau d'interaction."}]
    constats += dernieres

    if bloque:
        return Reponse("bloque", m.ECHEC_VERIFICATION, constats, avertissements, appels,
                       _lignes_sources(list(passages.keys()), passages))

    avertissements += [c.message for c in constats if c.gravite == AVERTISSEMENT]
    avertissements = list(dict.fromkeys(avertissements))
    parties = []
    if avertissements:
        parties.append("\n".join(f"Avertissement : {a}" for a in avertissements))
    parties.append(texte_llm.strip())
    if bloc_interaction:
        parties.append(bloc_interaction)
    if portee.contexte_patient:
        parties.append(m.LIMITES_CONTEXTE)
    cites = citations.citations(texte_llm)
    parties.append("Sources :\n" + "\n".join(_lignes_sources(cites, passages)))
    return Reponse("ok", "\n\n".join(parties), constats, avertissements, appels,
                   _lignes_sources(cites, passages))