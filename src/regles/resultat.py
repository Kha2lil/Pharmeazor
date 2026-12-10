"""Type commun des constats produits par les règles."""
from dataclasses import dataclass, field

BLOQUANT = "bloquant"          # la réponse ne doit pas être affichée telle quelle
AVERTISSEMENT = "avertissement"  # affiché à l'utilisateur, la réponse reste possible
INFO = "info"


@dataclass(frozen=True)
class Constat:
    regle: str                 # identifiant R1 … R11
    gravite: str               # BLOQUANT | AVERTISSEMENT | INFO
    message: str
    preuves: tuple = field(default_factory=tuple)  # doc_id, valeurs, lignes source

    def bloquant(self):
        return self.gravite == BLOQUANT