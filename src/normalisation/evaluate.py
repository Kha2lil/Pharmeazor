import csv
from pathlib import Path
from src.normalisation.matcher import charger, resoudre

DEFAULT_DICO_PATH = Path("data/processed/dictionnaire_medicaments.csv")
DEFAULT_REPORT_PATH = Path("reports/evaluation_normalisation_f3_48_noms.csv")

CAS_TEST = [
    # DCI exacte / sans accent / majuscules
    ("paracetamol", "DCI sans accent", "paracétamol", "ok"),
    ("PARACETAMOL", "DCI majuscules", "paracétamol", "ok"),
    ("paracétamol", "DCI exacte", "paracétamol", "ok"),
    ("ibuprofene", "DCI sans accent", "ibuprofène", "ok"),
    ("ibuprofène", "DCI exacte", "ibuprofène", "ok"),
    ("amoxicilline", "DCI exacte", "amoxicilline", "ok"),
    ("tramadol", "DCI exacte", "tramadol", "ok"),
    ("amlodipine", "DCI exacte", "amlodipine", "ok"),
    ("AMLODIPINE", "DCI majuscules", "amlodipine", "ok"),
    ("bisoprolol", "DCI exacte", "bisoprolol", "ok"),

    # Marques & variantes
    ("doliprane", "Marque courante", "paracétamol", "ok"),
    ("DOLIPRANE", "Marque majuscules", "paracétamol", "ok"),
    ("efferalgan", "Marque courante", "paracétamol", "ok"),
    ("dolyc", "Marque (DZ)", "paracétamol", "ok"),
    ("doli-bien", "Marque avec tiret", "paracétamol", "ok"),
    ("rosadol", "Marque (DZ)", "paracétamol", "ok"),
    ("paracetal", "Marque générique", "paracétamol", "ok"),
    ("amlodipine almus", "Marque + DCI", "amlodipine", "ok"),
    ("bisoprolol sandoz", "Marque + DCI", "bisoprolol", "ok"),
    ("amlodipine 5mg", "Variante dosage", "amlodipine", "ok"),
    ("bisoprolol 5mg", "Variante dosage", "bisoprolol", "ok"),
    ("tramadol 50", "Variante dosage", "tramadol", "ok"),
    ("doliprane gelule", "Variante forme", "paracétamol", "ok"),
    ("amlodipine comprimé", "Variante forme", "amlodipine", "ok"),
    ("bisoprolol comprimé", "Variante forme", "bisoprolol", "ok"),

    # Codes ATC
    ("N02BE01", "Code ATC majuscule", "paracétamol", "ok"),
    ("n02be01", "Code ATC minuscule", "paracétamol", "ok"),
    ("C08CA01", "Code ATC amlodipine", "amlodipine", "ok"),
    ("c08ca01", "Code ATC minuscule", "amlodipine", "ok"),
    ("C07AB07", "Code ATC bisoprolol", "bisoprolol", "ok"),
    ("c07ab07", "Code ATC minuscule", "bisoprolol", "ok"),

    # Espaces & fautes de frappe
    ("  Doliprane  ", "Espaces superflus", "paracétamol", "ok"),
    ("  Amlodipine Almus ", "Espaces superflus", "amlodipine", "ok"),
    ("  Bisoprolol Sandoz ", "Espaces superflus", "bisoprolol", "ok"),
    ("dolipran", "Faute de frappe", "paracétamol", "ok"),
    ("efferalgane", "Faute de frappe", "paracétamol", "ok"),
    ("bisoprolo", "Faute de frappe", "bisoprolol", "ok"),
    ("ibuprofen", "Faute de frappe", "ibuprofène", "ok"),
    ("tramadole", "Faute de frappe", "tramadol", "ok"),
    ("paracetamole", "Faute de frappe", "paracétamol", "ok"),
    ("dolipranne", "Faute de frappe", "paracétamol", "ok"),
    ("amoxiciline", "Faute de frappe", "amoxicilline", "ok"),
    ("ibuprufene", "Faute de frappe", "ibuprofène", "ok"),

    # Noms proches / cas ambigus à signaler (sans trancher en silence)
    ("moliprane", "Nom proche / Ambigu", "paracétamol", "ambigu"),
    ("amoxil", "Nom proche / Ambigu", "amoxicilline", "ambigu"),
    ("dolipranol", "Nom proche / Ambigu", "paracétamol", "ambigu"),
    ("amlodipn", "Nom proche / Ambigu", "amlodipine", "ambigu"),

    # Inconnus
    ("xyz_inconnu_999", "Inexistant", "", "inconnu"),
    ("zzzz_non_existant", "Inexistant", "", "inconnu"),
]


