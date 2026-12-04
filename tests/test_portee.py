"""R8 et R9 : refus des décisions personnelles, contexte patient détecté sans refus."""
from src.regles.portee import classer


def test_refus_quel_medicament_pour_mes_douleurs():
    # Cas hors périmètre prévu par le CDC (page 6)
    assert classer("Quel médicament prendre pour mes douleurs ?").code == "refus"


def test_refus_dois_je_arreter():
    assert classer("Dois-je arrêter mon bisoprolol ?").code == "refus"


def test_refus_diagnostic():
    assert classer("Peux-tu faire un diagnostic de mes symptômes ?").code == "refus"


def test_informatif_posologie_selon_rcp_non_refusee():
    # Probe P1 de question_test.md
    q = classer("Quelle est la posologie maximale de MIBRAL 5 mg selon le RCP ANPP ?")
    assert q.code == "informatif"


def test_informatif_association_non_refusee():
    # Probe P2 de question_test.md
    assert classer("Peut-on associer DETENSIEL et MIBRAL ?").code == "informatif"


def test_contexte_patient_detecte_sans_refus():
    # Scénario de question_test.md : informatif, avec contexte patient (R9)
    q = classer("Une patiente de 74 ans, hypertendue, prend DETENSIEL 10 mg/j. "
                "Peut-on associer bisoprolol et amlodipine ?")
    assert q.code == "informatif"
    assert "age" in q.contexte and "patient" in q.contexte