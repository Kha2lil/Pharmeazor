"""Pre-validation des passages récupérés par le RAG, avant envoi au LLM.

Chaque passage doit :
- appartenir à un type de source admis pour la nature de la question (R5) ;
- concerner au moins un des médicaments de la question (R3).
Les passages écartés sont signalés (INFO) et ne sont jamais envoyés au LLM.
"""
from .resultat import INFO, Constat
from .source_type import admis
from .texte import cle, normaliser_texte


def prevalider(passages, *, medicaments=(), nature="posologie"):
    """Renvoie (passages admis, constats). `medicaments` : DCI de la question (vide = pas de filtre)."""
    cles = {cle(m) for m in medicaments if m}
    admis_, constats = {}, []
    for doc_id, p in passages.items():
        if not admis(p.source, nature):
            constats.append(Constat("R5", INFO,
                                    f"Passage [{doc_id}] écarté : type {p.type_doc} non admis pour « {nature} ».",
                                    (doc_id,)))
            continue
        if cles and not any(cle(p.medicament) == c or c in normaliser_texte(p.texte) for c in cles):
            constats.append(Constat("R3", INFO,
                                    f"Passage [{doc_id}] écarté : il ne concerne pas le médicament de la question.",
                                    (doc_id,)))
            continue
        admis_[doc_id] = p
    return admis_, constats