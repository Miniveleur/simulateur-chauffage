"""Recherche de l'heure de relance la plus tardive qui donne le confort à l'arrivée.

On suppose que relancer plus tôt donne toujours une pièce au moins aussi
chaude à l'arrivée. On peut alors chercher par dichotomie : chaque essai
divise par deux l'intervalle d'heures possibles. Pour une fenêtre de 24 h et
une précision de 5 min, il faut une dizaine de simulations au lieu de 288.
"""

from .simulation import Simulation
from .unites import SECONDES_PAR_HEURE


def confort_atteint(grille, parametres, profil, scenario, relance_h, arrivee_h, cible):
    """Vrai si la température ressentie atteint ``cible`` entre la relance et l'arrivée.

    Une fois la cible atteinte, le thermostat la maintient (en moyenne) jusqu'à
    l'arrivée : c'est donc le bon critère, quel que soit le moment du cycle
    marche/arrêt où tombe l'arrivée.
    """
    simulation = Simulation(grille, parametres, profil, scenario)
    simulation.avancer(relance_h * SECONDES_PAR_HEURE)
    return atteint_avant(simulation, arrivee_h * SECONDES_PAR_HEURE, cible)


def atteint_avant(simulation, fin_s, cible):
    """Avance pas à pas jusqu'à ``fin_s`` ; s'arrête dès que le ressenti atteint ``cible``."""
    while simulation.temperature_ressentie < cible:
        if simulation.temps >= fin_s - 1e-6:
            return False
        simulation.pas(min(simulation.dt, fin_s - simulation.temps))
    return True


def heure_relance_optimale(grille, parametres, profil, fabrique_scenario, arrivee_h, cible,
                           fenetre_h=24.0, precision_h=5 / 60):
    """Heure de relance la plus tardive (h) qui donne ``cible`` °C ressentis à l'arrivée (20 °C pour Rézal).

    ``fabrique_scenario(heure_relance)`` renvoie le scénario pour une heure de
    relance donnée. Renvoie ``arrivee_h`` si aucune relance anticipée n'est
    nécessaire, et None si même une relance ``fenetre_h`` heures avant ne suffit pas.
    """
    def essai(heure):
        return confort_atteint(grille, parametres, profil, fabrique_scenario(heure), heure, arrivee_h, cible)

    if essai(arrivee_h):
        return arrivee_h
    tot, tard = arrivee_h - fenetre_h, arrivee_h
    if not essai(tot):
        return None
    return dichotomie(essai, tot, tard, precision_h)


def dichotomie(essai, tot, tard, precision):
    """Plus grande valeur entre ``tot`` (essai vrai) et ``tard`` (essai faux) où l'essai reste vrai."""
    while tard - tot > precision:
        milieu = (tot + tard) / 2
        if essai(milieu):
            tot = milieu
        else:
            tard = milieu
    return tot
