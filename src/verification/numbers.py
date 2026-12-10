"""F4 - Contrôle déterministe des chiffres : chaque nombre de la réponse doit figurer tel quel dans un passage cité."""
import re

NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
SEPARATEURS_MILLIERS = " \u00a0\u2007\u2008\u2009\u202f"
RE_MILLIERS = re.compile(
    rf"(?<![\d.,])(\d{{1,3}})((?:[{SEPARATEURS_MILLIERS}]+\d{{3}})+)(?!\d)"
)
RE_SEPARATEUR_MILLIERS = re.compile(rf"[{SEPARATEURS_MILLIERS}]+")


def _n(s: str) -> str:
    return s.replace(",", ".")


def _normaliser_milliers(texte: str) -> str:
    """Retire les separateurs de milliers entre groupes de trois chiffres."""

    def remplacer(m: re.Match[str]) -> str:
        return m.group(1) + RE_SEPARATEUR_MILLIERS.sub("", m.group(2))

    return RE_MILLIERS.sub(remplacer, texte)


def nombres(texte: str) -> list[str]:
    return [_n(m) for m in NOMBRE.findall(_normaliser_milliers(texte))]


def verifier(reponse: str, passages_cites: list[str]) -> dict:
    """Renvoie {ok: bool, introuvables: [...]}. Un chiffre introuvable est bloqué et signalé."""
    presents = set(nombres(" ".join(passages_cites)))
    manquants = sorted({n for n in nombres(reponse) if n not in presents})
    return {"ok": not manquants, "introuvables": manquants}
