import pytest

from simulateur_chauffage.confort import temperature_parois
from simulateur_chauffage.profils import profil_constant
from simulateur_chauffage.simulation import Parametres, Simulation


@pytest.mark.parametrize("murs", [True, False])
def test_tout_a_la_meme_temperature(grille, murs):
    sim = Simulation(grille, Parametres(temperature_initiale=15.0, inertie_murs=murs), profil_constant(15.0))
    assert sim.temperature_ressentie == pytest.approx(15.0)


def test_parois_froides_par_temps_froid(grille):
    sim = Simulation(grille, Parametres(temperature_initiale=20.0), profil_constant(-10.0))
    assert temperature_parois(sim) < 20.0
    assert sim.temperature_ressentie < sim.temperature_moyenne


def test_plafond_froid_baisse_le_ressenti(grille):
    sim = Simulation(grille, Parametres(temperature_initiale=20.0), profil_constant(20.0))
    sim.t_masse = sim.t_masse - 10.0
    assert sim.temperature_ressentie < 20.0 - 0.5


def test_regulation_sur_le_ressenti_chauffe_plus_l_air(grille):
    resultats = {}
    for ressentie in (True, False):
        sim = Simulation(grille, Parametres(regulation_ressentie=ressentie), profil_constant(-10.0))
        sim.avancer(6 * 3600)
        resultats[ressentie] = sim.temperature_moyenne
    assert resultats[True] > resultats[False]
