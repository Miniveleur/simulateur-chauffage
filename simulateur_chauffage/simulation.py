"""Boucle de simulation : physique, thermostat, profil de Text et enregistrement."""

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from . import physique
from .confort import poids_parois, temperature_ressentie
from .enveloppe import construire_enveloppe
from .regulation import ThermostatTOR

PAS_MAX = 10.0  # s, pour que le thermostat réagisse assez souvent
INTERVALLE_ENREGISTREMENT = 60.0  # s
EPSILON_TEMPS = 1e-6  # s


@dataclass
class Parametres:
    """Paramètres réglables d'une simulation (valeurs par défaut réalistes)."""

    puissance_radiateur: float = 2000.0  # W par radiateur
    consigne: float = 20.0  # Tc (°C)
    hysteresis: float = 0.5  # °C
    temperature_initiale: float = 16.0  # °C (air et parois au départ)
    u_mur: float = 3.5  # W/(m2.K), béton 20 cm non isolé
    u_fenetre: float = 3.3  # W/(m2.K), double vitrage 4/12/4 ancien
    part_air_neuf: float = 0.25  # part du renouvellement d'air dans les pertes
    occupants: int = 1
    diffusivite: float = 0.01  # m2/s, diffusivité effective du milieu équivalent
    inertie: float = 2.0  # capacité de l'air et des meubles / capacité de l'air seul
    inertie_murs: bool = True  # False : murs sans masse (pour comparer)
    regulation_ressentie: bool = True  # thermostat sur la température ressentie (air et parois)

    def __post_init__(self):
        if self.u_mur <= 0:
            raise ValueError("U du mur doit être positif")

    def en_dict(self):
        return asdict(self)


@dataclass
class Bilan:
    """Énergies cumulées depuis le début (J) et durée de chauffe (s)."""

    radiateurs: float = 0.0
    occupants: float = 0.0
    pertes: float = 0.0
    duree_chauffe: float = 0.0


@dataclass
class Historique:
    """Séries enregistrées toutes les minutes.

    Les puissances et la fraction de marche sont des moyennes sur la minute
    qui se termine à l'instant indiqué. L'intégrale des puissances redonne
    donc exactement l'énergie du bilan.
    """

    temps: list = field(default_factory=list)
    t_ext: list = field(default_factory=list)
    t_moyenne: list = field(default_factory=list)
    t_ressentie: list = field(default_factory=list)
    t_min: list = field(default_factory=list)
    t_max: list = field(default_factory=list)
    t_mur_facade: list = field(default_factory=list)
    t_parois_interieures: list = field(default_factory=list)
    fraction_marche: list = field(default_factory=list)
    puissance_radiateurs: list = field(default_factory=list)
    puissance_pertes: list = field(default_factory=list)
    energie_radiateurs: list = field(default_factory=list)

    def colonnes(self):
        return asdict(self)


def pas_divisant(dt_max, intervalle):
    """Plus grand pas <= dt_max qui divise exactement l'intervalle."""
    return intervalle / math.ceil(intervalle / dt_max)


def diviser(numerateur, denominateur):
    """Division maille par maille, 0 là où le dénominateur est nul."""
    return np.divide(numerateur, denominateur, out=np.zeros_like(numerateur), where=denominateur > 0)


def moyenne_ponderee(valeurs, poids, defaut):
    """Moyenne pondérée, ou ``defaut`` s'il n'y a aucun poids (parois désactivées)."""
    total = poids.sum()
    return float((valeurs * poids).sum() / total) if total > 0 else float(defaut)


def temperature_mur_etablie(enveloppe, t_interieure, t_ext):
    """Température du nœud mur en régime établi entre l'intérieur et l'extérieur."""
    g_int, g_ext = enveloppe.g_mur_int, enveloppe.g_mur_ext
    pondere = diviser(g_int * t_interieure + g_ext * t_ext, g_int + g_ext)
    return np.where(g_int + g_ext > 0, pondere, t_interieure)


