"""Compare le simulateur aux mesures de la maison O5 et écrit les résultats.

    PYTHONPATH=. python -m validation.annexe58.comparer

1. Réglage d'un seul paramètre, des pertes non décrites dans la spécification,
   sur la fin de l'initialisation (24.04 - 29.04), où la zone est tenue à 30 °C.
   Deux hypothèses : ces pertes vont vers l'extérieur (Text), ou vers les
   voisins tenus à 22 °C. On garde celle qui suit le mieux la période de réglage.
2. Simulation de toute l'expérience avec la puissance mesurée imposée,
   modèle a priori (sans réglage) et modèle réglé. On compare la température
   moyenne de la zone 1, phase par phase.
3. Test en énergie : pendant la réinitialisation (14.05 - 20.05), le
   thermostat du simulateur tient 30 °C et on compare les kWh à ceux mesurés.
"""

from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from simulateur_chauffage.piece import charger_piece, construire_grille  # noqa: E402
from simulateur_chauffage.simulation import Parametres  # noqa: E402
from simulateur_chauffage.unites import JOULES_PAR_KWH  # noqa: E402

from .donnees import INTERVALLE_S, ORIGINE, PHASES, charger_mesures, secondes  # noqa: E402
from .modele import ModeleMaison, SimulationMaison  # noqa: E402

DOSSIER = Path(__file__).parent
SORTIE = DOSSIER / "resultats"
REGLAGE = ("2014-04-24 00:00", "2014-04-29 01:00")
ENERGIE = ("2014-05-15 00:00", "2014-05-20 01:00")
CONSIGNE_REINIT = 30.0
PUISSANCE_TOTALE_RADIATEURS = 3500.0  # W, un peu plus que le maximum mesuré (3 510 W en 10 min)
COULEUR_MESURE = "#257de0"
COULEUR_SIMULATION = "#f47230"
COULEUR_A_PRIORI = "#9c9c9c"


def grille_zone1():
    return construire_grille(charger_piece(DOSSIER / "zone1.toml"))


def parametres_depart(mesures):
    return Parametres(temperature_initiale=float(mesures.t_zone1.iloc[0]), occupants=0,
                      regulation_ressentie=False, hysteresis=0.2,
                      puissance_radiateur=PUISSANCE_TOTALE_RADIATEURS / 3)


def simuler(mesures, modele, fin, thermostat_apres=None):
    """Simulation de 0 à ``fin`` ; à partir de ``thermostat_apres``, le thermostat remplace les mesures."""
    sim = SimulationMaison(grille_zone1(), parametres_depart(mesures), mesures, modele)
    if thermostat_apres is not None:
        sim.avancer(secondes(thermostat_apres))
        sim.puissance_imposee = False
        sim.thermostat.consigne = CONSIGNE_REINIT
    sim.avancer(secondes(fin) - sim.temps)
    sim.cloturer()
    return sim


def moyennes_10_min(sim):
    """Température moyenne et puissance simulées, moyennées par intervalle de 10 min."""
    h = sim.historique
    tableau = pd.DataFrame({"t": h.t_moyenne[1:], "p": h.puissance_radiateurs[1:]},
                           index=ORIGINE + pd.to_timedelta(np.array(h.temps[1:]) - 60.0, unit="s"))
    return tableau.resample(f"{int(INTERVALLE_S)}s").mean()


def ecart_moyen(sim, mesures, debut, fin):
    simule = moyennes_10_min(sim)["t"]
    ecart = (simule - mesures.t_zone1.reindex(simule.index))[debut:fin]
    return float(ecart.mean())


def vers_exterieur(modele, ua):
    return replace(modele, ua_complement=ua)


def vers_voisins(modele, ua):
    return replace(modele, ua_zone2=modele.ua_zone2 + ua)


CIBLES = {"pertes en plus vers l'extérieur": vers_exterieur, "pertes en plus vers les voisins à 22 °C": vers_voisins}


def regler(mesures, modele, ajouter, iterations=4):
    """Méthode de la sécante sur l'écart moyen de température pendant le réglage.

    ``ajouter(modele, ua)`` rend le modèle avec ``ua`` W/K de pertes en plus.
    """
    def ecart(ua):
        return ecart_moyen(simuler(mesures, ajouter(modele, ua), REGLAGE[1]), mesures, *REGLAGE)

    x0, x1 = 0.0, 30.0
    e0, e1 = ecart(x0), ecart(x1)
    for _ in range(iterations):
        if abs(e1) < 0.02 or e1 == e0:
            break
        x0, x1, e0 = x1, x1 - e1 * (x1 - x0) / (e1 - e0), e1
        e1 = ecart(x1)
    return x1, e1


