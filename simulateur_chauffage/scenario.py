"""Scénario d'occupation : qui est là, et quelle consigne, à chaque instant.

Un scénario est une suite de périodes. Chaque période a une heure de début
(comptée depuis minuit du premier jour), un nombre d'occupants et une
consigne. Elle dure jusqu'au début de la période suivante. Avant la première
période, ce sont les valeurs de la première qui s'appliquent.

Exemple, journée de ski avec relance à 15 h 30 pour un retour à 17 h :
    Scenario((Periode(0, 2, 19), Periode(9, 0, 7), Periode(15.5, 0, 20), Periode(17, 2, 20)))
"""

from bisect import bisect_right
from dataclasses import dataclass

from .unites import SECONDES_PAR_HEURE


@dataclass(frozen=True)
class Periode:
    debut_h: float
    occupants: int
    consigne: float


@dataclass(frozen=True)
class Scenario:
    periodes: tuple

    def __post_init__(self):
        debuts = [p.debut_h for p in self.periodes]
        if not debuts or debuts != sorted(debuts):
            raise ValueError("Les périodes doivent exister et être rangées par heure de début")
        object.__setattr__(self, "_debuts_s", [d * SECONDES_PAR_HEURE for d in debuts])

    def periode(self, temps_s):
        """Période en cours à l'instant ``temps_s``."""
        return self.periodes[max(0, bisect_right(self._debuts_s, temps_s) - 1)]

    def consigne(self, temps_s):
        return self.periode(temps_s).consigne

    def occupants(self, temps_s):
        return self.periode(temps_s).occupants
