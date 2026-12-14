from __future__ import annotations

import csv
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.regles import orchestrateur, rag_pipeline
from src.retrieval import bm25, hybrid, index

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = PROJECT_ROOT / "data" / "evaluation"

app = FastAPI(title="Pharmeazor API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def _get_donnees():
    return orchestrateur.Donnees.charger(racine=PROJECT_ROOT)


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1)
    mode: Literal["bm25", "semantic", "hybrid"] = "hybrid"
    profil: str = "sel"
    k: int = Field(default=5, ge=1, le=20)
    produit: str | None = None
    autre_produit: str | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "project_root": str(PROJECT_ROOT),
        "default_profile": "sel",
    }


@app.post("/api/search")
def search(req: SearchRequest) -> dict[str, Any]:
    retriever_map = {
        "bm25": bm25.retrieve,
        "semantic": index.retrieve,
        "hybrid": hybrid.retrieve,
    }
    retriever_fn = retriever_map[req.mode]

    try:
        donnees = _get_donnees()
        rep = rag_pipeline.repondre_question(
            req.question,
            donnees,
            produit=req.produit or None,
            autre_produit=req.autre_produit or None,
            retriever=retriever_fn,
            profil=req.profil,
            k=max(req.k, 10),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Fichier de données manquant : {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur lors du traitement : {exc}") from exc

    # Si statut != "ok" (refus, inconnu, clarification, insuffisant, bloque) -> abstention stricte
    if rep.statut != "ok":
        return {
            "question": req.question,
            "mode": req.mode,
            "profil": req.profil,
            "k": req.k,
            "statut": rep.statut,
            "message_securite": rep.texte,
            "avertissements": list(rep.avertissements or ()),
            "constats": [str(c) for c in (rep.constats or ())],
            "count": 0,
            "results": [],
        }

    # Filtrage strict : n'afficher QUE les extraits réellement cités et validés dans la réponse
    cites = {str(s).strip() for s in (rep.sources or ()) if s}
    uniquement_nomenclature = (
        bool(cites)
        and all("nomenclature officielle" in s.lower() for s in cites)
    )

    filtered_results = []
    if cites and not uniquement_nomenclature:
        raw_chunks = retriever_fn(req.question, k=max(req.k, 20), profil=req.profil)
        vus_doc_ids = set()
        for c in raw_chunks:
            doc_id = str(c.get("doc_id") or "").strip()
            if not doc_id or doc_id in vus_doc_ids:
                continue
            if doc_id in cites or any(f"[{doc_id}]" in s or doc_id in s for s in cites):
                vus_doc_ids.add(doc_id)
                meta = donnees.documents.get(doc_id, {}) if isinstance(donnees.documents, dict) else {}
                if not isinstance(meta, dict):
                    meta = vars(meta) if hasattr(meta, "__dict__") else {}
                enriched = {
                    **c,
                    "medicament": c.get("medicament") or meta.get("medicament", ""),
                    "source": c.get("source") or meta.get("source", ""),
                    "autorite": c.get("autorite") or meta.get("autorite", ""),
                    "date_collecte": c.get("date_collecte") or meta.get("date_collecte", ""),
                    "url": c.get("url") or meta.get("url", ""),
                }
                filtered_results.append(enriched)

    return {
        "question": req.question,
        "mode": req.mode,
        "profil": req.profil,
        "k": req.k,
        "statut": rep.statut,
        "reponse_regles": rep.texte,
        "sources": list(rep.sources or ()),
        "avertissements": list(rep.avertissements or ()),
        "constats": [str(c) for c in (rep.constats or ())],
        "count": len(filtered_results),
        "results": filtered_results[: req.k],
    }


@app.get("/api/graph/chains")
def graph_chains() -> dict[str, Any]:
    candidates = [
        EVAL_DIR / "chaines_multi_etapes.json",
        PROJECT_ROOT / "chaines_multi_etapes.json",
    ]
    for path in candidates:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return {"source": str(path), "chains": data}
    raise HTTPException(status_code=404, detail="chaines_multi_etapes.json not found.")


@app.get("/api/evaluation/summary")
def evaluation_summary(limit_questions: int = Query(default=30, ge=1, le=200)) -> dict[str, Any]:
    summary: dict[str, Any] = {}

    csv_path = EVAL_DIR / "evaluation_30_questions.csv"
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        exact_ok = sum(1 for r in rows if str(r.get("conforme_exact", "")).strip().lower() in {"1", "true", "oui", "yes"})
        summary["evaluation_30_questions"] = {
            "total_rows": len(rows),
            "conforme_exact_count": exact_ok,
            "conforme_exact_pct": round((exact_ok / len(rows)) * 100, 2) if rows else 0.0,
            "questions": rows[:limit_questions],
        }

    for fname in ("metriques_reponses.json", "metriques_reponses_neuf.json"):
        fpath = EVAL_DIR / fname
        if fpath.exists():
            summary[fname.replace(".json", "")] = json.loads(fpath.read_text(encoding="utf-8"))

    if not summary:
        raise HTTPException(status_code=404, detail="No evaluation files found under data/evaluation.")

    return summary