def indicateurs(ecart):
    ecart = ecart.dropna()
    return {"biais (K)": ecart.mean(), "RMSE (K)": np.sqrt((ecart ** 2).mean()),
            "écart max (K)": ecart.abs().max(), "points": len(ecart)}


def nuit(index):
    return (index.hour >= 22) | (index.hour < 6)


def tableau_indicateurs(simule, mesure):
    lignes = []
    for phase, (debut, fin) in PHASES.items():
        ecart = (simule - mesure)[debut:fin]
        for periode, masque in (("tout", slice(None)), ("nuit 22 h - 6 h", nuit(ecart.index))):
            lignes.append({"phase": phase, "période": periode, **indicateurs(ecart[masque])})
    return pd.DataFrame(lignes)


def energie_kwh(puissance, debut, fin):
    return float(puissance[debut:fin].sum() * INTERVALLE_S / JOULES_PAR_KWH)


def dates_lisibles(axe):
    axe.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=12))
    axe.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))


def figure_temperatures(mesure, a_priori, regle, mesures, chemin):
    fig, (haut, bas) = plt.subplots(2, 1, figsize=(12, 7), sharex=True, height_ratios=(3, 1))
    haut.plot(mesure.index, mesure, color=COULEUR_MESURE, lw=1.2, label="Mesure (moyenne zone 1)")
    haut.plot(a_priori.index, a_priori, color=COULEUR_A_PRIORI, lw=1.0, label="Simulateur, valeurs de la spec.")
    haut.plot(regle.index, regle, color=COULEUR_SIMULATION, lw=1.2, label="Simulateur réglé")
    for _, (debut, _fin) in list(PHASES.items())[1:]:
        haut.axvline(pd.Timestamp(debut), color="#cccccc", lw=0.8)
        bas.axvline(pd.Timestamp(debut), color="#cccccc", lw=0.8)
    for nom, (debut, fin) in PHASES.items():
        milieu = pd.Timestamp(debut) + (pd.Timestamp(fin) - pd.Timestamp(debut)) / 2
        haut.text(milieu, 41, nom, ha="center", fontsize=9, color="#555555")
    haut.set_ylim(18, 42)
    haut.set_ylabel("Température d'air (°C)")
    haut.legend(loc="lower left", frameon=False, fontsize=9)
    haut.grid(alpha=0.25)
    bas.plot(regle.index, regle - mesure, color=COULEUR_SIMULATION, lw=1.0)
    bas.axhline(0, color="#555555", lw=0.8)
    bas.set_ylabel("Écart (K)")
    bas.grid(alpha=0.25)
    for axe in (haut, bas):
        axe.spines[["top", "right"]].set_visible(False)
        dates_lisibles(axe)
    fig.suptitle("Maison jumelle O5, zone 1 : simulateur et mesures (avril-juin 2014)")
    fig.tight_layout()
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def figure_zoom(mesure, regle, puissance, debut, fin, titre, chemin):
    fig, (haut, bas) = plt.subplots(2, 1, figsize=(10, 5.5), sharex=True, height_ratios=(2, 1))
    haut.plot(mesure[debut:fin].index, mesure[debut:fin], color=COULEUR_MESURE, lw=1.4, label="Mesure")
    haut.plot(regle[debut:fin].index, regle[debut:fin], color=COULEUR_SIMULATION, lw=1.4, label="Simulateur réglé")
    haut.set_ylabel("Température d'air (°C)")
    haut.legend(frameon=False, fontsize=9)
    bas.plot(puissance[debut:fin].index, puissance[debut:fin], color="#555555", lw=1.0)
    bas.set_ylabel("Chauffage (W)")
    for axe in (haut, bas):
        axe.grid(alpha=0.25)
        axe.spines[["top", "right"]].set_visible(False)
        dates_lisibles(axe)
    fig.suptitle(titre)
    fig.tight_layout()
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def figure_energie(mesure_p, simule_p, mesure_t, simule_t, chemin):
    debut, fin = "2014-05-14 01:00", ENERGIE[1]
    fig, (haut, bas) = plt.subplots(2, 1, figsize=(10, 5.5), sharex=True)
    haut.plot(mesure_t[debut:fin].index, mesure_t[debut:fin], color=COULEUR_MESURE, lw=1.2, label="Mesure")
    haut.plot(simule_t[debut:fin].index, simule_t[debut:fin], color=COULEUR_SIMULATION, lw=1.2,
              label="Simulateur (son thermostat, 30 °C)")
    haut.set_ylabel("Température d'air (°C)")
    haut.legend(frameon=False, fontsize=9)
    jour_m = mesure_p[debut:fin].resample("6h").mean()
    jour_s = simule_p[debut:fin].resample("6h").mean()
    bas.step(jour_m.index, jour_m, where="post", color=COULEUR_MESURE, lw=1.4, label="Mesure")
    bas.step(jour_s.index, jour_s, where="post", color=COULEUR_SIMULATION, lw=1.4, label="Simulateur")
    bas.set_ylabel("Chauffage moyen sur 6 h (W)")
    for axe in (haut, bas):
        axe.grid(alpha=0.25)
        axe.spines[["top", "right"]].set_visible(False)
        dates_lisibles(axe)
    fig.suptitle("Réinitialisation à 30 °C : puissance demandée par le simulateur et mesurée")
    fig.tight_layout()
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def puissance_mesuree(mesures):
    valeurs = np.sum([np.array(r.valeurs) for r in mesures.radiateurs], axis=0)
    return pd.Series(valeurs, index=mesures.t_zone1.index)