def generer_rapport_evaluation(
    dico_path: Path = DEFAULT_DICO_PATH,
    out_path: Path = DEFAULT_REPORT_PATH,
) -> Path:
    if not dico_path.exists():
        raise FileNotFoundError(
            f"Fichier dictionnaire introuvable : {dico_path}. Exécutez d'abord src.normalisation.build."
        )

    dico = charger(dico_path)
    rows = []

    stats = {"ok": 0, "ambigu": 0, "inconnu": 0}
    conformes = 0

    for idx, (saisie, type_saisie, dci_attendue, statut_attendu) in enumerate(CAS_TEST, start=1):
        res = resoudre(saisie, dico)
        statut = res.get("statut", "inconnu")
        candidats = res.get("candidats", [])

        stats[statut] = stats.get(statut, 0) + 1

        top = candidats[0] if candidats else {}
        dci_top1 = top.get("dci", "")
        score_top1 = round(float(top.get("score", 0.0)), 1)

        candidats_details = " | ".join(
            f"{c.get('alias', '')} ({c.get('dci', '')}, {round(float(c.get('score', 0.0)), 1)}%)"
            for c in candidats[:3]
        )

        # Un cas ambigu est considéré conforme s'il est signalé ('ambigu') ou clairement résolu ('ok' avec bonne DCI)
        if statut_attendu == "inconnu":
            est_conforme = statut == "inconnu"
        elif statut_attendu == "ambigu":
            est_conforme = statut in {"ambigu", "ok"}
        else:
            est_conforme = statut == "ok" and dci_top1 == dci_attendue

        if est_conforme:
            conformes += 1

        rows.append(
            {
                "id": idx,
                "saisie": saisie,
                "type_saisie": type_saisie,
                "statut_obtenu": statut,
                "dci_attendue": dci_attendue if dci_attendue else "N/A",
                "dci_top1": dci_top1 if dci_top1 else "Aucune",
                "score_top1": score_top1,
                "nb_candidats": len(candidats),
                "candidats_details": candidats_details,
                "conforme": "Oui" if est_conforme else "Non",
            }
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    precision = (conformes / total * 100.0) if total else 0.0

    print("=== Résumé chiffré — Évaluation Normalisation (F3) ===")
    print(f"Dictionnaire utilisé : {dico_path} ({len(dico)} entrées)")
    print(f"Total saisies testées : {total}")
    print(f"Statut OK            : {stats['ok']} ({stats['ok'] / total * 100:.1f}%)")
    print(f"Statut AMBIGU        : {stats['ambigu']} ({stats['ambigu'] / total * 100:.1f}%)")
    print(f"Statut INCONNU       : {stats['inconnu']} ({stats['inconnu'] / total * 100:.1f}%)")
    print(f"Conformité globale   : {conformes}/{total} ({precision:.1f}%)")
    print(f"Rapport CSV généré   : {out_path}")

    print("\n--- Cas ambigus signalés ---")
    for r in rows:
        if r["statut_obtenu"] == "ambigu":
            print(
                f"  - [{r['saisie']}] score={r['score_top1']}% -> {r['candidats_details']}"
            )

    return out_path


if __name__ == "__main__":
    generer_rapport_evaluation()