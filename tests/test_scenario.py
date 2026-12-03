import pytest

from simulateur_chauffage.profils import profil_constant
from simulateur_chauffage.relance import confort_atteint, dichotomie, heure_relance_optimale
from simulateur_chauffage.scenario import Periode, Scenario
from simulateur_chauffage.simulation import Parametres, Simulation


def journee_ski(relance_h, arrivee_h=17.0):
    return Scenario((Periode(0, 2, 20), Periode(9, 0, 7), Periode(relance_h, 0, 20), Periode(arrivee_h, 2, 20)))


def test_periode_en_cours():
    s = journee_ski(15.0)
    assert s.consigne(8 * 3600) == 20
    assert s.consigne(10 * 3600) == 7 and s.occupants(10 * 3600) == 0
    assert s.consigne(16 * 3600) == 20 and s.occupants(18 * 3600) == 2


def test_periodes_desordonnees_refusees():
    with pytest.raises(ValueError):
        Scenario((Periode(5, 0, 7), Periode(2, 0, 20)))


def test_scenario_change_la_consigne_du_thermostat(grille):
    sim = Simulation(grille, Parametres(), profil_constant(-5.0), journee_ski(15.0))
    sim.avancer(10 * 3600)
    assert sim.thermostat.consigne == 7
    assert sim.apport_occupants.sum() == 0


def test_dichotomie():
    assert dichotomie(lambda x: x <= 3.14, 0.0, 10.0, 0.01) == pytest.approx(3.14, abs=0.01)


def test_relance_optimale_coherente(grille):
    """L'heure trouvée donne le confort, et 15 min plus tard ne le donne plus."""
    p, profil, cible = Parametres(), profil_constant(-10.0), 20.0
    h = heure_relance_optimale(grille, p, profil, journee_ski, 17.0, cible, fenetre_h=8.0, precision_h=0.25)
    assert 9.0 < h < 17.0
    assert confort_atteint(grille, p, profil, journee_ski(h), h, 17.0, cible)
    assert not confort_atteint(grille, p, profil, journee_ski(h + 0.25), h + 0.25, 17.0, cible)


def test_relance_impossible(grille):
    p = Parametres(puissance_radiateur=200.0)
    h = heure_relance_optimale(grille, p, profil_constant(-20.0), journee_ski, 17.0, 20.0, fenetre_h=4.0)
    assert h is None
