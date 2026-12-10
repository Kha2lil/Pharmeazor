"""Benchmark retrieval : Recall@k et MRR, keyword (BM25) vs semantic vs hybrid.

Tout est local et hors API. Deux usages :

- `mode="fixture"` : petit corpus synthetique, deterministe, sans modele ni
  telechargement ; verifie la mecanique Recall@k / MRR et la comparaison des
  trois retrievers. Ce n'est PAS une evaluation clinique.
- `mode="index"` (retrievers reels `bm25`, `semantic`, `hybrid`) : rejoue des
  questions avec pertinences (`pertinents`, alias `relevant`, `relevant_ids`,
  `relevant_doc_ids`, `doc_ids`, `chunk_ids`) sur l'index deja construit sous
  `data/`. Aucune donnee ni score n'est invente : sans pertinence de
  reference, aucune metrique n'est calculee.

Champs d'une question ::

    {"id": "Q1", "question": "...", "pertinents": ["chunk_id_1", ...]}

La pertinence peut etre au niveau `chunk_id` (defaut) ou `doc_id`
(`champ="doc_id"`, selon le champ de matching choisi dans `evaluer_retriever`).

Metriques ::

    Recall@k(query) = |top_k ∩ pertinents| / |pertinents|
    MRR             = moyenne( 1 / rang_premier_pertinent )  (0 si aucun)

Recall@k et MRR sont macro-moyennes sur les questions qui possedent au moins
un pertinent ; les questions sans pertinent de reference sont signalees et
exclues, pas comptees comme echecs.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Callable, Iterable, Sequence

# Un retriever renvoie des dicts classes (chunk_id/doc_id/...), k resultats max.
Retriever = Callable[[str, int], list[dict]]

K_DEFAUT = 5

# Alias acceptes pour le champ de matching.
CHAMPS_PERTINENTS = (
    "pertinents",
    "relevant",
    "relevant_ids",
    "relevant_doc_ids",
    "doc_ids",
    "chunk_ids",
)


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------
def _texte(resultat: dict) -> str:
    return resultat.get("texte_embedding") or resultat.get("texte", "")


def _ids(resultats: Iterable, champ: str) -> list[str]:
    """Suite ordonnee des identifiants (chaine) pour `champ`, sans les vides."""
    identifiants: list[str] = []
    for resultat in resultats:
        if isinstance(resultat, dict):
            valeur = resultat.get(champ)
        else:  # une liste d'identifiants bruts est acceptee
            valeur = resultat
        if valeur is None:
            continue
        valeur = str(valeur)
        if not valeur:
            continue
        identifiants.append(valeur)
    return identifiants


def _pertinents_set(pertinents: Iterable[str]) -> set[str]:
    return {str(p) for p in pertinents if p is not None and str(p) != ""}


def _pertinents_de(entree: dict) -> list[str]:
    for cle in CHAMPS_PERTINENTS:
        if cle in entree and entree[cle]:
            valeur = entree[cle]
            if isinstance(valeur, str):
                return [valeur]
            return [str(p) for p in valeur]
    return []


def _question_de(entree: dict) -> str:
    for cle in ("question", "query", "requete"):
        if entree.get(cle):
            return str(entree[cle])
    raise ValueError(f"Question sans champ 'question' : {entree!r}")


# ---------------------------------------------------------------------------
# Metriques par question
# ---------------------------------------------------------------------------
def recall_at_k(
    resultats: Iterable,
    pertinents: Iterable[str],
    k: int,
    champ: str = "chunk_id",
) -> float:
    """Recall@k pour UNE question : pertinents retrouves dans le top k / total."""
    pertinents_set = _pertinents_set(pertinents)
    if not pertinents_set:
        raise ValueError("Recall@k exige au moins un pertinent de reference.")
    if k <= 0:
        return 0.0
    recuperes = set(_ids(list(resultats)[:k], champ)) & pertinents_set
    return len(recuperes) / len(pertinents_set)


def reciprocal_rank(
    resultats: Iterable,
    pertinents: Iterable[str],
    k: int | None = None,
    champ: str = "chunk_id",
) -> float:
    """1 / rang du premier resultat pertinent dans le top k (0 si aucun)."""
    pertinents_set = _pertinents_set(pertinents)
    if not pertinents_set:
        raise ValueError("MRR exige au moins un pertinent de reference.")
    identifiants = _ids(resultats, champ)
    limite = len(identifiants) if k is None else k
    if limite <= 0:
        return 0.0
    for rang, identifiant in enumerate(identifiants, start=1):
        if rang > limite:
            break
        if identifiant in pertinents_set:
            return 1.0 / rang
    return 0.0


# Alias concise
rr = reciprocal_rank


def mrr(
    listes_resultats: Sequence[Iterable],
    pertinents_listes: Sequence[Iterable[str]],
    k: int | None = None,
    champ: str = "chunk_id",
) -> float:
    """MRR macro sur plusieurs questions ; les questions sans pertinent sont ignores."""
    scores: list[float] = []
    for resultats, pertinents in zip(listes_resultats, pertinents_listes):
        pertinents_set = _pertinents_set(pertinents)
        if not pertinents_set:
            continue
        scores.append(reciprocal_rank(resultats, pertinents_set, k=k, champ=champ))
    return sum(scores) / len(scores) if scores else 0.0


# ---------------------------------------------------------------------------
# Evaluation de retrievers
# ---------------------------------------------------------------------------
def evaluer_retriever(
    retriever: Retriever,
    questions: Sequence[dict],
    k: int = K_DEFAUT,
    champ: str = "chunk_id",
    *,
    nom: str | None = None,
) -> dict:
    """Recall@k + MRR macro pour UN retriever sur un jeu de questions avec pertinences."""
    if k <= 0:
        raise ValueError("k doit etre >= 1.")

    recalls: list[float] = []
    rr: list[float] = []
    details: list[dict] = []
    sans_pertinent: list[str] = []

    for rang, entree in enumerate(questions, start=1):
        question = _question_de(entree)
        pertinents = _pertinents_de(entree)
        identifiant = str(entree.get("id", entree.get("qid", rang)))
        if not _pertinents_set(pertinents):
            sans_pertinent.append(identifiant)
            continue

        resultats = retriever(question, k)
        recall = recall_at_k(resultats, pertinents, k=k, champ=champ)
        score_rr = reciprocal_rank(resultats, pertinents, k=k, champ=champ)
        recalls.append(recall)
        rr.append(score_rr)

        ids_recuperes = _ids(resultats, champ)
        pertinents_set = _pertinents_set(pertinents)
        premier = next(
            (pos for pos, ident in enumerate(ids_recuperes[:k], start=1) if ident in pertinents_set),
            None,
        )
        details.append({
            "id": identifiant,
            "question": question,
            "recall@k": recall,
            "mrr": score_rr,
            "premier_pertinent_rang": premier,
            "n_pertinents": len(pertinents_set),
            "n_recuperes": len(ids_recuperes[:k]),
            "ids_recuperes": ids_recuperes[:k],
            "pertinents": sorted(pertinents_set),
        })

    n = len(recalls)
    return {
        "retriever": nom,
        "k": k,
        "champ": champ,
        "recall@k": sum(recalls) / n if n else None,
        "mrr": sum(rr) / n if n else None,
        "n_questions": len(questions),
        "n_questions_evaluees": n,
        "n_questions_sans_pertinent": len(sans_pertinent),
        "questions_sans_pertinent": sans_pertinent,
        "par_question": details,
    }


def comparer_retrievers(
    retrievers: dict[str, Retriever],
    questions: Sequence[dict],
    k: int = K_DEFAUT,
    champ: str = "chunk_id",
) -> dict[str, dict]:
    """Compare `recall@k` et `mrr` pour keyword/BM25, semantic, hybrid, etc."""
    if not retrievers:
        raise ValueError("Aucun retriever a comparer.")
    scorables = [q for q in questions if _pertinents_set(_pertinents_de(q))]
    if not scorables:
        raise ValueError(
            "Aucune question avec pertinent de reference : Recall@k et MRR "
            "ne peuvent pas etre calcules. Aucun chiffre n'est invente."
        )
    return {
        nom: evaluer_retriever(retriever, questions, k=k, champ=champ, nom=nom)
        for nom, retriever in retrievers.items()
    }


def charger_questions_pertinence(chemin: str) -> list[dict]:
    """Charge un jeu JSON / JSONL de questions avec pertinences (sans rien inventer)."""
    from pathlib import Path

    source = Path(chemin)
    if not source.exists():
        raise FileNotFoundError(f"Jeu de pertinences introuvable : {source}")
    if source.suffix.lower() == ".jsonl":
        brut = [json.loads(ligne) for ligne in source.read_text(encoding="utf-8-sig").splitlines() if ligne.strip()]
    else:
        brut = json.loads(source.read_text(encoding="utf-8-sig"))
    if isinstance(brut, dict):
        brut = brut.get("questions", [])
    if not isinstance(brut, list):
        raise ValueError("Le jeu de pertinences doit etre une liste de questions ou {'questions': [...]}.")

    questions: list[dict] = []
    for entree in brut:
        question = _question_de(entree)
        pertinents = _pertinents_de(entree)
        questions.append({
            "id": entree.get("id", entree.get("qid", len(questions) + 1)),
            "question": question,
            "pertinents": pertinents,
        })
    return questions


# ---------------------------------------------------------------------------
# Fixture synthetique hors-ligne (mecanique uniquement, pas de clinique)
# ---------------------------------------------------------------------------
def _replier_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _mots(texte: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _replier_accents(texte))


def _trigrammes(texte: str) -> set[str]:
    compacte = re.sub(r"\s+", " ", _replier_accents(texte)).strip()
    if len(compacte) < 3:
        return {compacte} if compacte else set()
    return {compacte[i:i + 3] for i in range(len(compacte) - 2)}


def _resultat(chunk: dict, score: float, rang: int) -> dict:
    objet = dict(chunk)
    objet["score"] = float(score)
    objet["rank"] = rang
    return objet


def _classement(scores: list[tuple[float, dict]], k: int) -> list[dict]:
    classes = sorted(
        (x for x in scores if x[0] > 0),
        key=lambda x: (-x[0], x[1]["chunk_id"]),
    )[:k]
    return [_resultat(chunk, score, rang) for rang, (score, chunk) in enumerate(classes, start=1)]


def _retriever_bm25_fixture(chunks: list[dict]) -> Retriever:
    """Vrai BM25 (`BM25Okapi`) sur un corpus en memoire, sans profil disque."""
    from rank_bm25 import BM25Okapi

    from src.retrieval.bm25 import tokeniser

    corpus = [tokeniser(_texte(chunk)) or ["_vide_"] for chunk in chunks]
    index = BM25Okapi(corpus)

    def retrieve(question: str, k: int) -> list[dict]:
        if k <= 0:
            return []
        requete = tokeniser(question)
        if not requete:
            return []
        scores = index.get_scores(requete)
        return _classement([(float(s), c) for s, c in zip(scores, chunks)], k)

    return retrieve


def _retriever_trigrammes_fixture(chunks: list[dict]) -> Retriever:
    """Proxy semantic deterministe (trigrammes) ; PAS un vrai modele vectoriel."""
    prepare = [(c, _trigrammes(_texte(c))) for c in chunks]

    def retrieve(question: str, k: int) -> list[dict]:
        if k <= 0:
            return []
        q = _trigrammes(question)
        if not q:
            return []
        scores: list[tuple[float, dict]] = []
        for chunk, trigrammes in prepare:
            if not trigrammes:
                continue
            similarite = len(q & trigrammes) / len(q | trigrammes)
            scores.append((similarite, chunk))
        return _classement(scores, k)

    return retrieve


def _retriever_hybrid_fixture(chunks: list[dict]) -> Retriever:
    """Fusion RRF des deux retrievers fixture (k=60), sans services externes."""
    mots = _retriever_bm25_fixture(chunks)
    trigrammes = _retriever_trigrammes_fixture(chunks)
    rrf_k = 60

    def retrieve(question: str, k: int) -> list[dict]:
        if k <= 0:
            return []
        listes = [mots(question, max(k, 10)), trigrammes(question, max(k, 10))]
        scores: dict[str, float] = {}
        par_id = {c["chunk_id"]: c for c in chunks}
        for liste in listes:
            for resultat in liste:
                identifiant = resultat["chunk_id"]
                scores[identifiant] = scores.get(identifiant, 0.0) + 1.0 / (rrf_k + resultat["rank"])
        meilleurs = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:k]
        return [
            _resultat(par_id[identifiant], score, rang)
            for rang, (identifiant, score) in enumerate(meilleurs, start=1)
        ]

    return retrieve


def jeu_fixture() -> dict:
    """Mini-benchmark synthetique deterministe (aucune donnee clinique).

    Les chunks, questions et pertinents sont fabriques uniquement pour tester
    la mecanique Recall@k / MRR hors-ligne ; ce ne sont pas des evaluations
    medicales ni des resultats reels.
    """
    chunks = [
        {"chunk_id": "fx:1", "doc_id": "doc:a", "texte": "le chat noir dort sur le tapis"},
        {"chunk_id": "fx:2", "doc_id": "doc:b", "texte": "le chien joue dans le jardin"},
        {"chunk_id": "fx:3", "doc_id": "doc:c", "texte": "paris est la capitale de la france"},
        {"chunk_id": "fx:4", "doc_id": "doc:d", "texte": "le chat blanc boit du lait"},
        {"chunk_id": "fx:5", "doc_id": "doc:e", "texte": "la capitale de l'italie est rome"},
        {"chunk_id": "fx:6", "doc_id": "doc:a", "texte": "le chat noir boit du lait"},
        {"chunk_id": "fx:7", "doc_id": "doc:c", "texte": "la france est un pays d'europe"},
        {"chunk_id": "fx:8", "doc_id": "doc:b", "texte": "le jardin contient un chien"},
    ]
    questions = [
        {"id": "F1", "question": "chat noir", "pertinents": ["fx:1", "fx:6"]},
        {"id": "F2", "question": "capitale de la france", "pertinents": ["fx:3"]},
        {"id": "F3", "question": "chien dans le jardin", "pertinents": ["fx:2", "fx:8"]},
        {"id": "F4", "question": "chat noir lait", "pertinents": ["fx:1", "fx:4", "fx:6"]},
    ]
    retrievers = {
        "bm25": _retriever_bm25_fixture(chunks),
        "semantic": _retriever_trigrammes_fixture(chunks),
        "hybrid": _retriever_hybrid_fixture(chunks),
    }
    return {"chunks": chunks, "questions": questions, "retrievers": retrievers}


def benchmark_fixture(k: int = K_DEFAUT, champ: str = "chunk_id") -> dict[str, dict]:
    """Lance la comparaison keyword/semantic/hybrid sur le jeu fixture synthetique."""
    fixture = jeu_fixture()
    return comparer_retrievers(fixture["retrievers"], fixture["questions"], k=k, champ=champ)
