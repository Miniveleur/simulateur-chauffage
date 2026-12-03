"""Lecture des mesures de la maison O5 (Annexe 58, expérience 2) en séries à pas régulier.

Le temps est compté en secondes depuis le 09.04.2014 00:00 (heure d'hiver CET,
comme le fichier). La ligne horodatée 00:10 est la moyenne de 00:00 à 00:10 :
elle devient la valeur de l'intervalle n° 0.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from simulateur_chauffage.profils import ProfilMesure

FICHIER = Path(__file__).with_name("O5_exp2_10min.csv")
INTERVALLE_S = 600.0
ORIGINE = pd.Timestamp("2014-04-09 00:00")

RADIATEURS = ("heat_elP_living_room", "heat_elP_children_room", "heat_elP_bath_room")
COMBLES = tuple(f"attic_{cote}_h{h}_AT" for cote in ("west", "east") for h in ("010", "110", "170"))
ZONE_2 = ("kitchen_AT", "doorway_AT", "parents_AT")

# Surfaces au sol ESTIMÉES des pièces de la zone 1 (m2), pour la moyenne mesurée.
SURFACES_PIECES = {"living": 30.0, "child": 12.0, "bath": 6.0, "corridor": 6.0}

PHASES = {
    "Initialisation 30 °C": ("2014-04-09 00:00", "2014-04-29 01:00"),
    "ROLBS": ("2014-04-29 01:00", "2014-05-14 01:00"),
    "Réinitialisation 30 °C": ("2014-05-14 01:00", "2014-05-20 01:00"),
    "Évolution libre": ("2014-05-20 01:00", "2014-06-03 00:00"),
}


def secondes(date):
    """Secondes depuis l'origine pour une date ``AAAA-MM-JJ hh:mm`` (CET)."""
    return (pd.Timestamp(date) - ORIGINE).total_seconds()


def lire_tableau(chemin=FICHIER):
    """Le CSV avec des noms de colonnes sans unité et un index de dates (début d'intervalle)."""
    tableau = pd.read_csv(chemin)
    tableau.columns = [nom.split(" [")[0] for nom in tableau.columns]
    fin = pd.to_datetime(tableau["Date"] + " " + tableau["Time"], format="%d.%m.%Y %H:%M:%S")
    tableau.index = fin - pd.Timedelta(seconds=INTERVALLE_S)
    return tableau


def moyenne_piece(tableau, piece):
    """Température d'air d'une pièce : moyenne des capteurs à 10, 110 et 170 cm s'il y en a."""
    colonnes = [c for c in tableau.columns if c.startswith(piece) and c.endswith("_AT") and "SUA" not in c]
    return tableau[colonnes].mean(axis=1)


def temperature_zone1(tableau):
    """Moyenne des 4 pièces de la zone 1, pondérée par leur surface estimée."""
    total = sum(SURFACES_PIECES.values())
    return sum(moyenne_piece(tableau, p) * s / total for p, s in SURFACES_PIECES.items())


def completer(serie, defaut):
    """Bouche les trous par interpolation, puis par ``defaut`` aux extrémités."""
    return serie.interpolate(limit_area="inside").fillna(defaut)


def profil(nom, serie):
    return ProfilMesure(nom, tuple(float(v) for v in serie.to_numpy()), INTERVALLE_S)


@dataclass(frozen=True)
class Mesures:
    """Toutes les séries utiles au modèle, plus la température mesurée de la zone 1."""

    t_ext: ProfilMesure
    soleil_sud: ProfilMesure
    soleil_est: ProfilMesure
    soleil_ouest: ProfilMesure
    radiateurs: tuple  # un ProfilMesure par radiateur (W)
    debit_soufflage: ProfilMesure  # m3/h
    t_soufflage: ProfilMesure
    t_cave: ProfilMesure
    t_combles: ProfilMesure
    t_zone2: ProfilMesure
    t_zone1: pd.Series  # mesurée, avec des trous


def charger_mesures(chemin=FICHIER):
    t = lire_tableau(chemin)
    soleil = {c: completer(t[f"Solar radiation: {c} vertical"], 0.0) for c in ("south", "east", "west")}
    return Mesures(
        t_ext=profil("Text mesurée", completer(t["Ambient temperature"], 10.0)),
        soleil_sud=profil("Soleil sud", soleil["south"]),
        soleil_est=profil("Soleil est", soleil["east"]),
        soleil_ouest=profil("Soleil ouest", soleil["west"]),
        radiateurs=tuple(profil(c, t[c].fillna(0.0)) for c in RADIATEURS),
        debit_soufflage=profil("Débit soufflé", completer(t["vent_SUA_VFR"], 60.0)),
        t_soufflage=profil("Soufflage séjour", completer(t["living_SUA_AT"], 18.0)),
        t_cave=profil("Sous-sol", completer(t["cellar_AT"], 22.0)),
        t_combles=profil("Combles", completer(t[list(COMBLES)].mean(axis=1), 22.0)),
        t_zone2=profil("Zone 2", completer(t[list(ZONE_2)].mean(axis=1), 22.0)),
        t_zone1=temperature_zone1(t),
    )


def mesure_sur_grille(serie, temps_s):
    """Valeurs mesurées aux instants ``temps_s`` (NaN dans les trous)."""
    indices = np.clip((np.asarray(temps_s) // INTERVALLE_S).astype(int), 0, len(serie) - 1)
    return serie.to_numpy()[indices]
