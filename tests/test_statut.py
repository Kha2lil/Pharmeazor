"""R10 : statut à partir de la nomenclature officielle, sans utiliser le champ algerie."""
from src.regles import statut as st


def test_marque_active_seule(donnees):
    # DOLI-BIEN : ligne active uniquement dans la nomenclature du 31/08/2026
    e = st.etat_marque("DOLI-BIEN", "active", donnees.nomenclature, donnees.date_nomenclature)
    assert e.code == "actif" and e.message == ""


def test_marque_hors_nomenclature_sans_utiliser_algerie(donnees):
    # DAFALGAN ADULTES : statut algerie:oui et absente de la nomenclature
    e = st.etat_marque("DAFALGAN ADULTES", "algerie:oui", donnees.nomenclature, donnees.date_nomenclature)
    assert e.code == "hors_nomenclature" and "ne figure pas" in e.message


def test_presentations_mixtes_avertissement_sans_statut_global(donnees):
    # Marques dictionnaire « active » présentes aussi en « Retraits » ou « Non renouvelés »
    trouvees = []
    for r in donnees.dico:
        if r["type"] == "marque" and r["statut"] == "active":
            e = st.etat_marque(r["marque"], r["statut"], donnees.nomenclature, donnees.date_nomenclature)
            if e.code == "mixte":
                trouvees.append((r["marque"], e))
    assert trouvees, "aucune marque mixte trouvée : vérifier la lecture de la nomenclature"
    marque, e = trouvees[0]
    assert "peuvent être retirées ou non renouvelées" in e.message
    assert "toutes les présentations" in e.message  # ne conclut pas à un statut global
    print("exemple mixte :", marque, e.feuilles)


def test_nombre_de_marques_mixtes(donnees):
    """Comptage réel : marques « active » du dictionnaire mixtes avec Retraits ou Non renouvelés."""
    n = sum(1 for r in donnees.dico if r["type"] == "marque" and r["statut"] == "active"
            and st.etat_marque(r["marque"], r["statut"], donnees.nomenclature,
                               donnees.date_nomenclature).code == "mixte")
    print("marques mixtes (dictionnaire active) :", n)
    assert n > 0