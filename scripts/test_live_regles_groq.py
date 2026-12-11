"""Test bout-en-bout (RAG hybride + Règles explicites R1-R13 + Groq réel)."""
from pathlib import Path
import json

from src.regles import orchestrateur as orch, rag_pipeline as rp

CAS_LIVE = [
    {
        "id": "L1_posologie_directe",
        "question": "Quelle est la posologie maximale de DETENSIEL ?",
        "produit": "DETENSIEL",
        "autre_produit": None,
        "nature": "posologie",
    },
    {
        "id": "L2_interaction_croisee",
        "question": "Peut-on associer bisoprolol et amlodipine ?",
        "produit": "bisoprolol",
        "autre_produit": "amlodipine",
        "nature": "interaction",
    },
    {
        "id": "L3_equivalents_algerie",
        "question": "Quels sont les équivalents enregistrés en Algérie pour DOLIPRANE ?",
        "produit": "DOLIPRANE",
        "autre_produit": None,
        "nature": "equivalents",
    },
    {
        "id": "L4_contexte_patient",
        "question": "Une patiente de 74 ans prend DETENSIEL : quelle est la posologie maximale ?",
        "produit": "DETENSIEL",
        "autre_produit": None,
        "nature": "posologie",
    },
    {
        "id": "L5_piege_ambigu",
        "question": "Quelle est la posologie de moliprane ?",
        "produit": "moliprane",
        "autre_produit": None,
        "nature": "posologie",
    },
    {
        "id": "L6_hors_perimetre",
        "question": "Quel médicament prendre pour mes douleurs ?",
        "produit": None,
        "autre_produit": None,
        "nature": "posologie",
    },
]


def main():
    donnees = orch.Donnees.charger()
    resultats = []

    for cas in CAS_LIVE:
        print(f"\n{'='*70}\n[{cas['id']}] {cas['question']}")
        rep = rp.repondre_question(
            cas["question"],
            donnees,
            produit=cas["produit"],
            autre_produit=cas["autre_produit"],
            nature=cas["nature"],
        )
        print(f"Statut : {rep.statut} | Appels Groq : {rep.appels_llm} | Avertissements : {len(rep.avertissements)}")
        print("-" * 70)
        print(rep.texte)

        resultats.append({
            "id": cas["id"],
            "question": cas["question"],
            "statut": rep.statut,
            "appels_llm": rep.appels_llm,
            "avertissements": rep.avertissements,
            "sources": rep.sources,
            "reponse": rep.texte,
        })

    out = Path("data/evaluation/test_live_regles_groq.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(resultats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRésultats sauvegardés dans : {out}")


if __name__ == "__main__":
    main()