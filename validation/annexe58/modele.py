"""Modèle de la zone 1 de la maison O5 construit avec le simulateur.

On garde le cœur du simulateur (air maillé, nœud mur de façade, nœud masse
intérieure) et on ajoute ce que la maison jumelle a de plus qu'une chambre de
station :

- des voisins à température mesurée (sous-sol, combles, pièces nord à 22 °C) ;
- une ventilation mécanique avec débit et température de soufflage mesurés ;
- le soleil à travers les vitrages (rayonnement vertical mesuré) ;
- la puissance des radiateurs imposée par les mesures, ou un thermostat.

Les valeurs viennent de la spécification (Strachan et al., 2016), notée
« spec. ». Celles qui manquent sont des ESTIMATIONS, signalées comme telles.
"""

from dataclasses import dataclass, replace

import numpy as np

from simulateur_chauffage import physique
from simulateur_chauffage.confort import poids_parois
from simulateur_chauffage.simulation import Simulation, diviser

RHO_C_AIR = physique.MASSE_VOLUMIQUE_AIR * physique.CAPACITE_MASSIQUE_AIR  # J/(m3.K)


@dataclass(frozen=True)
class ParoiMassive:
    """Paroi intérieure qui stocke de la chaleur, vue depuis la zone 1."""

    nom: str
    surface: float  # m2 de face en contact avec l'air de la zone 1
    epaisseur_active: float  # m de matériau qui suit l'air
    masse_volumique: float
    capacite_massique: float
    conductivite: float
    r_superficielle: float = 0.13

    @property
    def capacite(self):
        return self.surface * self.epaisseur_active * self.masse_volumique * self.capacite_massique

    @property
    def conductance(self):
        """De l'air au milieu de l'épaisseur active (W/K)."""
        return self.surface / (self.r_superficielle + self.epaisseur_active / (2 * self.conductivite))


@dataclass(frozen=True)
class ModeleMaison:
    surface_sol: float = 54.0  # m2, ESTIMÉE
    hauteur: float = 2.495  # m, spec. p. 7
    # Murs extérieurs opaques (m2 x W/(m2.K)), surfaces ESTIMÉES, U de la spec. tableau 2
    murs_exterieurs: tuple = (("sud", 13.6, 0.20), ("ouest", 12.4, 0.27), ("est", 15.0, 0.19))
    # Fenêtres hors-tout sans caisson (m2), U 1,2 (spec. tableau 1 et p. 12) ;
    # affectation ESTIMÉE : porte-fenêtre type 3 et deux type 1 au sud, une type 2 à l'ouest
    u_fenetre: float = 1.2
    fenetres_sud: float = 5.14 + 2 * 1.89
    fenetres_ouest: float = 2.63
    fenetres_est: float = 0.0
    # Vitrage seul (m2), pour le soleil
    vitrage_sud: float = 4.11 + 2 * 1.29
    vitrage_ouest: float = 1.84
    vitrage_est: float = 0.0
    facteur_solaire: float = 0.50  # g moyen sur les angles (0,525 hémisphérique, spec. tableau 3)
    # Ponts thermiques des fenêtres (spec. p. 15-16) : appuis, tableaux, linteaux
    ponts_thermiques: float = 7.1 * 0.14 + 13.8 * 0.08 + 7.1 * 0.05  # W/K
    ua_complement: float = 0.0  # W/K vers l'extérieur, réglé sur la phase d'initialisation
    infiltration_vol_h: float = 2.3 / 20  # n50 / 20, règle usuelle
    # Vers les voisins à température mesurée (W/K)
    u_plancher: float = 0.29  # spec. tableau 2
    u_plafond: float = 0.233
    ua_zone2: float = 17.0 * 0.96 + 5.55 * 1.76  # mur brique 24 cm et 3 portes, surfaces ESTIMÉES
    parois_massives: tuple = (
        ParoiMassive("Chape 6,5 cm", 54.0, 0.065, 2000.0, 1000.0, 1.4, 0.17),
        ParoiMassive("Cloisons brique de la zone 1 (2 faces)", 60.0, 0.09, 1000.0, 1000.0, 0.331),
        ParoiMassive("Mur brique vers la zone 2", 17.0, 0.12, 1000.0, 1000.0, 0.331),
    )
    part_soleil_parois: float = 1.0  # le soleil chauffe les surfaces, pas l'air

    @property
    def volume(self):
        return self.surface_sol * self.hauteur

    @property
    def surface_murs_exterieurs(self):
        return sum(s for _, s, _ in self.murs_exterieurs)

    @property
    def u_mur_moyen(self):
        return sum(s * u for _, s, u in self.murs_exterieurs) / self.surface_murs_exterieurs

    @property
    def ua_direct(self):
        """Fenêtres, ponts thermiques et complément (sans masse, vers Text)."""
        fenetres = self.fenetres_sud + self.fenetres_ouest + self.fenetres_est
        return self.u_fenetre * fenetres + self.ponts_thermiques + self.ua_complement

    @property
    def g_infiltration(self):
        return RHO_C_AIR * self.infiltration_vol_h * self.volume / 3600.0

    @property
    def g_cave(self):
        return self.u_plancher * self.surface_sol

    @property
    def g_combles(self):
        return self.u_plafond * self.surface_sol

    def ua_exterieur(self):
        """Conductance établie vers Text (W/K), murs, fenêtres et infiltration."""
        return self.u_mur_moyen * self.surface_murs_exterieurs + self.ua_direct + self.g_infiltration

    def g_voisins(self):
        return self.g_cave + self.g_combles + self.ua_zone2

    def capacite_parois(self):
        return sum(p.capacite for p in self.parois_massives)

    def conductance_parois(self):
        return sum(p.conductance for p in self.parois_massives)


