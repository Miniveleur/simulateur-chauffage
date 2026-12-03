"""Conductances et capacités de l'enveloppe, maille par maille.

Toutes les grandeurs sont des tableaux de la forme de la grille, nuls là où
le nœud n'existe pas :

- ``g_direct`` : air vers extérieur sans masse (fenêtres, et mur opaque si
  l'inertie des murs est désactivée) ;
- ``g_mur_int`` / ``g_mur_ext`` : air vers nœud mur, nœud mur vers extérieur ;
- ``c_mur`` : capacité du nœud mur ;
- ``g_masse`` / ``c_masse`` : air vers parois intérieures, capacité de ces parois ;
- ``g_air_neuf`` : renouvellement d'air, réparti sur toutes les mailles d'air.

Le renouvellement d'air est réglé par la part qu'il représente dans les
pertes en régime établi : g_air_neuf = part / (1 - part) x (U S total).
"""

from dataclasses import dataclass

import numpy as np

from . import parois
from .physique import CAPACITE_MASSIQUE_AIR, MASSE_VOLUMIQUE_AIR


@dataclass(frozen=True)
class Enveloppe:
    g_direct: np.ndarray
    g_mur_int: np.ndarray
    g_mur_ext: np.ndarray
    c_mur: np.ndarray
    g_masse: np.ndarray
    c_masse: np.ndarray
    g_air_neuf: np.ndarray

    @property
    def g_sortant_air(self):
        """Somme des conductances qui partent de chaque maille d'air (W/K)."""
        return self.g_direct + self.g_mur_int + self.g_masse + self.g_air_neuf

    @property
    def ua_total(self):
        """Conductance totale vers l'extérieur en régime établi (W/K), air neuf compris."""
        return float(self.ua_parois.sum() + self.g_air_neuf.sum())

    @property
    def ua_parois(self):
        """Conductance établie des parois (fenêtres et murs) par maille (W/K)."""
        serie = np.divide(self.g_mur_int * self.g_mur_ext, self.g_mur_int + self.g_mur_ext,
                          out=np.zeros_like(self.g_mur_int), where=(self.g_mur_int + self.g_mur_ext) > 0)
        return self.g_direct + serie


def conductances_mur(grille, u_mur):
    """(air vers nœud mur, nœud mur vers extérieur) en W/K par maille."""
    c = grille.construction
    g_int = grille.surface_mur / parois.resistance_facade_interieure(c)
    g_ext = grille.surface_mur / parois.resistance_facade_exterieure(c, u_mur)
    return g_int, g_ext


def capacite_mur(grille):
    return grille.surface_mur * parois.capacite_surfacique(grille.construction, grille.construction.epaisseur_facade)


def masse_interieure(grille):
    """(conductance air vers parois, capacité des parois) par maille."""
    c = grille.construction
    g = grille.surface_interieure / parois.resistance_paroi_interieure(c)
    return g, grille.surface_interieure * parois.capacite_paroi_interieure(c)


def conductance_air_neuf(grille, ua_parois, part):
    """Renouvellement d'air réparti uniformément, pour représenter ``part`` des pertes."""
    if not 0 <= part < 1:
        raise ValueError("La part du renouvellement d'air doit être entre 0 et 1 (exclu)")
    total = part / (1 - part) * ua_parois
    return np.where(grille.air, total / grille.nb_mailles_air, 0.0)


def renouvellement_vol_par_heure(enveloppe, volume):
    """Débit d'air neuf équivalent, en volumes de pièce par heure."""
    debit = enveloppe.g_air_neuf.sum() / (MASSE_VOLUMIQUE_AIR * CAPACITE_MASSIQUE_AIR)
    return debit * 3600.0 / volume


def enveloppe_lourde(grille, parametres):
    """Murs et parois intérieures en béton avec leur inertie."""
    g_int, g_ext = conductances_mur(grille, parametres.u_mur)
    g_masse, c_masse = masse_interieure(grille)
    return g_int, g_ext, capacite_mur(grille), g_masse, c_masse, np.zeros(grille.forme)


def enveloppe_legere(grille, parametres):
    """Sans inertie des parois : le mur opaque devient une conductance directe."""
    zeros = np.zeros(grille.forme)
    return zeros, zeros, zeros, zeros, zeros, parametres.u_mur * grille.surface_mur


def construire_enveloppe(grille, parametres):
    """Toutes les conductances et capacités pour les paramètres donnés."""
    fabrique = enveloppe_lourde if parametres.inertie_murs else enveloppe_legere
    g_int, g_ext, c_mur, g_masse, c_masse, g_mur_direct = fabrique(grille, parametres)
    g_direct = parametres.u_fenetre * grille.surface_fenetre + g_mur_direct
    sans_air = Enveloppe(g_direct, g_int, g_ext, c_mur, g_masse, c_masse, np.zeros(grille.forme))
    g_air = conductance_air_neuf(grille, float(sans_air.ua_parois.sum()), parametres.part_air_neuf)
    return Enveloppe(g_direct, g_int, g_ext, c_mur, g_masse, c_masse, g_air)
