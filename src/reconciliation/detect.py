"""F5 - Réconciliation : si deux sources divergent, retenir la plus fiable (autorité la plus basse) et le dire."""
from src.normalisation.matcher import norm


def _autorite(valeur: dict) -> int:
    """Autorite entiere, avec 999 comme repli si absente ou invalide."""
    try:
        return int(valeur.get("autorite", 999))
    except (TypeError, ValueError):
        return 999


def _valeur(valeur: dict) -> str:
    """Valeur normalisee pour comparer sans espaces, casse ni accents parasites."""
    return norm(str(valeur.get("valeur") or ""))


def reconcilier(valeurs: list[dict]) -> dict:
    """valeurs : [{"source":..., "autorite": int, "valeur": ..., "doc_id":...}]"""
    if not valeurs:
        return {"statut": "aucune_donnee"}
    meilleur = min(valeurs, key=_autorite)
    differentes = [v for v in valeurs if _valeur(v) != _valeur(meilleur)]
    if not differentes:
        return {"statut": "accord", "retenue": meilleur}
    return {"statut": "desaccord", "retenue": meilleur, "divergentes": differentes,
            "explication": f"Désaccord détecté : la source {meilleur['source']} (autorité {_autorite(meilleur)}) est retenue ; "
                           f"{', '.join(v['source'] for v in differentes)} signalée(s) comme différente(s)."}
