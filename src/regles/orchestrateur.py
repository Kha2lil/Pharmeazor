"""Orchestrateur : portée -> identité -> contexte -> LLM -> validation -> régénération -> réponse.

Le LLM rédige la partie explicative ; le code impose les faits qu'il ne doit pas écrire
(niveau d'interaction, mention « non listée », limites du contexte patient, sources), et
valide la réponse avant affichage. Une réponse bloquante n'est jamais affichée : après une
régénération, le système affiche un message fixe et les sources disponibles.
"""
from dataclasses import dataclass, field

from . import citations, identite, interactions, messages as m, portee as portee_mod
from . import precedence, produit, statut, unites
from .corpus import Passage  # noqa: F401  (type attendu pour `passages`)
from .resultat import AVERTISSEMENT, BLOQUANT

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
    statut: str                       # ok | refus | clarification | inconnu | bloque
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
    """Répond à une question avec les règles. `passages` : {doc_id: Passage} récupérés."""
    if llm is None:
        from src.llm.client import chat
        llm = lambda msgs: chat(msgs, objet="pharmeazor-regles")  # noqa: E731
    if constructeur is None:
        from src.rag.prompt import construire as constructeur  # noqa: F811

    portee = portee_mod.classer(question)
    if portee.code == "refus":
        return Reponse("refus", m.REFUS_DECISION)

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

    constats = []
    if ident and ident.ok:
        constats += precedence.comparer("posologie maximale",
                                        precedence.valeurs_produit(list(passages.values()), ident))

    bloc_interaction, etat_inter = "", None
    if autre_produit:
        ident2 = identite.identifier(autre_produit, donnees.dico)
        if ident2.statut != "ok" or not (ident and ident.ok):
            return Reponse("clarification", m.PRODUIT_AMBIGU.format(
                saisie=autre_produit, candidats=", ".join(ident2.candidats)) if ident2.statut == "ambigu"
                else m.PRODUIT_INCONNU.format(saisie=autre_produit))
        etat_inter = interactions.etat(ident.dci, ident2.dci, donnees.lignes)
        bloc_interaction = _texte_interaction(etat_inter, ident.dci, ident2.dci)

    messages = constructeur(question, _passages_prompt(passages))
    messages[0]["content"] += CONTRAINTES
    if portee.contexte_patient:
        messages[0]["content"] += CONTRAINTE_PATIENT

    texte_llm, appels, dernieres = "", 0, []
    bloque = True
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
    sources_connues = list(passages.keys())
    if bloque:
        return Reponse("bloque", m.ECHEC_VERIFICATION, constats, avertissements, appels,
                       _lignes_sources(sources_connues, passages))

    # constats contient déjà les contrôles de la dernière tentative : une seule source, sans doublon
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