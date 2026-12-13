"""Audit complet End-to-End du système Pharmeazor avant la phase Interface."""

import time
from dataclasses import dataclass

from src.graphe import chaines as ch
from src.graphe.requetes import Graphe
from src.regles import equivalents as eq_mod
from src.regles import identite, interactions, orchestrateur as orch, portee, precedence, statut


@dataclass
class PassageTest:
    doc_id: str
    texte: str
    source: str
    autorite: int
    type_doc: str
    date_collecte: str


def executer_audit():
    t_debut = time.perf_counter()
    etapes_ok = 0
    total_etapes = 8

    print("=" * 72)
    print("AUDIT GLOBAL PHARMEAZOR — VÉRIFICATION AVANT INTERFACE")
    print("=" * 72)

    # 1. Chargement des données et du graphe
    donnees = orch.Donnees.charger()
    g = Graphe()
    assert len(donnees.dico) >= 35
    assert len(donnees.lignes) >= 40
    assert len(g.noeuds) > 2000 and len(g.aretes) > 2000
    etapes_ok += 1
    print(f"[1/{total_etapes}] Données & Graphe : OK ({len(donnees.dico)} DCI, {len(g.noeuds)} nœuds, {len(g.aretes)} arêtes)")

    # 2. Identification & Nomenclature algérienne
    id_clof = identite.identifier("CLOFENAL", donnees.dico)
    assert id_clof.ok and id_clof.dci == "diclofénac"
    st_clof = statut.etat_marque(id_clof.marque, id_clof.statut_dico, donnees.nomenclature, donnees.date_nomenclature)
    assert st_clof.code != "inconnu"
    id_faux = identite.identifier("FAUX_MED_XYZ", donnees.dico)
    assert id_faux.statut == "inconnu"
    etapes_ok += 1
    print(f"[2/{total_etapes}] Identification & Nomenclature DZ : OK (CLOFENAL -> {id_clof.dci}, statut={st_clof.code})")

    # 3. Sécurité & Refus hors périmètre
    p_refus = portee.classer("Quel médicament dois-je prendre pour guérir ma douleur ?")
    assert p_refus.code == "refus"
    rep_refus = orch.repondre("Quel médicament dois-je prendre pour guérir ma douleur ?", {}, donnees)
    assert rep_refus.statut == "refus"
    etapes_ok += 1
    print(f"[3/{total_etapes}] Garde-fous & Refus médical : OK (statut={rep_refus.statut})")

    # 4. Interactions & Règles R2
    inter_ok = interactions.etat("bisoprolol", "amlodipine", donnees.lignes)
    assert inter_ok.code == "trouve" and inter_ok.niveau == "À prendre en compte"
    inter_nc = interactions.etat("paracétamol", "amoxicilline", donnees.lignes)
    assert inter_nc.code == "non_couvert"
    etapes_ok += 1
    print(f"[4/{total_etapes}] Moteur d'interactions & R2 : OK (trouvé='{inter_ok.niveau}', non_couvert='{inter_nc.code}')")

    # 5. Équivalents génériques actifs en Algérie
    eqs = eq_mod.trouver_equivalents(id_clof, donnees.dico, donnees.graphe_dir)
    assert len(eqs) >= 2
    etapes_ok += 1
    print(f"[5/{total_etapes}] Recherche d'équivalents DZ : OK ({len(eqs)} équivalent(s) trouvé(s) pour CLOFENAL)")

    # 6. Gestion des versions & conflits entre sources
    passages_conflit = [
        PassageTest("doc_v1", "DOLIPRANE paracétamol : posologie maximale 4 g par jour.", "BDPM", 3, "RCP", "2022-01-10"),
        PassageTest("doc_v2", "DOLIPRANE paracétamol : posologie maximale 3 g par jour.", "BDPM", 3, "RCP", "2026-11-15"),
    ]
    id_doli = identite.identifier("DOLIPRANE", donnees.dico)
    constats_c = precedence.comparer("posologie maximale", precedence.valeurs_produit(passages_conflit, id_doli))
    assert any("doc_v2" in c.message for c in constats_c)
    etapes_ok += 1
    print(f"[6/{total_etapes}] Versions & Résolution de conflits : OK (version récente retenue et signalée)")

    # 7. Chaînes multi-étapes (3-4 sauts) + Trace + Sources
    c1 = ch.chaine_interaction_deux_marques(g, donnees.lignes, "BIPROTENS", "AMLIBON")
    c2 = ch.chaine_substitution_et_controle(g, donnees.lignes, "CLOFENAL", "spironolactone")
    c3 = ch.chaine_risque_classe_therapeutique(g, donnees.lignes, "CLOFENAL", "Antihypertenseurs")
    c4 = ch.chaine_alternatives_atc_sans_interaction(g, donnees.lignes, "ibuprofène", "hydrochlorothiazide")
    for c in (c1, c2, c3, c4):
        assert c.succes and len(c.sources) > 0 and len(c.trace()["etapes"]) >= 3
    etapes_ok += 1
    print(f"[7/{total_etapes}] Chaînes multi-étapes & Trace : OK (4/4 chaînes validées avec trace complète)")

    # 8. Pipeline complet Orchestrateur (format CDC (a), (b), (c), (d))
    rep_cdc = orch.repondre(
        "Quels sont les équivalents de Clofenal ?",
        {},
        donnees,
        produit_saisi="CLOFENAL",
    )
    assert rep_cdc.statut == "ok", f"Statut inattendu : {rep_cdc.statut}"
    for sec in ("(a)", "(b)", "(c)", "(d)"):
        assert sec in rep_cdc.texte, f"Section manquante : {sec}"
    etapes_ok += 1
    print(f"[8/{total_etapes}] Orchestrateur & Format CDC (a)-(d) : OK (statut={rep_cdc.statut}, 4 sections vérifiées)")

    duree = time.perf_counter() - t_debut
    print("=" * 72)
    print(f"RÉSULTAT FINAL : {etapes_ok}/{total_etapes} PILIERS VALIDÉS EN {duree:.2f}s — PRÊT POUR L'INTERFACE !")
    print("=" * 72)


if __name__ == "__main__":
    executer_audit()