def rmse_reglage(simule, mesure):
    ecart = (simule - mesure)[REGLAGE[0]:REGLAGE[1]].dropna()
    return float(np.sqrt((ecart ** 2).mean()))


def main():
    SORTIE.mkdir(exist_ok=True)
    mesures = charger_mesures()
    modele = ModeleMaison()
    fin = list(PHASES.values())[-1][1]
    mesure = None
    resultats, lignes_reglage = {"a priori": (modele, None)}, []
    for nom, ajouter in CIBLES.items():
        ua, reste = regler(mesures, modele, ajouter)
        resultats[nom] = (ajouter(modele, ua), ua)
    series, tableaux = {}, []
    for nom, (variante, ua) in resultats.items():
        series[nom] = moyennes_10_min(simuler(mesures, variante, fin))
        if mesure is None:
            mesure = mesures.t_zone1.reindex(series[nom].index)
        tableaux.append(tableau_indicateurs(series[nom]["t"], mesure).assign(modèle=nom))
        lignes_reglage.append({"modèle": nom, "UA ajouté (W/K)": ua or 0.0,
                               "UA vers Text (W/K)": variante.ua_exterieur(),
                               "UA vers voisins (W/K)": variante.g_voisins(),
                               "RMSE sur le réglage (K)": rmse_reglage(series[nom]["t"], mesure)})
    reglage = pd.DataFrame(lignes_reglage)
    reglage.to_csv(SORTIE / "reglage.csv", index=False, float_format="%.2f")
    print(reglage.round(2).to_string(index=False))
    resume = pd.concat(tableaux)
    resume.to_csv(SORTIE / "indicateurs.csv", index=False, float_format="%.2f")
    print(resume.round(2).to_string(index=False))

    meilleur = reglage.iloc[1:].sort_values("RMSE sur le réglage (K)")["modèle"].iloc[0]
    print("Modèle retenu :", meilleur)
    regle, sim_regle = resultats[meilleur][0], series[meilleur]
    sim_energie = moyennes_10_min(simuler(mesures, regle, ENERGIE[1], thermostat_apres="2014-05-14 01:00"))
    p_mesure = puissance_mesuree(mesures)
    e_mes, e_sim = energie_kwh(p_mesure, *ENERGIE), energie_kwh(sim_energie["p"], *ENERGIE)
    energie = pd.DataFrame([{"période": f"{ENERGIE[0]} - {ENERGIE[1]}", "modèle": meilleur,
                             "mesure (kWh)": e_mes, "simulateur (kWh)": e_sim,
                             "écart (%)": 100 * (e_sim / e_mes - 1),
                             "T moyenne mesurée": mesure[ENERGIE[0]:ENERGIE[1]].mean(),
                             "T moyenne simulée": sim_energie["t"][ENERGIE[0]:ENERGIE[1]].mean()}])
    energie.to_csv(SORTIE / "energie_reinitialisation.csv", index=False, float_format="%.2f")
    print(energie.round(2).to_string(index=False))

    pd.DataFrame({"mesure": mesure, **{nom: s["t"] for nom, s in series.items()},
                  "chauffage_mesure_W": p_mesure.reindex(sim_regle.index)}).to_csv(
        SORTIE / "series_10min.csv", float_format="%.3f")
    figure_temperatures(mesure, series["a priori"]["t"], sim_regle["t"], mesures, SORTIE / "temperatures.png")
    figure_zoom(mesure, sim_regle["t"], p_mesure, "2014-05-04", "2014-05-11",
                "ROLBS : réponse aux créneaux de chauffage (4 au 11 mai)", SORTIE / "zoom_rolbs.png")
    figure_zoom(mesure, sim_regle["t"], p_mesure, "2014-05-20", "2014-06-03",
                "Évolution libre : chauffage coupé (20 mai au 3 juin)", SORTIE / "zoom_evolution_libre.png")
    figure_energie(p_mesure, sim_energie["p"], mesure, sim_energie["t"], SORTIE / "energie_reinitialisation.png")


if __name__ == "__main__":
    main()
