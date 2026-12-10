"""Normalisation des textes pour les comparaisons (R1, R3, R4, R11)."""
import re
import unicodedata


def sans_accents(s):
    s = unicodedata.normalize("NFD", str(s or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def cle(s):
    """Clé de comparaison : minuscules, sans accents, espaces simples, apostrophes droites."""
    s = str(s or "").replace("\u2019", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", sans_accents(s).lower()).strip()


def normaliser_texte(s):
    """Retire les artefacts d'extraction PDF (puces, pieds de page, numéros de page).

    Sans cette étape, deux RCP identiques produisent de faux désaccords
    (vérifié sur DETENSIEL : puces « \\uf0b7 » et « 2/9 » dans un seul des deux textes).
    """
    t = str(s or "")
    t = t.replace("\uf0b7", "·").replace("\u2019", "'").replace("\xa0", " ")
    t = re.sub(r"\bPage\s+\d+\s+sur\s+\d+\b", " ", t, flags=re.I)
    t = re.sub(r"Redirection vers le haut de page", " ", t, flags=re.I)
    t = re.sub(r"(?<![\d,.])\d{1,2}/\d{1,2}(?![\d,.])", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return cle(t)


def dose_normalisee(s):
    """« 10MG », « 10 mg », « 0,5 g » -> « 10 mg », « 0.5 g »."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(mg/kg|mg/ml|mg|µg|ug|g|ml|%)", str(s or ""), flags=re.I)
    if not m:
        return ""
    val = m.group(1).replace(",", ".")
    unite = m.group(2).lower().replace("ug", "µg")
    return f"{val} {unite}"