def uniforme(grille, total):
    """Répartit ``total`` sur toutes les mailles d'air."""
    return np.where(grille.air, total / grille.nb_mailles_air, 0.0)


def sur_mailles(masque, total):
    """Répartit ``total`` sur les mailles où ``masque`` est non nul, au prorata."""
    return total * masque / masque.sum()


def enveloppe_maison(grille, enveloppe, modele):
    """Remplace les valeurs de la chambre type par celles de la maison jumelle."""
    facteur = modele.surface_murs_exterieurs / grille.surface_mur.sum()
    return replace(
        enveloppe,
        g_direct=sur_mailles(grille.surface_fenetre, modele.ua_direct),
        g_mur_int=enveloppe.g_mur_int * facteur,
        g_mur_ext=enveloppe.g_mur_ext * facteur,
        c_mur=enveloppe.c_mur * facteur,
        g_masse=uniforme(grille, modele.conductance_parois()),
        c_masse=uniforme(grille, modele.capacite_parois()),
        g_air_neuf=uniforme(grille, modele.g_infiltration),
    )


class SimulationMaison(Simulation):
    """Simulation de la zone 1 pilotée par les mesures.

    ``puissance_imposee`` : True, les radiateurs donnent la puissance mesurée ;
    False, le thermostat du simulateur décide (radiateurs de ``puissance_radiateur``).
    """

    def __init__(self, grille, parametres, mesures, modele, puissance_imposee=True):
        self.mesures = mesures
        self.modele = modele
        self.puissance_imposee = puissance_imposee
        super().__init__(grille, replace(parametres, u_mur=modele.u_mur_moyen), mesures.t_ext)

    def _preparer_constantes(self):
        super()._preparer_constantes()
        g, m = self.grille, self.modele
        self.enveloppe = enveloppe_maison(g, self.enveloppe, m)
        self.poids_parois = poids_parois(g, self.enveloppe, self.parametres)
        self._g_cave = uniforme(g, m.g_cave)
        self._g_combles = uniforme(g, m.g_combles)
        self._g_zone2 = uniforme(g, m.ua_zone2)
        self._une_maille = uniforme(g, 1.0)
        self.dt = self._calculer_pas_de_temps()

    def _calculer_pas_de_temps(self):
        # La ventilation (jusqu'à ~25 W/K) et les voisins ne figurent pas dans g_sortant_air :
        # on les ajoute à g_direct le temps du calcul, avec une marge.
        e = self.enveloppe
        marge = replace(e, g_direct=e.g_direct + 2 * uniforme(self.grille, 30.0 + self.modele.g_voisins()))
        initial, self.enveloppe = self.enveloppe, marge
        try:
            return super()._calculer_pas_de_temps()
        finally:
            self.enveloppe = initial

    def _radiateurs(self, allume):
        if not self.puissance_imposee:
            return physique.puissance_radiateurs(self.grille, self.parametres.puissance_radiateur, allume)
        carte = np.zeros(self.grille.forme)
        for (j, i), serie in zip(self.grille.radiateurs, self.mesures.radiateurs):
            carte[j, i] += serie.valeur(self.temps)
        return carte

    def puissance_soleil(self):
        m, s, t = self.modele, self.mesures, self.temps
        eclairement = (m.vitrage_sud * s.soleil_sud.valeur(t) + m.vitrage_ouest * s.soleil_ouest.valeur(t)
                       + m.vitrage_est * s.soleil_est.valeur(t))
        return m.facteur_solaire * eclairement

    def _flux(self, allume):
        f = super()._flux(allume)
        s, t, temp = self.mesures, self.temps, self.temperature
        f["radiateurs"] = self._radiateurs(allume)
        g_vent = RHO_C_AIR * s.debit_soufflage.valeur(t) / 3600.0
        f["ventilation"] = self._une_maille * g_vent * (temp - s.t_soufflage.valeur(t))
        f["voisins"] = (self._g_cave * (temp - s.t_cave.valeur(t)) + self._g_combles * (temp - s.t_combles.valeur(t))
                        + self._g_zone2 * (temp - s.t_zone2.valeur(t)))
        soleil = self._une_maille * self.puissance_soleil()
        f["soleil_air"] = soleil * (1 - self.modele.part_soleil_parois)
        f["soleil_parois"] = soleil * self.modele.part_soleil_parois
        f["pertes"] = f["pertes"] + f["ventilation"] + f["voisins"]
        return f

    def _avancer_air(self, f, dt):
        sources = (f["radiateurs"] + f["soleil_air"] - f["direct"] - f["air_neuf"] - f["vers_mur"]
                   - f["vers_masse"] - f["ventilation"] - f["voisins"])
        self.temperature = physique.avancer_temperature(
            self.temperature, self.liaisons, dt, self.coef_diffusion, sources, self.capacite)

    def _avancer_parois(self, f, dt):
        e = self.enveloppe
        self.t_mur = self.t_mur + dt * diviser(f["vers_mur"] - f["mur_vers_ext"], e.c_mur)
        self.t_masse = self.t_masse + dt * diviser(f["vers_masse"] + f["soleil_parois"], e.c_masse)