class Simulation:
    def __init__(self, grille, parametres, profil, scenario=None):
        """``scenario`` (facultatif) fait varier la consigne et les occupants dans le temps.

        Sans scénario, la consigne et le nombre d'occupants des paramètres restent fixes.
        """
        self.grille = grille
        self.parametres = parametres
        self.profil = profil
        self.scenario = scenario
        self.temps = 0.0
        self.bilan = Bilan()
        self.historique = Historique()
        self.instant_consigne_atteinte = None
        self._preparer_constantes()
        self._initialiser_temperatures()
        self.thermostat = ThermostatTOR(parametres.consigne, parametres.hysteresis)
        self._appliquer_scenario()
        self._demarrer()

    def _preparer_constantes(self):
        p, g = self.parametres, self.grille
        self.capacite = physique.capacite_maille(g, p.inertie)
        self.capacite_air = np.where(g.air, self.capacite, 0.0)
        self.enveloppe = construire_enveloppe(g, p)
        self.poids_parois = poids_parois(g, self.enveloppe, p)
        self._poids_air = np.where(g.air, 1.0 / g.nb_mailles_air, 0.0)
        self.liaisons = physique.liaisons_voisins(g.air)
        self.coef_diffusion = p.diffusivite / g.pas ** 2
        self.apport_par_occupant = physique.puissance_occupants(g, 1)
        self.apport_occupants = self.apport_par_occupant * p.occupants
        self.dt = self._calculer_pas_de_temps()

    def _calculer_pas_de_temps(self):
        e = self.enveloppe
        dt_air = physique.pas_de_temps_stable(
            self.parametres.diffusivite, self.grille.pas, e.g_sortant_air.max(),
            self.capacite, physique.nombre_voisins_max(self.liaisons),
        )
        dt_mur = physique.pas_de_temps_stable_noeuds(e.g_mur_int + e.g_mur_ext, e.c_mur)
        dt_masse = physique.pas_de_temps_stable_noeuds(e.g_masse, e.c_masse)
        return pas_divisant(min(dt_air, dt_mur, dt_masse, PAS_MAX), INTERVALLE_ENREGISTREMENT)

    def _initialiser_temperatures(self):
        """Air et parois intérieures à T initiale, mur de façade en régime établi avec Text."""
        t0 = float(self.parametres.temperature_initiale)
        self.temperature = np.full(self.grille.forme, t0)
        self.t_masse = np.full(self.grille.forme, t0)
        self.t_mur = temperature_mur_etablie(self.enveloppe, t0, self.profil.temperature(0.0))

    def _demarrer(self):
        """État initial : thermostat, consigne déjà atteinte ou non, premier point."""
        self._energie_initiale = self._energie_absolue()
        self.thermostat.initialiser(self.temperature_regulee)
        self._verifier_consigne()
        self._dernier_enregistrement = (0.0, Bilan())
        self._enregistrer_point(self._puissances_instantanees())

    # Grandeurs courantes

    @property
    def temperature_moyenne(self):
        """Moyenne de l'air (toutes les mailles ont le même volume)."""
        return float((self._poids_air * self.temperature).sum())

    @property
    def temperature_ressentie(self):
        return temperature_ressentie(self)

    @property
    def temperature_regulee(self):
        """Température suivie par le thermostat et comparée à Tc."""
        if self.parametres.regulation_ressentie:
            return self.temperature_ressentie
        return self.temperature_moyenne

    @property
    def t_ext(self):
        return self.profil.temperature(self.temps)

    def energie_stockee(self):
        """Énergie gagnée par l'air et les parois depuis le début (J)."""
        return self._energie_absolue() - self._energie_initiale

    def _energie_absolue(self):
        """Énergie de l'air et des parois comptée à partir de 0 °C (J)."""
        e = self.enveloppe
        return (physique.energie_stockee(self.temperature, self.capacite_air, 0.0)
                + physique.energie_stockee(self.t_mur, e.c_mur, 0.0)
                + physique.energie_stockee(self.t_masse, e.c_masse, 0.0))

    # Avancement

    def avancer(self, duree):
        """Avance la simulation de ``duree`` secondes."""
        fin = self.temps + duree
        while self.temps < fin - EPSILON_TEMPS:
            self.pas(min(self.dt, fin - self.temps))

    def pas(self, dt):
        """Un pas de temps : thermostat, flux, nouvelles températures, enregistrement."""
        self._appliquer_scenario()
        allume = self.thermostat.mettre_a_jour(self.temperature_regulee)
        f = self._flux(allume)
        self._cumuler_bilan(f["radiateurs"].sum(), f["pertes"].sum(), dt, allume)
        self._avancer_air(f, dt)
        self._avancer_parois(f, dt)
        self.temps += dt
        self._verifier_consigne()
        self._enregistrer_si_besoin()

    def _appliquer_scenario(self):
        """Met à jour la consigne et les occupants selon le scénario, s'il y en a un."""
        if self.scenario is None:
            return
        periode = self.scenario.periode(self.temps)
        self.thermostat.consigne = periode.consigne
        self.apport_occupants = self.apport_par_occupant * periode.occupants

    def _flux(self, allume):
        """Cartes de flux (W par maille) à l'instant courant."""
        e, t, t_ext = self.enveloppe, self.temperature, self.t_ext
        f = {
            "radiateurs": physique.puissance_radiateurs(self.grille, self.parametres.puissance_radiateur, allume),
            "direct": physique.flux(e.g_direct, t, t_ext),
            "air_neuf": physique.flux(e.g_air_neuf, t, t_ext),
            "vers_mur": physique.flux(e.g_mur_int, t, self.t_mur),
            "mur_vers_ext": physique.flux(e.g_mur_ext, self.t_mur, t_ext),
            "vers_masse": physique.flux(e.g_masse, t, self.t_masse),
        }
        f["pertes"] = f["direct"] + f["air_neuf"] + f["mur_vers_ext"]
        return f

    def _avancer_air(self, f, dt):
        sources = (f["radiateurs"] + self.apport_occupants - f["direct"] - f["air_neuf"]
                   - f["vers_mur"] - f["vers_masse"])
        self.temperature = physique.avancer_temperature(
            self.temperature, self.liaisons, dt, self.coef_diffusion, sources, self.capacite)

    def _avancer_parois(self, f, dt):
        e = self.enveloppe
        self.t_mur = self.t_mur + dt * diviser(f["vers_mur"] - f["mur_vers_ext"], e.c_mur)
        self.t_masse = self.t_masse + dt * diviser(f["vers_masse"], e.c_masse)

    def _cumuler_bilan(self, p_radiateurs, p_pertes, dt, allume):
        self.bilan.radiateurs += p_radiateurs * dt
        self.bilan.occupants += self.apport_occupants.sum() * dt
        self.bilan.pertes += p_pertes * dt
        self.bilan.duree_chauffe += dt if allume else 0.0

    def _verifier_consigne(self):
        atteinte = self.temperature_regulee >= self.thermostat.consigne
        if self.instant_consigne_atteinte is None and atteinte:
            self.instant_consigne_atteinte = self.temps

    def cloturer(self):
        """Enregistre l'état final s'il ne tombe pas sur une minute ronde."""
        debut, _ = self._dernier_enregistrement
        if self.temps - debut > EPSILON_TEMPS:
            self._enregistrer_point(self._puissances_moyennes())

    # Enregistrement

    def _enregistrer_si_besoin(self):
        debut, _ = self._dernier_enregistrement
        if self.temps - debut >= INTERVALLE_ENREGISTREMENT - EPSILON_TEMPS:
            self._enregistrer_point(self._puissances_moyennes())

    def _puissances_instantanees(self):
        """(P radiateurs, P pertes, fraction de marche) à l'instant courant."""
        f = self._flux(self.thermostat.allume)
        return float(f["radiateurs"].sum()), float(f["pertes"].sum()), float(self.thermostat.allume)

    def _puissances_moyennes(self):
        """(P radiateurs, P pertes, fraction de marche) moyennes depuis le dernier point."""
        debut, bilan_debut = self._dernier_enregistrement
        duree = self.temps - debut
        return ((self.bilan.radiateurs - bilan_debut.radiateurs) / duree,
                (self.bilan.pertes - bilan_debut.pertes) / duree,
                (self.bilan.duree_chauffe - bilan_debut.duree_chauffe) / duree)

    def _enregistrer_point(self, puissances):
        h, air = self.historique, self.grille.air
        p_radiateurs, p_pertes, fraction = puissances
        h.temps.append(self.temps)
        h.t_ext.append(self.t_ext)
        h.t_moyenne.append(self.temperature_moyenne)
        h.t_ressentie.append(self.temperature_ressentie)
        h.t_min.append(float(self.temperature[air].min()))
        h.t_max.append(float(self.temperature[air].max()))
        h.t_mur_facade.append(moyenne_ponderee(self.t_mur, self.enveloppe.c_mur, self.t_ext))
        h.t_parois_interieures.append(moyenne_ponderee(self.t_masse, self.enveloppe.c_masse, self.t_ext))
        h.fraction_marche.append(fraction)
        h.puissance_radiateurs.append(p_radiateurs)
        h.puissance_pertes.append(p_pertes)
        h.energie_radiateurs.append(self.bilan.radiateurs)
        self._dernier_enregistrement = (self.temps, Bilan(**asdict(self.bilan)))
