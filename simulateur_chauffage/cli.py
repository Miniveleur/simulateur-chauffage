"""Lancer un cycle sans interface, depuis un terminal.

Exemple :
    python -m simulateur_chauffage.cli --profil "Vague de froid 2300 m" --duree 48
"""

import argparse
from dataclasses import fields, replace
from pathlib import Path

from .cycle import executer_cycle, parametres_pour_piece
from .export import exporter_cycle
from .piece import charger_piece
from .profils import PROFILS
from .resultats import texte_atteinte
from .simulation import Parametres

PIECE_PAR_DEFAUT = Path(__file__).resolve().parent.parent / "pieces" / "chambre_type.toml"


def duree_positive(texte):
    duree = float(texte)
    if duree <= 0:
        raise argparse.ArgumentTypeError("la durée doit être positive")
    return duree


def lire_booleen(texte):
    """Accepte oui/non, true/false, 1/0."""
    valeurs = {"oui": True, "true": True, "1": True, "non": False, "false": False, "0": False}
    if texte.lower() not in valeurs:
        raise argparse.ArgumentTypeError("valeur attendue : oui ou non")
    return valeurs[texte.lower()]


def lecteur_valeur(defaut):
    """Fonction de conversion d'un argument selon le type de la valeur par défaut."""
    return lire_booleen if isinstance(defaut, bool) else type(defaut)


def creer_analyseur():
    analyseur = argparse.ArgumentParser(description="Simulation d'un cycle de chauffage")
    analyseur.add_argument("--piece", default=str(PIECE_PAR_DEFAUT), help="fichier TOML de la pièce")
    analyseur.add_argument("--profil", default=next(iter(PROFILS)), choices=list(PROFILS))
    analyseur.add_argument("--duree", type=duree_positive, default=24.0, help="durée du cycle en heures")
    analyseur.add_argument("--sortie", default="resultats", help="dossier des exports")
    for champ in fields(Parametres):
        analyseur.add_argument(f"--{champ.name}", type=lecteur_valeur(champ.default), default=None,
                               help=f"défaut : {champ.default}")
    return analyseur


def parametres_depuis_arguments(arguments, piece):
    """Valeurs données en ligne de commande, sinon valeurs par défaut (S tirée de la pièce)."""
    parametres = parametres_pour_piece(piece)
    donnes = {c.name: getattr(arguments, c.name) for c in fields(Parametres)}
    return replace(parametres, **{nom: v for nom, v in donnes.items() if v is not None})


def afficher_resume(resume, dossier):
    print(f"Énergie consommée : {resume['energie_consommee_kwh']:.2f} kWh")
    print(f"Puissance moyenne : {resume['puissance_moyenne_w']:.0f} W")
    print(f"Tc atteinte après : {texte_atteinte(resume['temps_atteinte_tc_min'])}")
    print(f"Fichiers écrits dans {dossier}")


def main(argv=None):
    arguments = creer_analyseur().parse_args(argv)
    piece = charger_piece(arguments.piece)
    parametres = parametres_depuis_arguments(arguments, piece)
    simulation, resume = executer_cycle(piece, parametres, PROFILS[arguments.profil], arguments.duree)
    dossier = exporter_cycle(arguments.sortie, resume, simulation.historique, parametres)
    afficher_resume(resume, dossier)


if __name__ == "__main__":
    main()
