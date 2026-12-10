"""F6 - Interface Streamlit : question, réponse et contrôles, branchée sur le pipeline des règles.

Lancement (depuis la racine du projet) : streamlit run src/ui/app.py
"""
import sys
from pathlib import Path

import streamlit as st

RACINE = Path(__file__).resolve().parents[2]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from src.regles.orchestrateur import Donnees  # noqa: E402
from src.regles.rag_pipeline import repondre_question  # noqa: E402

st.set_page_config(page_title="Pharmeazor", page_icon="💊")
st.title("Pharmeazor")
st.caption("Aide à la vérification d'informations médicamenteuses — ne remplace pas l'avis du professionnel.")


@st.cache_resource
def charger_donnees():
    return Donnees.charger()


question = st.text_input("Question du pharmacien")
produit = st.text_input("Produit (facultatif)")
second = st.text_input("Second produit, pour une interaction (facultatif)")

if st.button("Chercher") and question:
    try:
        with st.spinner("Recherche, vérification et réponse…"):
            reponse = repondre_question(question, charger_donnees(),
                                        produit=produit or None, autre_produit=second or None)
    except Exception as exc:  # erreur d'infrastructure (index absent, clé API, etc.)
        st.error(f"Le pipeline n'a pas pu répondre : {exc}")
    else:
        st.markdown(f"**Statut :** `{reponse.statut}`")
        st.text(reponse.texte)
        if reponse.constats:
            with st.expander("Contrôles effectués"):
                for c in reponse.constats:
                    st.write(f"{c.regle} · {c.gravite} · {c.message}")
