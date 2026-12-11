from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.retrieval import bm25, hybrid, index

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = PROJECT_ROOT / "data" / "evaluation"

app = FastAPI(title="Pharmeazor API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1)
    mode: Literal["bm25", "semantic", "hybrid"] = "hybrid"
    profil: str = "sel"
    k: int = Field(default=5, ge=1, le=20)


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
    fn = retriever_map[req.mode]
    try:
        results = fn(req.question, k=req.k, profil=req.profil)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Missing index/chunk file: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Retrieval error: {exc}") from exc

    return {
        "question": req.question,
        "mode": req.mode,
        "profil": req.profil,
        "k": req.k,
        "count": len(results),
        "results": results,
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
