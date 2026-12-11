"""Chaînes de raisonnement multi-étapes sur le graphe Pharmeazor.

Exécute des parcours multi-sauts (2 à 4 sauts) combinant la structure du graphe
(Marque -> DCI -> Classe / CodeATC -> Marques équivalentes) et les règles
d'interactions médicamenteuses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from src.graphe.requetes import Graphe, marques_de_dci, equivalents, profil_marque
from src.regles import interactions as inter_mod


@dataclass
class EtapeChaine:
    numero: int
    action: str
    depart: str
    relation: str
    arrivee: str


@dataclass
class ResultatChaine:
    titre: str
    question: str
    succes: bool
    etapes: list[EtapeChaine] = field(default_factory=list)
    reponse_finale: str = ""
    details: dict = field(default_factory=dict)

    def formater_chemin(self) -> str:
        lignes = [f"### {self.titre}", f"**Question :** {self.question}", "**Chaîne multi-étapes :**"]
        for e in self.etapes:
            lignes.append(f"  {e.numero}. [{e.depart}] --({e.relation})--> [{e.arrivee}] ({e.action})")
        lignes.append(f"**Conclusion :** {self.reponse_finale}")
        return "\n".join(lignes)


def chaine_interaction_deux_marques(
    g: Graphe,
    lignes_inter: list,
    marque_a: str,
    marque_b: str,
) -> ResultatChaine:
    """Chaîne 3 sauts : Marque A -> DCI A + Marque B -> DCI B -> Interaction officielle."""
    q = f"Y a-t-il une interaction entre les spécialités « {marque_a} » et « {marque_b} » ?"
    etapes: list[EtapeChaine] = []

    m_a = g.chercher("Marque", marque_a)
    dci_a = g.voisins(m_a["id"], "MARQUE_DE_DCI")[0]
    etapes.append(EtapeChaine(1, "Identification DCI 1", m_a["nom"], "MARQUE_DE_DCI", dci_a["nom"]))

    m_b = g.chercher("Marque", marque_b)
    dci_b = g.voisins(m_b["id"], "MARQUE_DE_DCI")[0]
    etapes.append(EtapeChaine(2, "Identification DCI 2", m_b["nom"], "MARQUE_DE_DCI", dci_b["nom"]))

    etat = inter_mod.etat(dci_a["nom"], dci_b["nom"], lignes_inter)
    trouvee = bool(etat.niveau)
    niveau = etat.niveau if trouvee else "Aucune interaction répertoriée dans le Thésaurus extrait"
    etapes.append(
        EtapeChaine(3, "Vérification Thésaurus", f"{dci_a['nom']} + {dci_b['nom']}", "INTERAGIT_AVEC", niveau)
    )

    if trouvee:
        rep = f"Oui : niveau « {etat.niveau} » entre {dci_a['nom']} ({m_a['nom']}) et {dci_b['nom']} ({m_b['nom']})."
    else:
        rep = f"Aucune interaction trouvée entre {dci_a['nom']} ({m_a['nom']}) et {dci_b['nom']} ({m_b['nom']})."

    return ResultatChaine(
        titre="Chaîne 1 : Interaction entre deux marques commerciales (3 sauts)",
        question=q,
        succes=True,
        etapes=etapes,
        reponse_finale=rep,
        details={"dci_a": dci_a["nom"], "dci_b": dci_b["nom"], "trouvee": trouvee, "niveau": niveau},
    )


def chaine_substitution_et_controle(
    g: Graphe,
    lignes_inter: list,
    marque_cible: str,
    dci_associee: str,
) -> ResultatChaine:
    """Chaîne 4 sauts : Marque -> DCI -> Équivalents (même forme/dosage) -> Vérification interaction avec traitement associé."""
    q = f"Quels équivalents de « {marque_cible} » existent en Algérie et sont-ils compatibles avec « {dci_associee} » ?"
    etapes: list[EtapeChaine] = []

    profil = profil_marque(g, marque_cible)
    dci_cible = profil["dci"]
    etapes.append(EtapeChaine(1, "Extraction DCI et forme", marque_cible, "MARQUE_DE_DCI", f"{dci_cible} ({profil['forme']} {profil['dosage']})"))

    eqs = equivalents(g, marque_cible) or []
    noms_eqs = [e["nom"] for e in eqs if e["proprietes"].get("statut_nomenclature") == "active"]
    etapes.append(EtapeChaine(2, "Recherche équivalents actifs", dci_cible, "EQUIVALENT_DE", f"{len(noms_eqs)} spécialité(s) active(s)"))

    dci_2 = g.chercher("DCI", dci_associee)
    classe_2 = g.voisins(dci_2["id"], "APPARTIENT_A_CLASSE")[0]["nom"]
    etapes.append(EtapeChaine(3, "Classe du traitement associé", dci_2["nom"], "APPARTIENT_A_CLASSE", classe_2))

    etat = inter_mod.etat(dci_cible, dci_2["nom"], lignes_inter)
    niveau = etat.niveau if etat.niveau else "Compatible (aucune interaction répertoriée)"
    etapes.append(EtapeChaine(4, "Contrôle croisé", f"{dci_cible} + {dci_2['nom']}", "CONTROLE_INTERACTION", niveau))

    liste_str = ", ".join(noms_eqs[:5]) if noms_eqs else "aucun équivalent actif avec forme/dosage identiques"
    rep = f"Équivalents actifs : {liste_str}. Statut avec {dci_2['nom']} : {niveau}."

    return ResultatChaine(
        titre="Chaîne 2 : Substitution générique + contrôle d'interaction (4 sauts)",
        question=q,
        succes=True,
        etapes=etapes,
        reponse_finale=rep,
        details={"equivalents_actifs": noms_eqs, "interaction": niveau},
    )


def chaine_risque_classe_therapeutique(
    g: Graphe,
    lignes_inter: list,
    marque_patient: str,
    classe_cible: str,
) -> ResultatChaine:
    """Chaîne 3 sauts : Marque patient -> DCI patient + Classe cible -> Toutes les DCI de la classe -> Alertes d'interaction."""
    q = f"Un patient sous « {marque_patient} » risque-t-il une interaction avec la classe « {classe_cible} » ?"
    etapes: list[EtapeChaine] = []

    m_pat = g.chercher("Marque", marque_patient)
    dci_pat = g.voisins(m_pat["id"], "MARQUE_DE_DCI")[0]
    etapes.append(EtapeChaine(1, "DCI du traitement actuel", m_pat["nom"], "MARQUE_DE_DCI", dci_pat["nom"]))

    cl = g.chercher("Classe", classe_cible)
    dcis_classe = g.voisins(cl["id"], "APPARTIENT_A_CLASSE", "entrant")
    etapes.append(EtapeChaine(2, "Expansion de la classe", cl["nom"], "APPARTIENT_A_CLASSE (entrant)", f"{len(dcis_classe)} DCI"))

    alertes = []
    for d in dcis_classe:
        etat = inter_mod.etat(dci_pat["nom"], d["nom"], lignes_inter)
        if etat.niveau:
            alertes.append(f"{d['nom']} ({etat.niveau})")

    resume_alertes = ", ".join(alertes) if alertes else "Aucune interaction trouvée"
    etapes.append(EtapeChaine(3, "Croisement systématique", f"{dci_pat['nom']} x {len(dcis_classe)} DCI", "INTERAGIT_AVEC", f"{len(alertes)} alerte(s)"))

    rep = f"{len(alertes)} interaction(s) détectée(s) entre {dci_pat['nom']} et la classe {cl['nom']} : {resume_alertes}."

    return ResultatChaine(
        titre="Chaîne 3 : Exploration d'interaction par classe thérapeutique (3 sauts)",
        question=q,
        succes=True,
        etapes=etapes,
        reponse_finale=rep,
        details={"dci_patient": dci_pat["nom"], "alertes": alertes},
    )


