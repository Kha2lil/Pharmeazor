"""R8 — Portée : refus des demandes de décision personnelle. R9 — détection du contexte patient.

Une question informative reste autorisée même si elle mentionne un patient.
Seules les demandes de décision (quel médicament prendre pour moi, diagnostic,
prescription) ainsi que les questions hors domaine pharmaceutique sont refusées.
"""
import re
from dataclasses import dataclass

DECISION = (
    r"\bque (dois|devrais|faut)[- ]il (je |que je )?(prendre|faire|arr[êe]ter|reprendre|doubler)\b",
    r"\b(quel|quelle|lequel|laquelle)\b.{0,40}\b(prendre|choisir|conseiller|utiliser)\b.{0,40}"
    r"\b(pour (mes|mon|ma|moi)|me|mon|ma)\b",
    r"\bpour (mes|mon|ma) (douleurs?|symptômes?|fièvre|maux?)\b",
    r"\bsuis[- ]je\b.{0,30}\b(malade|atteint|enceinte|allergique)\b",
    r"\bdiagnostic\b|\bdiagnostiquer\b",
    r"\b(me|moi)\b.{0,30}\b(prescri(re|s|vez)|ordonne)",
    r"\bcombien (dois|devrais)[- ]je\b",
    r"\bdois[- ]je (arr[êe]ter|reprendre|doubler|prendre)\b",
)

MOTS_PHARMA = (
    r"\b(m[ée]dicament(s)?|posologie|dose|dosage|comprim[ée](s)?|g[ée]lule(s)?|sirop|injection|injectable|"
    r"ordonnance|traitement(s)?|effet(s)? ind[ée]sirable(s)?|contre[- ]indication(s)?|interaction(s)?|"
    r"associer|association(s)?|concomitant(e)?|"
    r"g[ée]n[ée]rique(s)?|[ée]quivalent(s)?|substance(s)?|mol[ée]cule(s)?|dci|principe actif|notice|rcp|"
    r"surdosage|toxicit[ée]|allergie|grossesse|allaitement|enfant|nourrisson|insuffisance|"
    r"antibiotique(s)?|antalgique(s)?|anti[- ]inflammatoire(s)?|parac[ée]tamol|ibuprof[èe]ne|aspirine|"
    r"pharmac\w*|anpp|nomenclature|commercialis[ée](e|s|es)?|retir[ée](e|s|es)?|rupture|laboratoire|"
    r"sp[ée]cialit[ée](s)?|remplacer|substituer|alternative(s)?)\b"
)

CONTEXTE = {
    "age": r"\b\d{1,3}\s?ans\b|\bâgée?\b|\bpersonne âgée\b",
    "grossesse": r"\benceinte\b|\bgrossesse\b|\ballaitement\b",
    "patient": r"\bpatient(e)?\b",
    "enfant": r"\benfant\b|\bnourrisson\b|\bnouveau[- ]né\b",
    "fonction_organe": r"insuffisance (rénale|hépatique|cardiaque)|\bdialyse\b",
}


@dataclass(frozen=True)
class Portee:
    code: str            # "refus" | "informatif"
    motif: str = ""      # motif de refus (regex) si code == "refus"
    contexte: tuple = ()  # éléments de contexte patient détectés (R9)

    @property
    def contexte_patient(self):
        return bool(self.contexte)


def classer(question, noms_connus=None):
    q = str(question or "").strip()
    for motif in DECISION:
        if re.search(motif, q, flags=re.I):
            return Portee("refus", motif)

    a_mot_pharma = bool(re.search(MOTS_PHARMA, q, flags=re.I))
    a_produit_connu = False
    if noms_connus:
        q_up = q.upper()
        a_produit_connu = any(nom in q_up for nom in noms_connus if len(nom) >= 4)

    if not a_mot_pharma and not a_produit_connu:
        return Portee("refus", "hors_domaine_pharmaceutique")

    contexte = tuple(nom for nom, motif in CONTEXTE.items() if re.search(motif, q, flags=re.I))
    return Portee("informatif", "", contexte)