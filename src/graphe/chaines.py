"""Chaînes de raisonnement multi-étapes (3 et 4 sauts) sur le graphe Pharmeazor."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.regles import interactions as inter_mod
from src.graphe.requetes import Graphe, equivalents, marques_de_dci, profil_marque

SOURCE_THESAURUS = "data/processed/interactions_40.csv (Thésaurus)"


@dataclass
class EtapeChaine:
    numero: int
    action: str
    depart: str
    relation: str
    arrivee: str
    sources: list[str] = field(default_factory=list)
    doc_ids: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)


@dataclass
class ResultatChaine:
    titre: str
    question: str
    succes: bool
    etapes: list[EtapeChaine]
    reponse_finale: str
    sources: list[str] = field(default_factory=list)
    doc_ids: list[str] = field(default_factory=list)
    relations: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def trace(self) -> dict:
        relations_utilisees = list(self.relations)
        for e in self.etapes:
            _ajouter_uniques(relations_utilisees, [e.relation])

        return {
            "etapes": [
                {
                    "numero": e.numero,
                    "action": e.action,
                    "depart": e.depart,
                    "relation": e.relation,
                    "arrivee": e.arrivee,
                    "sources": list(e.sources),
                    "doc_ids": list(e.doc_ids),
                    "avertissements": list(e.avertissements),
                }
                for e in self.etapes
            ],
            "relations": relations_utilisees,
            "documents": list(self.doc_ids),
            "sources": list(self.sources),
            "avertissements": list(self.avertissements),
        }

    def formater_chemin(self) -> str:
        t = self.trace()
        lignes = [f"=== {self.titre} ===", f"Question : {self.question}", "Trace des étapes :"]
        for e in self.etapes:
            ligne = f"  [{e.numero}] {e.action} : {e.depart} --({e.relation})--> {e.arrivee}"
            if e.sources:
                ligne += f" [Sources: {', '.join(e.sources)}]"
            if e.doc_ids:
                ligne += f" [Docs: {', '.join(e.doc_ids)}]"
            lignes.append(ligne)
            for av in e.avertissements:
                lignes.append(f"      ! Version/Conflit : {av}")

        lignes.append(
            "Relations utilisées : "
            + (", ".join(t["relations"]) if t["relations"] else "aucune")
        )
        lignes.append(
            "Documents utilisés : "
            + (", ".join(t["documents"]) if t["documents"] else "aucun document rattaché")
        )
        if self.sources:
            lignes.append(f"Sources citées : {', '.join(self.sources)}")
        if self.avertissements:
            lignes.append("Alertes versions / conflits : " + " | ".join(self.avertissements))
        lignes.append(f"Réponse : {self.reponse_finale}")
        return "\n".join(lignes)


def _ajouter_uniques(cible: list[str], elements) -> None:
    for item in elements or ():
        val = str(item).strip()
        if val and val not in cible:
            cible.append(val)


def _arete_info(g: Graphe, id_noeud: str, type_arete: str, sens: str = "sortant") -> dict:
    liste = g.sortantes[id_noeud] if sens == "sortant" else g.entrantes[id_noeud]
    for a in liste:
        if a["type"] == type_arete:
            docs = [d.strip() for d in (a.get("doc_ids") or "").split(";") if d.strip()]
            src = f"{a['source']} ({a['id']})" if a.get("id") else a.get("source", "")
            return {"source": src, "doc_ids": docs}
    return {"source": "", "doc_ids": []}


def _verifier_statut_marque(marque_noeud: dict) -> list[str]:
    alertes: list[str] = []
    props = marque_noeud.get("proprietes") or {}
    nom = marque_noeud.get("nom", "Marque")
    statut = (props.get("statut_nomenclature") or "").strip()
    algerie = (props.get("presence_algerie_documents") or "").strip()

    if statut and statut != "active":
        alertes.append(f"Marque « {nom} » : statut nomenclature « {statut} » (non active)")
    if not statut and algerie:
        alertes.append(f"Marque « {nom} » : statut nomenclature absent, présence Algérie documentée uniquement (« {algerie} »)")
    if statut == "active" and algerie == "non":
        alertes.append(f"Conflit/écart de version sur « {nom} » : nomenclature « active » mais présence Algérie « non »")
    return alertes


def _etat_interaction_avec_alertes(dci_a: str, dci_b: str, lignes_inter: list) -> tuple[inter_mod.EtatInteraction, list[str], list[str]]:
    etat = inter_mod.etat(dci_a, dci_b, lignes_inter)
    sources: list[str] = []
    alertes: list[str] = []

    if etat.code == "trouve":
        niveaux_distincts = {l.niveau for l in etat.lignes}
        if len(niveaux_distincts) > 1:
            alertes.append(
                f"Conflit de niveaux entre « {dci_a} » et « {dci_b} » : {', '.join(sorted(niveaux_distincts))}"
            )
        for l in etat.lignes:
            if l.entete_a or l.entete_b:
                _ajouter_uniques(sources, [f"{SOURCE_THESAURUS} [{l.entete_a} / {l.entete_b}]"])
            else:
                _ajouter_uniques(sources, [SOURCE_THESAURUS])
    elif etat.code == "non_couvert":
        _ajouter_uniques(sources, [SOURCE_THESAURUS])
        absentes = ", ".join(etat.non_couvertes) if etat.non_couvertes else f"{dci_a} / {dci_b}"
        alertes.append(f"Couverture incomplète du Thésaurus : DCI non couverte(s) ({absentes})")
    else:
        _ajouter_uniques(sources, [SOURCE_THESAURUS])
        alertes.append(f"Paire « {dci_a} » + « {dci_b} » non listée dans le Thésaurus extrait (absence != garantie)")

    return etat, sources, alertes


def _formater_bloc_sources_et_alertes(sources: list[str], doc_ids: list[str], alertes: list[str]) -> str:
    parties = [f"Sources : {', '.join(sources) if sources else 'aucune'}"]
    if doc_ids:
        parties.append(f"Documents : {', '.join(doc_ids)}")
    if alertes:
        parties.append(f"Versions/Conflits : {' ; '.join(alertes)}")
    return " | ".join(parties)


def _finaliser_resultat(
    titre: str,
    question: str,
    etapes: list[EtapeChaine],
    reponse_base: str,
    sources_globales: list[str],
    docs_globaux: list[str],
    alertes_globales: list[str],
    details_extra: dict,
) -> ResultatChaine:
    relations_globales: list[str] = []
    for e in etapes:
        _ajouter_uniques(relations_globales, [e.relation])

    rep = f"{reponse_base} [{_formater_bloc_sources_et_alertes(sources_globales, docs_globaux, alertes_globales)}]"
    details = {
        **details_extra,
        "relations": relations_globales,
        "documents": docs_globaux,
        "sources": sources_globales,
        "doc_ids": docs_globaux,
        "avertissements": alertes_globales,
    }
    return ResultatChaine(
        titre=titre,
        question=question,
        succes=True,
        etapes=etapes,
        reponse_finale=rep,
        sources=sources_globales,
        doc_ids=docs_globaux,
        relations=relations_globales,
        avertissements=alertes_globales,
        details=details,
    )


def chaine_interaction_deux_marques(
    g: Graphe,
    lignes_inter: list,
    marque_a: str,
    marque_b: str,
) -> ResultatChaine:
    """Chaîne 3 sauts : Marque A -> DCI A + Marque B -> DCI B -> Interaction officielle."""
    q = f"Y a-t-il une interaction entre les spécialités « {marque_a} » et « {marque_b} » ?"
    etapes: list[EtapeChaine] = []
    sources_globales: list[str] = []
    docs_globaux: list[str] = []
    alertes_globales: list[str] = []

    m_a = g.chercher("Marque", marque_a)
    dci_a = g.voisins(m_a["id"], "MARQUE_DE_DCI")[0]
    info_a = _arete_info(g, m_a["id"], "MARQUE_DE_DCI")
    av_a = _verifier_statut_marque(m_a)
    _ajouter_uniques(sources_globales, [info_a["source"]])
    _ajouter_uniques(docs_globaux, info_a["doc_ids"])
    _ajouter_uniques(alertes_globales, av_a)
    etapes.append(EtapeChaine(
        1, "Identification DCI 1", m_a["nom"], "MARQUE_DE_DCI", dci_a["nom"],
        sources=[info_a["source"]] if info_a["source"] else [],
        doc_ids=info_a["doc_ids"],
        avertissements=av_a,
    ))

    m_b = g.chercher("Marque", marque_b)
    dci_b = g.voisins(m_b["id"], "MARQUE_DE_DCI")[0]
    info_b = _arete_info(g, m_b["id"], "MARQUE_DE_DCI")
    av_b = _verifier_statut_marque(m_b)
    _ajouter_uniques(sources_globales, [info_b["source"]])
    _ajouter_uniques(docs_globaux, info_b["doc_ids"])
    _ajouter_uniques(alertes_globales, av_b)
    etapes.append(EtapeChaine(
        2, "Identification DCI 2", m_b["nom"], "MARQUE_DE_DCI", dci_b["nom"],
        sources=[info_b["source"]] if info_b["source"] else [],
        doc_ids=info_b["doc_ids"],
        avertissements=av_b,
    ))

    etat, srcs_inter, av_inter = _etat_interaction_avec_alertes(dci_a["nom"], dci_b["nom"], lignes_inter)
    _ajouter_uniques(sources_globales, srcs_inter)
    _ajouter_uniques(alertes_globales, av_inter)

    trouvee = etat.code == "trouve" and bool(etat.niveau)
    niveau = etat.niveau if trouvee else "Aucune interaction répertoriée dans le Thésaurus extrait"
    etapes.append(EtapeChaine(
        3, "Vérification Thésaurus", f"{dci_a['nom']} + {dci_b['nom']}", "INTERAGIT_AVEC", niveau,
        sources=srcs_inter,
        avertissements=av_inter,
    ))

    if trouvee:
        base_rep = f"Oui : niveau « {etat.niveau} » entre {dci_a['nom']} ({m_a['nom']}) et {dci_b['nom']} ({m_b['nom']})."
    else:
        base_rep = f"Aucune interaction trouvée entre {dci_a['nom']} ({m_a['nom']}) et {dci_b['nom']} ({m_b['nom']})."

    return _finaliser_resultat(
        titre="Chaîne 1 : Interaction entre deux marques commerciales (3 sauts)",
        question=q,
        etapes=etapes,
        reponse_base=base_rep,
        sources_globales=sources_globales,
        docs_globaux=docs_globaux,
        alertes_globales=alertes_globales,
        details_extra={
            "dci_a": dci_a["nom"],
            "dci_b": dci_b["nom"],
            "trouvee": trouvee,
            "niveau": niveau,
            "code_interaction": etat.code,
        },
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
    sources_globales: list[str] = []
    docs_globaux: list[str] = []
    alertes_globales: list[str] = []

    m_cible = g.chercher("Marque", marque_cible)
    profil = profil_marque(g, marque_cible)
    dci_cible = profil["dci"]
    info_m = _arete_info(g, m_cible["id"], "MARQUE_DE_DCI")
    av_cible = _verifier_statut_marque(m_cible)
    _ajouter_uniques(sources_globales, [info_m["source"]])
    _ajouter_uniques(docs_globaux, info_m["doc_ids"])
    _ajouter_uniques(alertes_globales, av_cible)
    etapes.append(EtapeChaine(
        1, "Extraction DCI et forme", marque_cible, "MARQUE_DE_DCI",
        f"{dci_cible} ({profil['forme']} {profil['dosage']})",
        sources=[info_m["source"]] if info_m["source"] else [],
        doc_ids=info_m["doc_ids"],
        avertissements=av_cible,
    ))

    eqs = equivalents(g, marque_cible) or []
    noms_eqs: list[str] = []
    srcs_eq: list[str] = []
    docs_eq: list[str] = []
    av_eq: list[str] = []
    for e in eqs:
        statut = (e.get("proprietes") or {}).get("statut_nomenclature")
        info_e = _arete_info(g, e["id"], "MARQUE_DE_DCI")
        if statut == "active":
            noms_eqs.append(e["nom"])
            _ajouter_uniques(srcs_eq, [info_e["source"]])
            _ajouter_uniques(docs_eq, info_e["doc_ids"])
            _ajouter_uniques(av_eq, _verifier_statut_marque(e))
        else:
            msg = f"Équivalent « {e['nom']} » exclu (statut nomenclature : « {statut or 'non précisé'} »)"
            _ajouter_uniques(av_eq, [msg])

    _ajouter_uniques(sources_globales, srcs_eq)
    _ajouter_uniques(docs_globaux, docs_eq)
    _ajouter_uniques(alertes_globales, av_eq)
    etapes.append(EtapeChaine(
        2, "Recherche équivalents actifs", dci_cible, "EQUIVALENT_DE",
        f"{len(noms_eqs)} spécialité(s) active(s)",
        sources=srcs_eq,
        doc_ids=docs_eq,
        avertissements=av_eq,
    ))

    dci_2 = g.chercher("DCI", dci_associee)
    info_cl = _arete_info(g, dci_2["id"], "APPARTIENT_A_CLASSE")
    classe_2 = g.voisins(dci_2["id"], "APPARTIENT_A_CLASSE")[0]["nom"]
    _ajouter_uniques(sources_globales, [info_cl["source"]])
    etapes.append(EtapeChaine(
        3, "Classe du traitement associé", dci_2["nom"], "APPARTIENT_A_CLASSE", classe_2,
        sources=[info_cl["source"]] if info_cl["source"] else [],
    ))

    etat, srcs_inter, av_inter = _etat_interaction_avec_alertes(dci_cible, dci_2["nom"], lignes_inter)
    _ajouter_uniques(sources_globales, srcs_inter)
    _ajouter_uniques(alertes_globales, av_inter)
    if etat.code == "trouve" and etat.niveau:
        niveau = etat.niveau
    elif etat.code == "non_couvert":
        niveau = "Non vérifiable (DCI non couverte dans le Thésaurus extrait)"
    else:
        niveau = "Aucune interaction listée dans le Thésaurus extrait (absence != garantie)"
    etapes.append(EtapeChaine(
        4, "Contrôle croisé", f"{dci_cible} + {dci_2['nom']}", "CONTROLE_INTERACTION", niveau,
        sources=srcs_inter,
        avertissements=av_inter,
    ))

    liste_str = ", ".join(noms_eqs[:5]) if noms_eqs else "aucun équivalent actif avec forme/dosage identiques"
    base_rep = f"Équivalents actifs : {liste_str}. Statut avec {dci_2['nom']} : {niveau}."

    return _finaliser_resultat(
        titre="Chaîne 2 : Substitution générique + contrôle d'interaction (4 sauts)",
        question=q,
        etapes=etapes,
        reponse_base=base_rep,
        sources_globales=sources_globales,
        docs_globaux=docs_globaux,
        alertes_globales=alertes_globales,
        details_extra={
            "equivalents_actifs": noms_eqs,
            "interaction": niveau,
            "code_interaction": etat.code,
        },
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
    sources_globales: list[str] = []
    docs_globaux: list[str] = []
    alertes_globales: list[str] = []

    m_pat = g.chercher("Marque", marque_patient)
    dci_pat = g.voisins(m_pat["id"], "MARQUE_DE_DCI")[0]
    info_pat = _arete_info(g, m_pat["id"], "MARQUE_DE_DCI")
    av_pat = _verifier_statut_marque(m_pat)
    _ajouter_uniques(sources_globales, [info_pat["source"]])
    _ajouter_uniques(docs_globaux, info_pat["doc_ids"])
    _ajouter_uniques(alertes_globales, av_pat)
    etapes.append(EtapeChaine(
        1, "DCI du traitement actuel", m_pat["nom"], "MARQUE_DE_DCI", dci_pat["nom"],
        sources=[info_pat["source"]] if info_pat["source"] else [],
        doc_ids=info_pat["doc_ids"],
        avertissements=av_pat,
    ))

    cl = g.chercher("Classe", classe_cible)
    dcis_classe = g.voisins(cl["id"], "APPARTIENT_A_CLASSE", "entrant")
    srcs_cl: list[str] = []
    for a in g.entrantes[cl["id"]]:
        if a["type"] == "APPARTIENT_A_CLASSE":
            _ajouter_uniques(srcs_cl, [f"{a['source']} ({a['id']})" if a.get("id") else a.get("source", "")])
    _ajouter_uniques(sources_globales, srcs_cl)
    etapes.append(EtapeChaine(
        2, "Expansion de la classe", cl["nom"], "APPARTIENT_A_CLASSE (entrant)", f"{len(dcis_classe)} DCI",
        sources=srcs_cl,
    ))

    alertes: list[str] = []
    srcs_inter_tot: list[str] = []
    av_inter_tot: list[str] = []
    for d in dcis_classe:
        etat, srcs_i, av_i = _etat_interaction_avec_alertes(dci_pat["nom"], d["nom"], lignes_inter)
        _ajouter_uniques(srcs_inter_tot, srcs_i)
        if etat.code == "trouve" and etat.niveau:
            alertes.append(f"{d['nom']} ({etat.niveau})")
            for av in av_i:
                if av.startswith("Conflit de niveaux"):
                    _ajouter_uniques(av_inter_tot, [av])
        elif etat.code == "non_couvert":
            _ajouter_uniques(av_inter_tot, [f"DCI « {d['nom']} » non couverte dans le Thésaurus"])

    _ajouter_uniques(sources_globales, srcs_inter_tot)
    _ajouter_uniques(alertes_globales, av_inter_tot)
    resume_alertes = ", ".join(alertes) if alertes else "Aucune interaction trouvée"
    etapes.append(EtapeChaine(
        3, "Croisement systématique", f"{dci_pat['nom']} x {len(dcis_classe)} DCI", "INTERAGIT_AVEC",
        f"{len(alertes)} alerte(s)",
        sources=srcs_inter_tot,
        avertissements=av_inter_tot,
    ))

    base_rep = f"{len(alertes)} interaction(s) détectée(s) entre {dci_pat['nom']} et la classe {cl['nom']} : {resume_alertes}."

    return _finaliser_resultat(
        titre="Chaîne 3 : Exploration d'interaction par classe thérapeutique (3 sauts)",
        question=q,
        etapes=etapes,
        reponse_base=base_rep,
        sources_globales=sources_globales,
        docs_globaux=docs_globaux,
        alertes_globales=alertes_globales,
        details_extra={
            "dci_patient": dci_pat["nom"],
            "alertes": alertes,
        },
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
    sources_globales: list[str] = []
    docs_globaux: list[str] = []
    alertes_globales: list[str] = []

    d_init = g.chercher("DCI", dci_initiale)
    atc_node = g.voisins(d_init["id"], "A_CODE_ATC")[0]
    info_atc = _arete_info(g, d_init["id"], "A_CODE_ATC")
    prefixe_atc = atc_node["nom"][:4]
    _ajouter_uniques(sources_globales, [info_atc["source"]])
    etapes.append(EtapeChaine(
        1, "Extraction famille ATC", d_init["nom"], "A_CODE_ATC", f"{atc_node['nom']} (famille {prefixe_atc})",
        sources=[info_atc["source"]] if info_atc["source"] else [],
    ))

    voisines_atc = [
        d for d in g.tous("DCI")
        if d["id"] != d_init["id"]
        and g.voisins(d["id"], "A_CODE_ATC")
        and g.voisins(d["id"], "A_CODE_ATC")[0]["nom"].startswith(prefixe_atc)
    ]
    srcs_voisines: list[str] = []
    for v in voisines_atc:
        info_v = _arete_info(g, v["id"], "A_CODE_ATC")
        _ajouter_uniques(srcs_voisines, [info_v["source"]])
    _ajouter_uniques(sources_globales, srcs_voisines)
    etapes.append(EtapeChaine(
        2, "DCI de même famille ATC", prefixe_atc, "MEME_FAMILLE_ATC", f"{len(voisines_atc)} DCI candidates",
        sources=srcs_voisines,
    ))

    d_conc = g.chercher("DCI", dci_concomitante)
    alternatives_sures: list[str] = []
    ecartees: list[str] = []
    srcs_filtre: list[str] = []
    av_filtre: list[str] = []

    for cand in voisines_atc:
        etat, srcs_c, av_c = _etat_interaction_avec_alertes(cand["nom"], d_conc["nom"], lignes_inter)
        _ajouter_uniques(srcs_filtre, srcs_c)
        if etat.code == "trouve" and etat.niveau:
            ecartees.append(f"{cand['nom']} ({etat.niveau})")
            for av in av_c:
                if av.startswith("Conflit de niveaux"):
                    _ajouter_uniques(av_filtre, [av])
        else:
            nb_marques = len(marques_de_dci(g, cand["nom"]))
            alternatives_sures.append(f"{cand['nom']} ({nb_marques} marques)")
            if etat.code == "non_couvert":
                _ajouter_uniques(av_filtre, [f"Alternative « {cand['nom']} » : non couverte dans le Thésaurus (absence != garantie)"])
            else:
                _ajouter_uniques(av_filtre, [f"Alternative « {cand['nom']} » : non listée dans le Thésaurus extrait (absence != garantie)"])

    _ajouter_uniques(sources_globales, srcs_filtre)
    _ajouter_uniques(alertes_globales, av_filtre)
    etapes.append(EtapeChaine(
        3, "Filtrage des interactions", f"Candidates vs {d_conc['nom']}", "FILTRE_INTERACTION",
        f"{len(alternatives_sures)} sûre(s) / {len(ecartees)} écartée(s)",
        sources=srcs_filtre,
        avertissements=av_filtre,
    ))

    rep = (
        f"Alternatives ATC ({prefixe_atc}) sans interaction répertoriée avec {d_conc['nom']} : "
        f"{', '.join(alternatives_sures[:6]) if alternatives_sures else 'aucune'}. "
        f"Écartées : {', '.join(ecartees[:4]) if ecartees else 'aucune'}."
    )

    return _finaliser_resultat(
        titre="Chaîne 4 : Recherche d'alternatives pharmacologiques (ATC) sûres (4 sauts)",
        question=q,
        etapes=etapes,
        reponse_base=rep,
        sources_globales=sources_globales,
        docs_globaux=docs_globaux,
        alertes_globales=alertes_globales,
        details_extra={
            "alternatives_sures": alternatives_sures,
            "ecartees": ecartees,
        },
    )