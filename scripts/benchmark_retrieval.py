"""F4 - Benchmark retrieval : keyword (BM25) vs semantic/vector vs hybrid.

Calcule `Recall@k` et `MRR`. Trois modes :

- `fixture` : petit corpus synthetique hors-ligne (aucun modele, aucun
  telechargement, aucune donnee inventee ; mecanique uniquement, pas une
  evaluation clinique).
- `index`   : retrievers reels `bm25`, `semantic`, `hybrid` sur l'index
  EXISTANT sous `data/`, avec un jeu de questions + pertinences (`--jeu`).
  Les questions sans pertinent de reference sont exclues et signalees ;
  sans aucune pertinence, aucun chiffre n'est invente.
- `auto`    : `index` si `--jeu` est fourni, sinon `fixture`.

Jeu `--jeu` (JSON ou JSONL), une question par entree ::

    {"id": "Q1", "question": "...", "pertinents": ["chunk_id", ...]}

alias acceptes : `relevant`, `relevant_ids`, `relevant_doc_ids`, `doc_ids`,
`chunk_ids`. `--champ doc_id` compare par document au lieu de par chunk.

Exemples ::

    .venv\\Scripts\\python.exe -m scripts.benchmark_retrieval
    .venv\\Scripts\\python.exe -m scripts.benchmark_retrieval --mode fixture --k 3
    .venv\\Scripts\\python.exe -m scripts.benchmark_retrieval \
        --mode index --jeu data/evaluation/qrels_retrieval.json --profil 800 --k 5
"""
from __future__ import annotations

import argparse
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

from src.evaluation.retrieval_benchmark import (
    K_DEFAUT,
    benchmark_fixture,
    charger_questions_pertinence,
    comparer_retrievers,
)


def _retrievers_reels(profil: str, choix: list[str]):
    """Construit les retrievers reels (BM25 / semantic / hybrid) sans telecharger."""
    from src.retrieval import bm25, hybrid, index

    aliases = {"keyword": "bm25", "vector": "semantic", "mots_cles": "bm25"}
    retrievers = {}

    def bm25_retrieve(question: str, k: int) -> list[dict]:
        return bm25.retrieve(question, k=k, profil=profil)

    def semantic_retrieve(question: str, k: int) -> list[dict]:
        return index.retrieve(question, k=k, profil=profil)

    def hybrid_retrieve(question: str, k: int) -> list[dict]:
        return hybrid.retrieve(question, k=k, profil=profil)

    disponibles = {"bm25": bm25_retrieve, "semantic": semantic_retrieve, "hybrid": hybrid_retrieve}
    for nom in choix:
        nom = aliases.get(nom.strip().lower(), nom.strip().lower())
        if nom not in disponibles:
            raise SystemExit(
                f"Retriever inconnu : {nom!r} (attendu : {sorted(disponibles)} ; alias {sorted(aliases)})"
            )
        retrievers[nom] = disponibles[nom]
    return retrievers


def _afficher(rapports: dict[str, dict], k: int, champ: str, mode: str) -> None:
    print(f"Mode={mode}  k={k}  champ={champ}")
    print(f"{'Retriever':<12} {'Recall@k':>10} {'MRR':>10} {'evalues':>8} {'sans pert.':>11}")
    print("-" * 56)
    for nom, rapport in rapports.items():
        recall = rapport["recall@k"]
        mrr = rapport["mrr"]
        recall_txt = f"{recall:.3f}" if recall is not None else "n/a"
        mrr_txt = f"{mrr:.3f}" if mrr is not None else "n/a"
        print(
            f"{nom:<12} {recall_txt:>10} {mrr_txt:>10} "
            f"{rapport['n_questions_evaluees']:>8} {rapport['n_questions_sans_pertinent']:>11}"
        )
    exclues = sorted({qid for r in rapports.values() for qid in r["questions_sans_pertinent"]})
    if exclues:
        print("\nQuestions sans pertinent de reference (exclues, pas comptees comme echecs) :")
        for qid in exclues:
            print(f"  - {qid}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark retrieval Recall@k + MRR (BM25 / semantic / hybrid).")
    parser.add_argument("--mode", choices=["auto", "fixture", "index"], default="auto")
    parser.add_argument("--jeu", help="JSON/JSONL : questions + pertinents (qrels retrieval).")
    parser.add_argument("--profil", default="800", help="Profil de chunks existant (defaut : 800).")
    parser.add_argument("--k", type=int, default=K_DEFAUT, help=f"k pour Recall@k / MRR (defaut : {K_DEFAUT}).")
    parser.add_argument("--champ", default="chunk_id", choices=["chunk_id", "doc_id"], help="Champ de matching.")
    parser.add_argument("--retrievers", default="bm25,semantic,hybrid", help="Liste separee par virgules.")
    parser.add_argument("--sortie", help="Ecrit le rapport JSON ici (rien n'est ecrit par defaut).")
    args = parser.parse_args()

    if args.k <= 0:
        print("Erreur : --k doit etre >= 1.", file=sys.stderr)
        return 2

    mode = args.mode
    if mode == "auto":
        mode = "index" if args.jeu else "fixture"

    if mode == "fixture":
        print("MODE FIXTURE : corpus + questions synthetiques ; verification de la mecanique, pas une evaluation clinique.")
        print("Retriever `semantic` = proxy trigrammes deterministe hors-ligne, pas un modele vectoriel reel.")
        rapports = benchmark_fixture(k=args.k, champ=args.champ)
    else:  # index
        if not args.jeu:
            print("Erreur : --mode index exige --jeu (questions + pertinents). Aucun chiffre n'est invente.", file=sys.stderr)
            return 2
        try:
            questions = charger_questions_pertinence(args.jeu)
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            print(f"Erreur : {exc}", file=sys.stderr)
            return 2

        scorables = [q for q in questions if q["pertinents"]]
        print(f"Mode index : profil={args.profil} ; questions={len(questions)} ; avec pertinents={len(scorables)} ; jeu={args.jeu}")
        if not scorables:
            print(
                "Aucune question avec pertinent de reference : Recall@k et MRR ne peuvent pas etre calcules. "
                "Aucun chiffre n'est invente.",
                file=sys.stderr,
            )
            return 2
        print("Retrievers reels sur l'index existant (aucun telechargement de donnees supplementaire).")

        choix = [nom for nom in args.retrievers.split(",") if nom.strip()]
        retrievers = _retrievers_reels(args.profil, choix)
        try:
            rapports = comparer_retrievers(retrievers, questions, k=args.k, champ=args.champ)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Erreur : {exc}", file=sys.stderr)
            print("Construisez d'abord l'index (scripts.construire_chunks + scripts.construire_index), ou utilisez --mode fixture.", file=sys.stderr)
            return 2

    _afficher(rapports, k=args.k, champ=args.champ, mode=mode)

    if args.sortie:
        from pathlib import Path

        cible = Path(args.sortie)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(
            json.dumps({"mode": mode, "k": args.k, "champ": args.champ, "rapports": rapports}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nRapport JSON ecrit : {cible}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