def chaine_alternatives_atc_sans_interaction(
    g: Graphe,
    lignes_inter: list,
    dci_initiale: str,
    dci_concomitante: str,
) -> ResultatChaine:
    """Chaîne 4 sauts : DCI initiale -> Code ATC (préfixe niveau 3) -> DCI voisines ATC -> Filtrage sans interaction avec DCI concomitante."""
    q = f"Quelles alternatives de même famille ATC que « {dci_initiale} » n'ont pas d'interaction connue avec « {dci_concomitante} » ?"
    etapes: list[EtapeChaine] = []

    d_init = g.chercher("DCI", dci_initiale)
    atc_node = g.voisins(d_init["id"], "A_CODE_ATC")[0]
    prefixe_atc = atc_node["nom"][:4]
    etapes.append(EtapeChaine(1, "Extraction famille ATC", d_init["nom"], "A_CODE_ATC", f"{atc_node['nom']} (famille {prefixe_atc})"))

    voisines_atc = [
        d for d in g.tous("DCI")
        if d["id"] != d_init["id"]
        and g.voisins(d["id"], "A_CODE_ATC")
        and g.voisins(d["id"], "A_CODE_ATC")[0]["nom"].startswith(prefixe_atc)
    ]
    etapes.append(EtapeChaine(2, "DCI de même famille ATC", prefixe_atc, "MEME_FAMILLE_ATC", f"{len(voisines_atc)} DCI candidates"))

    d_conc = g.chercher("DCI", dci_concomitante)
    alternatives_sures = []
    ecartees = []
    for cand in voisines_atc:
        etat = inter_mod.etat(cand["nom"], d_conc["nom"], lignes_inter)
        if etat.niveau:
            ecartees.append(f"{cand['nom']} ({etat.niveau})")
        else:
            nb_marques = len(marques_de_dci(g, cand["nom"]))
            alternatives_sures.append(f"{cand['nom']} ({nb_marques} marques)")

    etapes.append(EtapeChaine(3, "Filtrage des interactions", f"Candidates vs {d_conc['nom']}", "FILTRE_INTERACTION", f"{len(alternatives_sures)} sûre(s) / {len(ecartees)} écartée(s)"))

    rep = (
        f"Alternatives ATC ({prefixe_atc}) sans interaction répertoriée avec {d_conc['nom']} : "
        f"{', '.join(alternatives_sures[:6]) if alternatives_sures else 'aucune'}. "
        f"Écartées : {', '.join(ecartees[:4]) if ecartees else 'aucune'}."
    )

    return ResultatChaine(
        titre="Chaîne 4 : Recherche d'alternatives pharmacologiques (ATC) sûres (4 sauts)",
        question=q,
        succes=True,
        etapes=etapes,
        reponse_finale=rep,
        details={"alternatives_sures": alternatives_sures, "ecartees": ecartees},
    )