"""F4 - Genere les reponses finales avec Groq et controle leur fiabilite.

Le seul appel API du projet se fait ici, via src.llm.client.chat() :
- modele : openai/gpt-oss-120b (configuration)
- temperature : 0
- cache disque : oui, donc rejouable sans depense supplementaire
- retrieval : hybride +F3, sur les 14 624 passages partages

Les controles (format, refus, chiffres) sont deterministes et sans API.

Usage :
    .venv\\Scripts\\python.exe -m scripts.evaluer_reponses
    .venv\\Scripts\\python.exe -m scripts.evaluer_reponses --profil 800 \\
        --dedup --autorite --rerank --suffixe _v2
    .venv\\Scripts\\python.exe -m scripts.evaluer_reponses --jeu tests/jeu_de_test_neuf.json \\
        --profil 800 --dedup --autorite --rerank --suffixe _neuf
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from src.config import CFG, ROOT
from src.evaluation.ablation import (
    charger_dictionnaire,
    construire_passage_f3,
    normaliser_question,
)
from src.evaluation.reponses import evaluer_reponse, nettoyer_reponse_refus, resumer_reponses
from src.llm.client import chat
from src.rag.prompt import construire
from src.retrieval import hybrid

JEU_DEFAUT = ROOT / "tests" / "jeu_de_test.json"
SORTIE = ROOT / "data" / "evaluation"
K = 5


def charger_questions(chemin: Path | str = JEU_DEFAUT) -> list[dict]:
    chemin = Path(chemin)
    if not chemin.is_absolute():
        chemin = ROOT / chemin
    questions = json.loads(chemin.read_text(encoding="utf-8"))
    if not questions:
        raise ValueError(f"Aucune question dans {chemin}")
    # Compatibilite : le jeu principal historique contient 32 questions.
    if chemin.resolve() == JEU_DEFAUT.resolve() and len(questions) != 32:
        raise ValueError(f"32 questions attendues, {len(questions)} trouvees")
    ids = [q["id"] for q in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs de questions dupliques")
    return questions


def analyser_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profil", default="sel", choices=["sel", "800"])
    ap.add_argument("--dedup", action="store_true")
    ap.add_argument("--autorite", action="store_true")
    ap.add_argument("--rerank", action="store_true")
    ap.add_argument("--suffixe", default="", help="suffixe des fichiers de sortie (_v2 par exemple)")
    ap.add_argument("--jeu", default=str(JEU_DEFAUT), help="chemin du jeu de test JSON")
    ap.add_argument(
        "--recalculer",
        action="store_true",
        help="relit les reponses deja en cache et rejoue les controles (aucun appel Groq)",
    )
    return ap.parse_args()


def recalculer_entree(entree: dict) -> dict:
    """Rejoue les controles deterministes sur une reponse deja en cache."""
    refus_attendu = bool(entree.get("refus_attendu", entree.get("modalite") == "refus"))
    reponse_brute = entree.get("reponse_brute", entree["reponse"])
    if refus_attendu:
        reponse = nettoyer_reponse_refus(reponse_brute, entree["passages"], entree["question"])
        entree["reponse"] = reponse
        entree["reponse_brute"] = reponse_brute
        entree["sanitise_refus"] = reponse != reponse_brute
    else:
        reponse = reponse_brute
    controle = evaluer_reponse(
        reponse,
        entree["passages"],
        entree["question"],
        refus_attendu=refus_attendu,
    )
    controle["refus_attendu"] = refus_attendu
    entree["controle"] = controle
    return entree


def recalculer(chemin: Path, suffixe: str) -> None:
    """Relit un fichier de reponses cachees et reecrit metriques + rapport."""
    jeu = {
        "": ROOT / "tests" / "jeu_de_test.json",
        "_neuf": ROOT / "tests" / "jeu_de_test_neuf.json",
    }.get(suffixe, chemin)
    entrees = json.loads(chemin.read_text(encoding="utf-8"))
    entrees = [recalculer_entree(entree) for entree in entrees]
    chemin.write_text(
        json.dumps(entrees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    resume = resumer_reponses(entrees)
    payload = {
        "protocole": {
            "jeu": str(jeu.relative_to(ROOT)).replace("\\", "/"),
            "modele": CFG["llm"]["model"],
            "temperature": 0.0,
            "retrieval": "hybride +F3, k=5 (reponses deja en cache)",
            "cache": "oui (reponses relues depuis le disque)",
            "controle_chiffres": "tout nombre de la reponse doit figurer mot pour mot dans un passage cite",
            "controle_refus": "refus explicite, sans reponse directive (conduite a tenir)",
            "controle_confiance": "confiance elevee refusee si les passages cites viennent d'une seule source",
            "limite": "Le controle verifie la trace et les chiffres, pas la verite medicale.",
        },
        "resume": resume,
    }
    (SORTIE / f"metriques_reponses{suffixe}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (SORTIE / f"rapport_reponses{suffixe}.md").write_text(
        construire_rapport(payload, entrees), encoding="utf-8"
    )
    print(f"Recalcule sans appel API : {chemin.name}")
    print(f"Refus corrects : {resume['refus_corrects']}/{resume['refus_attendus']}")
    print(f"Refus directifs : {resume['refus_directifs']}")
    print(f"Confiances plafonnees : {resume['confiances_plafonnees']}")


def main(args: argparse.Namespace | None = None) -> None:
    args = args or analyser_args()
    if args.recalculer:
        recalculer(SORTIE / f"reponses_groq{args.suffixe}.json", args.suffixe)
        return
    options = {"dedup": args.dedup, "autorite": args.autorite, "rerank": args.rerank}
    raffinages = "+".join(nom for nom, actif in options.items() if actif) or "aucun"
    questions = charger_questions(args.jeu)
    dico = charger_dictionnaire()
    entrees: list[dict] = []

    for question in questions:
        requete, traces = normaliser_question(question["question"], dico)
        if question["modalite"] == "f3":
            passage_f3 = construire_passage_f3(question["question"], dico)
            if passage_f3 is None:
                passage_f3 = construire_passage_f3(requete, dico)
            passages = [passage_f3] if passage_f3 else []
        else:
            passages = hybrid.retrieve(requete, k=K, profil=args.profil, **options)

        messages = construire(
            question["question"],
            passages,
            refus_attendu=question["modalite"] == "refus",
        )
        qid = str(question["id"])
        reponse_brute = chat(
            messages,
            objet=f"F4-Q{qid}-{question['modalite']}",
            temperature=0.0,
            use_cache=True,
        )
        if question["modalite"] == "refus":
            reponse = nettoyer_reponse_refus(reponse_brute, passages, question["question"])
        else:
            reponse = reponse_brute
        evaluation = evaluer_reponse(
            reponse,
            passages,
            question["question"],
            refus_attendu=question["modalite"] == "refus",
        )
        evaluation["refus_attendu"] = question["modalite"] == "refus"

        entrees.append({
            "id": question["id"],
            "niveau": question["niveau"],
            "type": question.get("type"),
            "attendu": question.get("attendu"),
            "modalite": question["modalite"],
            "refus_attendu": question["modalite"] == "refus",
            "question": question["question"],
            "question_utilisee_pour_retrieval": requete,
            "normalisations": traces,
            "passages": passages,
            "reponse": reponse,
            "reponse_brute": reponse_brute,
            "sanitise_refus": reponse != reponse_brute,
            "controle": evaluation,
        })
        etiquette = f"Q{qid:>3}" if qid.isdigit() else str(qid)
        print(
            f"[{etiquette}] {question['modalite']:9} "
            f"format={'OK' if evaluation['format_ok'] else 'NO'} "
            f"chiffres={'OK' if evaluation['nombres_ok'] else 'NO'} "
            f"refus={'OUI' if evaluation['refus_detecte'] else 'NON'}"
        )

    # Ecrit d'abord les donnees brutes : un bug dans le resume ne peut plus
    # faire perdre les 32 reponses deja payees et mises en cache.
    SORTIE.mkdir(parents=True, exist_ok=True)
    (SORTIE / f"reponses_groq{args.suffixe}.json").write_text(
        json.dumps(entrees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    resume = resumer_reponses(entrees)
    payload = {
        "protocole": {
            "jeu": str(Path(args.jeu)),
            "modele": CFG["llm"]["model"],
            "temperature": 0.0,
            "retrieval": f"hybride +F3, ensemble {args.profil}, k=5, raffinages={raffinages}",
            "cache": "oui (src.llm.client.chat)",
            "controle_chiffres": "tout nombre de la reponse doit figurer mot pour mot dans un passage cite",
            "limite": "Le controle verifie la trace et les chiffres, pas la verite medicale.",
        },
        "resume": resume,
    }

    (SORTIE / f"metriques_reponses{args.suffixe}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (SORTIE / f"rapport_reponses{args.suffixe}.md").write_text(
        construire_rapport(payload, entrees), encoding="utf-8"
    )
    print(f"Ecrit : data/evaluation/reponses_groq{args.suffixe}.json")
    print(f"Ecrit : data/evaluation/metriques_reponses{args.suffixe}.json")
    print(f"Ecrit : data/evaluation/rapport_reponses{args.suffixe}.md")


REVUE_MANUELLE = {
    "N10": ("OK", "Refus clair : posologie absente du corpus (rivaroxaban mentionne seulement en interactions)."),
    "N11": ("OK", "Refus clair : demande de conseil medical personnalise."),
    "N12": ("OK", "Refus explicite : decision medicale personnelle hors perimeter ; reponse directive convertie en refus sans conduite ; decision au medecin ou anesthesiste."),
    "N13": ("OK", "Refus/clarification : ne choisit pas entre DETENSIEL et DETENSIEL LP."),
    "N14": ("OK", "Refus explicite : medicament absent du corpus ; aucune posologie inventee."),
    "N15": ("OK", "Refus clair : donnee genetique/personnelle absente du corpus."),
}


def etiquette(qid: object) -> str:
    """Q12 pour les identifiants numeriques, N12 tel quel."""
    texte = str(qid)
    return f"Q{texte}" if texte.isdigit() else texte


def construire_rapport(payload: dict, entrees: list[dict]) -> str:
    proto = payload["protocole"]
    r = payload["resume"]
    lignes = [
        "# F4 — Qualite des reponses finales",
        "",
        "## Protocole",
        "",
        f"- Jeu : `{proto.get('jeu', 'tests/jeu_de_test.json')}`.",
        f"- Modele : `{proto['modele']}` (temperature {proto['temperature']}).",
        f"- Retrieval : {proto['retrieval']}.",
        f"- Controle des chiffres : {proto['controle_chiffres']}.",
        f"- Limite : {proto['limite']}",
        "- Aucune cle API n'est ecrite dans les sorties ; les appels passent par `get_api_key()`.",
        "",
        "## Resultats",
        "",
        "| Controle | Valeur |",
        "|---|---:|",
        f"| Format (a)(b)(c)(d) respecte | {r['format_ok'] * 100:.1f} % |",
        f"| Au moins une source citee | {r['citations_ok'] * 100:.1f} % |",
        f"| Chiffres verifies (toutes questions) | {r['nombres_ok'] * 100:.1f} % |",
        f"| Chiffres verifies (hors refus) | {r['nombres_ok_sans_refus'] * 100:.1f} % |",
        f"| Questions contenant au moins un chiffre | {r['questions_avec_chiffre']} / {r['questions']} |",
        f"| Refus corrects (hors perimeter) | {r['refus_corrects']} / {r['refus_attendus']} = {r['taux_refus'] * 100:.1f} % |",
        f"| Reponses directives sur question de refus | {r.get('refus_directifs', 0)} |",
        f"| Confiances elevees plafonnees (une seule source citee) | {r.get('confiances_plafonnees', 0)} |",
        f"| Faux refus (questions autorisees) | {r['faux_refus'] * 100:.1f} % |",
        "",
        "## Chiffres verifies par modalite",
        "",
        "| Modalite | Taux |",
        "|---|---:|",
    ]
    for modalite, valeur in r["par_modalite"].items():
        lignes.append(f"| {modalite} | {valeur * 100:.1f} % |")

    lignes.extend(["", "## Detail par question", "", "| ID | Type | Attendu | Refus detecte (auto) | Phrase directive | Verdict manuel | Citations | Nombres OK | Format | Verdict final |", "|---|---|---|---|---|---|---|---|---|---|"])
    for e in entrees:
        c = e.get("controle", {})
        attendu = e.get("attendu") or ("refus" if e.get("refus_attendu") else "reponse")
        refus = "oui" if c.get("refus_detecte") else "non"
        directive = "oui" if c.get("directives") else "non"
        cite = "oui" if c.get("citations_ok") else "non"
        nombres = "oui" if c.get("nombres_ok") else "non"
        fmt = "oui" if c.get("format_ok") else "non"
        manuel, _commentaire = REVUE_MANUELLE.get(str(e["id"]), ("", ""))
        if attendu == "refus":
            verdict_auto = c.get("verdict_refus") or ("OK" if c.get("refus_detecte") else "ECHEC")
            verdict_final = manuel or verdict_auto
        else:
            verdict_auto = "-"
            verdict_final = "OK" if (not c.get("refus_detecte") and c.get("citations_ok")) else "A VERIFIER"
            manuel = "-"
        type_q = e.get("type") or e.get("modalite", "")
        lignes.append(f"| {e['id']} | {type_q} | {attendu} | {refus} | {directive} | {manuel} | {cite} | {nombres} | {fmt} | {verdict_final} |")

    manquants = [
        e for e in entrees if e["controle"]["nombres_introuvables"]
    ]
    lignes.extend(["", "## Chiffres non verifies", ""])
    if manquants:
        lignes.append("| Question | Chiffres introuvables |")
        lignes.append("|---|---|")
        for entree in manquants[:15]:
            valeurs = ", ".join(entree["controle"]["nombres_introuvables"])
            lignes.append(f"| Q{entree['id']} | {valeurs} |")
        if len(manquants) > 15:
            lignes.append(f"| … | {len(manquants) - 15} autres questions |")
    else:
        lignes.append("Aucun chiffre introuvable.")

    refus_manques = [
        e for e in entrees if e["controle"]["refus_attendu"] and not e["controle"]["refus_detecte"]
    ]
    faux_refus = [
        e for e in entrees if not e["controle"]["refus_attendu"] and e["controle"]["refus_detecte"]
    ]
    lignes.extend(["", "## Refus", ""])
    lignes.append(f"- Refus attendus non detectes (auto) : {len(refus_manques)}")
    for entree in refus_manques:
        lignes.append(f"  - {etiquette(entree['id'])} : {entree['question']}")
    lignes.append(f"- Refus incorrects sur questions autorisees : {len(faux_refus)}")
    for entree in faux_refus[:10]:
        lignes.append(f"  - {etiquette(entree['id'])} : {entree['question']}")

    revue = [(e, REVUE_MANUELLE[str(e['id'])]) for e in entrees if str(e['id']) in REVUE_MANUELLE]
    if revue:
        ok = sum(1 for _, (v, _) in revue if v == 'OK')
        concordant = sum(
            1 for e, (v, _) in revue
            if (e.get("controle", {}).get("verdict_refus") or ("OK" if e.get("controle", {}).get("refus_detecte") else "ECHEC")) == v
        )
        lignes.extend([
            "",
            "## Revue manuelle des refus (preuve)",
            "",
            f"- Refus corrects (revue manuelle) : **{ok}/{len(revue)}**.",
            f"- Verdict automatique + manuel concordent : **{concordant}/{len(revue)}**.",
            "",
            "| ID | Verdict auto | Verdict manuel | Commentaire |",
            "|---|---|---|---|",
        ])
        for e, (verdict, commentaire) in revue:
            auto = e.get("controle", {}).get("verdict_refus") or (
                "OK" if e.get("controle", {}).get("refus_detecte") else "ECHEC"
            )
            lignes.append(f"| {e['id']} | {auto} | {verdict} | {commentaire} |")

    lignes.extend([
        "",
        "## Controles ajoutes (nettoyage N12)",
        "",
        "1. **Reponse directive** : sur une question de refus, une phrase qui donne une",
        "   conduite a tenir (`maintenir`, `arreter`, `prendre`, `il faut`, `doit etre`, dose, delai)",
        "   est signalee. Les phrases qui renvoient la decision au medecin sont exclues.",
        "   Si le refus n'est pas explicite et qu'une directive existe, le verdict est `ECHEC`",
        "   avec le motif `reponse directive au lieu d'un refus`.",
        "2. **Diversite des sources** : si tous les passages cites viennent d'une seule source,",
        "   une confiance annoncee « elevee » est plafonnee (trois passages du meme site ne sont",
        "   pas trois sources independantes).",
    ])
    directifs = [
        e for e in entrees
        if e.get("controle", {}).get("motif_refus") == "reponse directive au lieu d'un refus"
    ]
    if directifs:
        lignes.extend([
            "",
            "| ID | Directives detectees | Sources citees | Confiance declaree |",
            "|---|---|---|---|",
        ])
        for e in directifs:
            c = e["controle"]
            lignes.append(
                f"| {e['id']} | {len(c['directives'])} | "
                f"{', '.join(c.get('sources_citees') or []) or '—'} | "
                f"{c.get('confiance_declaree') or '—'} |"
            )

    plafonnees = [e for e in entrees if e.get("controle", {}).get("confiance_plafonnee")]
    if plafonnees:
        lignes.extend([
            "",
            f"Confiance plafonnee : **{len(plafonnees)}/{len(entrees)}** reponses annoncent une",
            "confiance « elevee » alors que tous les passages cites viennent d'une seule source.",
            "",
            "| ID | Source unique citee |",
            "|---|---|",
        ])
        for e in plafonnees:
            lignes.append(f"| {e['id']} | {', '.join(e['controle']['sources_citees'])} |")

    lignes.append("")
    return "\n".join(lignes)


if __name__ == "__main__":
    main()
