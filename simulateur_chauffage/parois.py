"""Murs et planchers en béton : capacité thermique et résistances.

Modèle RC (résistances et capacités) :

- Façade opaque : un nœud « mur » par maille de façade, placé au milieu du
  béton. Il est relié à l'air de la pièce (résistance intérieure) et à
  l'extérieur (résistance extérieure). Si U du mur est plus faible que celui
  du béton nu, la différence est mise côté extérieur, comme une isolation
  par l'extérieur.
- Fenêtres : pas de masse, conductance directe U S vers l'extérieur.
- Parois intérieures (par défaut le plafond en béton nu) : un nœud « masse » par
  maille d'air. On ne garde que la moitié de leur épaisseur, car on suppose
  que les pièces voisines vivent la même chose que la nôtre (plan milieu sans
  flux). Elles stockent de la chaleur mais n'en perdent pas.

Valeurs par défaut : immeuble de station de ski construit entre 1969 et 1989,
murs en béton de 20 cm non isolés, convecteurs électriques (fiche ProRénov
LC-14-b, AQC 2021). Béton plein : 2300 kg/m3, 1000 J/(kg.K), 1,75 W/(m.K).
Résistances superficielles : 0,13 m2.K/W à l'intérieur, 0,04 à l'extérieur
(règles Th-U).
"""

from dataclasses import dataclass

RESISTANCE_SUPERFICIELLE_INTERIEURE = 0.13  # m2.K/W
RESISTANCE_SUPERFICIELLE_EXTERIEURE = 0.04  # m2.K/W


@dataclass(frozen=True)
class Construction:
    epaisseur_facade: float = 0.20  # m
    epaisseur_parois_interieures: float = 0.18  # m (dalles et refends)
    masse_volumique: float = 2300.0  # kg/m3
    capacite_massique: float = 1000.0  # J/(kg.K)
    conductivite: float = 1.75  # W/(m.K)
    surface_parois_interieures: float | None = None  # m2, calculée si absente


def construction_depuis_dict(donnees):
    """Construction lue dans la table [construction] du fichier de pièce."""
    return Construction(**{cle: float(valeur) for cle, valeur in donnees.items()})


def verifier_construction(construction):
    valeurs = [construction.epaisseur_facade, construction.epaisseur_parois_interieures,
               construction.masse_volumique, construction.capacite_massique, construction.conductivite]
    if min(valeurs) <= 0:
        raise ValueError("Les grandeurs de [construction] doivent être positives")


def capacite_surfacique(construction, epaisseur):
    """Capacité thermique d'un m2 de béton d'épaisseur donnée (J/(m2.K))."""
    return construction.masse_volumique * construction.capacite_massique * epaisseur


def u_beton_nu(construction):
    """U (W/(m2.K)) de la façade en béton sans isolant."""
    resistance = construction.epaisseur_facade / construction.conductivite
    return 1.0 / (RESISTANCE_SUPERFICIELLE_INTERIEURE + resistance + RESISTANCE_SUPERFICIELLE_EXTERIEURE)


def resistance_facade_interieure(construction):
    """De l'air au milieu du béton de façade (m2.K/W)."""
    return RESISTANCE_SUPERFICIELLE_INTERIEURE + construction.epaisseur_facade / (2 * construction.conductivite)


def resistance_facade_exterieure(construction, u_mur):
    """Du milieu du béton à l'air extérieur (m2.K/W), pour que le total vaille 1 / U."""
    reste = 1.0 / u_mur - resistance_facade_interieure(construction)
    return max(reste, RESISTANCE_SUPERFICIELLE_EXTERIEURE)


def resistance_paroi_interieure(construction):
    """De l'air au milieu de la demi-épaisseur des parois intérieures (m2.K/W)."""
    quart = construction.epaisseur_parois_interieures / 4
    return RESISTANCE_SUPERFICIELLE_INTERIEURE + quart / construction.conductivite


def capacite_paroi_interieure(construction):
    """Capacité d'un m2 de paroi intérieure, demi-épaisseur seulement (J/(m2.K))."""
    return capacite_surfacique(construction, construction.epaisseur_parois_interieures / 2)
