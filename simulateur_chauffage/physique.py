"""Équations thermiques sur le maillage (schéma explicite en volumes finis).

Chaque maille est une colonne d'air de section pas x pas et de hauteur h_piece.
Bilan sur une maille d'air de capacité C (J/K) :

    C dT/dt = C a / pas^2 * somme(T_voisin - T) + P_radiateur + P_occupants - P_echanges

avec a la diffusivité effective du milieu équivalent (air brassé par
convection, meubles compris), pas celle de l'air immobile. P_echanges
regroupe les flux vers les murs, les fenêtres et l'air neuf (voir enveloppe.py).
Les bords du domaine sont sans flux : les échanges avec les parois passent
uniquement par les conductances de enveloppe.py.
"""

import numpy as np

MASSE_VOLUMIQUE_AIR = 1.2  # kg/m3
CAPACITE_MASSIQUE_AIR = 1005.0  # J/(kg.K)
PUISSANCE_PAR_OCCUPANT = 100.0  # W
MARGE_STABILITE = 0.9


def capacite_maille(grille, inertie):
    """Capacité thermique d'une maille d'air (J/K).

    ``inertie`` multiplie la capacité de l'air seul pour tenir compte des
    meubles. Les murs et les planchers ont leurs propres nœuds (enveloppe.py).
    """
    volume = grille.pas ** 2 * grille.hauteur
    return inertie * MASSE_VOLUMIQUE_AIR * CAPACITE_MASSIQUE_AIR * volume


def liaisons_voisins(air):
    """Pour chaque direction, vrai si la maille et sa voisine sont toutes deux de l'air.

    Renvoie un dict direction -> (masque, décalage) où le décalage (dj, di)
    pointe vers la voisine.
    """
    decalages = {"est": (0, 1), "ouest": (0, -1), "nord": (1, 0), "sud": (-1, 0)}
    return {nom: (air & decaler(air, d, False), d) for nom, d in decalages.items()}


def decaler(tableau, decalage, remplissage):
    """Valeur de la voisine dans la direction ``decalage``, sans boucler aux bords."""
    dj, di = decalage
    resultat = np.full_like(tableau, remplissage)
    ny, nx = tableau.shape
    source = tableau[max(dj, 0):ny + min(dj, 0), max(di, 0):nx + min(di, 0)]
    resultat[max(-dj, 0):ny + min(-dj, 0), max(-di, 0):nx + min(-di, 0)] = source
    return resultat


def somme_ecarts_voisins(temperature, liaisons):
    """Somme sur les voisines d'air de (T_voisin - T). Nulle hors de l'air."""
    somme = np.zeros_like(temperature)
    for masque, decalage in liaisons.values():
        voisin = decaler(temperature, decalage, 0.0)
        somme += np.where(masque, voisin - temperature, 0.0)
    return somme


def nombre_voisins_max(liaisons):
    """Nombre maximal de voisines d'air d'une maille."""
    return int(sum(masque.astype(int) for masque, _ in liaisons.values()).max())


def pas_de_temps_stable(diffusivite, pas, conductance_max, capacite, nb_voisins=4):
    """Plus grand pas de temps (s) qui garde le schéma explicite stable pour l'air.

    Condition : dt * (nb_voisins a / pas^2 + g / C) <= 1, avec une marge,
    g étant la somme des conductances qui partent d'une maille.
    Renvoie l'infini si rien ne limite le pas (pas de diffusion ni d'échange).
    """
    taux = nb_voisins * diffusivite / pas ** 2 + conductance_max / capacite
    return MARGE_STABILITE / taux if taux > 0 else float("inf")


def pas_de_temps_stable_noeuds(conductance_totale, capacite):
    """Plus grand pas de temps stable pour des nœuds sans diffusion (murs, planchers)."""
    actifs = conductance_totale > 0
    if not actifs.any():
        return float("inf")
    return MARGE_STABILITE * float((capacite[actifs] / conductance_totale[actifs]).min())


def flux(conductance, t_depart, t_arrivee):
    """Flux de chaleur (W) d'un nœud vers un autre, conductance en W/K."""
    return conductance * (t_depart - t_arrivee)


def puissance_radiateurs(grille, puissance_unitaire, allume):
    """Carte des puissances des radiateurs (W par maille)."""
    carte = np.zeros(grille.forme)
    if allume:
        for j, i in grille.radiateurs:
            carte[j, i] += puissance_unitaire
    return carte


def puissance_occupants(grille, nb_occupants):
    """Apport des occupants réparti uniformément sur les mailles d'air (W par maille)."""
    total = nb_occupants * PUISSANCE_PAR_OCCUPANT
    return np.where(grille.air, total / grille.nb_mailles_air, 0.0)


def avancer_temperature(temperature, liaisons, dt, coef_diffusion, sources, capacite):
    """Un pas explicite : renvoie la nouvelle carte de température.

    ``coef_diffusion`` = a / pas^2 ; ``sources`` = puissance nette par maille (W).
    """
    diffusion = coef_diffusion * somme_ecarts_voisins(temperature, liaisons)
    return temperature + dt * (diffusion + sources / capacite)


def temperature_moyenne(temperature, air):
    """Température moyenne de l'air (toutes les mailles ont le même volume)."""
    return float(temperature[air].mean())


def energie_stockee(temperature, capacite, reference):
    """Énergie (J) stockée par rapport à une température de référence.

    ``capacite`` est un tableau de même forme (0 là où il n'y a pas de nœud).
    """
    return float((capacite * (temperature - reference)).sum())
