"""Température ressentie (température opérative) : moyenne de l'air et des parois.

    T_ressentie = (T_air + T_parois) / 2

T_parois est la moyenne des températures de surface de toutes les parois de
la pièce, pondérée par leur surface (température moyenne de rayonnement).
La température d'une surface se déduit du flux qui la traverse :
T_surface = T_air - flux_par_m2 x R_superficielle_intérieure.

- façade opaque : flux vers le nœud mur (ou U (T - Text) sans inertie) ;
- fenêtres : U_fenêtre (T - Text) ;
- plafond béton : flux vers le nœud masse ;
- autres parois (sol avec moquette, murs intérieurs doublés) : supposées à la
  température de l'air, car elles ne perdent rien et stockent peu.

Toutes ces surfaces sont des combinaisons linéaires des températures. On
calcule donc une fois pour toutes des poids, et chaque évaluation se réduit
à quelques sommes (le thermostat l'appelle à chaque pas de temps).
"""

from dataclasses import dataclass

import numpy as np

from . import parois
from .parois import RESISTANCE_SUPERFICIELLE_INTERIEURE as RSI


@dataclass(frozen=True)
class PoidsParois:
    """T_parois x S_totale = somme(air x T) + somme(mur x T_mur) + somme(masse x T_masse)
    + exterieur x Text + reste x T_air_moyenne."""

    air: np.ndarray
    mur: np.ndarray
    masse: np.ndarray
    exterieur: float
    reste: float
    surface_totale: float


def surface_totale_parois(grille):
    """Sol, plafond et quatre murs du rectangle de la pièce (m2)."""
    ny, nx = grille.forme
    sol = grille.nb_mailles_air * grille.pas ** 2
    return 2 * sol + 2 * (nx + ny) * grille.pas * grille.hauteur


def fraction_mur(grille, enveloppe, u_mur):
    """Part de l'écart air - (nœud mur ou extérieur) qui se retrouve en surface."""
    if enveloppe.g_mur_int.any():
        return RSI / parois.resistance_facade_interieure(grille.construction)
    return u_mur * RSI


def poids_parois(grille, enveloppe, parametres):
    """Poids de chaque température dans la moyenne des surfaces."""
    k_mur = fraction_mur(grille, enveloppe, parametres.u_mur)
    k_fen = parametres.u_fenetre * RSI
    k_masse = RSI / parois.resistance_paroi_interieure(grille.construction)
    s_plafond = grille.surface_interieure if enveloppe.g_masse.any() else np.zeros(grille.forme)
    lourd = enveloppe.g_mur_int.any()
    air = grille.surface_mur * (1 - k_mur) + grille.surface_fenetre * (1 - k_fen) + s_plafond * (1 - k_masse)
    mur = grille.surface_mur * k_mur if lourd else np.zeros(grille.forme)
    exterieur = float(grille.surface_fenetre.sum() * k_fen + (0.0 if lourd else grille.surface_mur.sum() * k_mur))
    total = surface_totale_parois(grille)
    reste = total - float(grille.surface_mur.sum() + grille.surface_fenetre.sum() + s_plafond.sum())
    return PoidsParois(air, mur, s_plafond * k_masse, exterieur, reste, total)


def temperature_parois(simulation):
    """Température moyenne de rayonnement des parois (°C)."""
    p = simulation.poids_parois
    somme = (float((p.air * simulation.temperature).sum()) + float((p.mur * simulation.t_mur).sum())
             + float((p.masse * simulation.t_masse).sum()) + p.exterieur * simulation.t_ext
             + p.reste * simulation.temperature_moyenne)
    return somme / p.surface_totale


def temperature_ressentie(simulation):
    """Moyenne de la température de l'air et de celle des parois (°C)."""
    return 0.5 * (simulation.temperature_moyenne + temperature_parois(simulation))
