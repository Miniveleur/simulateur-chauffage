import numpy as np
import pytest

donnees = pytest.importorskip("validation.annexe58.donnees")
from validation.annexe58 import comparer  # noqa: E402
from validation.annexe58.modele import ModeleMaison  # noqa: E402


@pytest.fixture(scope="module")
def mesures():
    if not donnees.FICHIER.exists():
        pytest.skip("Mesures de l'Annexe 58 absentes")
    return donnees.charger_mesures()


def test_mesures_lues_au_bon_pas(mesures):
    assert mesures.t_ext.intervalle_s == 600
    assert len(mesures.t_ext.valeurs) == 7920
    assert not np.isnan(mesures.t_ext.valeurs).any()


def test_premiere_heure_simulee_proche_de_la_mesure(mesures):
    sim = comparer.simuler(mesures, ModeleMaison(), "2014-04-09 01:00")
    assert np.isfinite(sim.temperature).all()
    assert sim.temperature_moyenne == pytest.approx(float(mesures.t_zone1.iloc[5]), abs=2.0)


def test_complement_vers_voisins_ajoute_a_la_zone_2():
    modele = ModeleMaison()
    assert comparer.vers_voisins(modele, 10).g_voisins() == pytest.approx(modele.g_voisins() + 10)
    assert comparer.vers_exterieur(modele, 10).ua_exterieur() == pytest.approx(modele.ua_exterieur() + 10)
