# Simulateur de chauffage d'une pièce

Simulation en 2D (vue de dessus) du chauffage d'une chambre d'hôtel en montagne. Le programme calcule la répartition de la température dans la pièce, régule les radiateurs en tout ou rien sur la température moyenne, et mesure l'énergie consommée pour maintenir une consigne Tc pendant un ou plusieurs jours d'hiver.

Ce simulateur fait partie du projet de chauffage intelligent (Arts et Métiers Aix-en-Provence, client STMicroelectronics). Il servira ensuite à produire des données pour l'IA et à comparer plusieurs stratégies de pilotage.

![Interface pendant la chauffe](captures/interface_chauffe.png)

Fin d'un cycle de 24 h (profil « Montagne 1800 m, temps clair ») :

![Interface en fin de cycle](captures/interface_fin_cycle.png)

## Installation

Il faut Python 3.11 ou plus récent.

```
pip install -r requirements.txt
```

## Utilisation

Lancer l'interface avec la chambre type :

```
python -m simulateur_chauffage
```

Ou avec une autre pièce :

```
python -m simulateur_chauffage pieces/ma_piece.toml
```

Dans la fenêtre, on règle les paramètres avec les curseurs, on choisit un profil de température extérieure et une durée, puis on clique sur « Lancer le cycle ». Pendant le cycle, les réglages sont verrouillés (seule la vitesse d'animation reste modifiable). À la fin, les résultats sont exportés automatiquement dans le dossier `resultats/`. Le bouton « Arrêter » interrompt le cycle sans rien exporter.

Pour enchaîner des cycles sans interface (plus rapide, pratique pour faire beaucoup de simulations) :

```
python -m simulateur_chauffage.cli --profil "Vague de froid 2300 m" --duree 48 --puissance_radiateur 1500
```

`python -m simulateur_chauffage.cli --help` donne la liste de tous les réglages.

## Ce qui est exporté

Chaque cycle crée un dossier `resultats/cycle_AAAAMMJJ_HHMMSS/` qui contient :

- `resume.csv` : les indicateurs du cycle (temps pour atteindre Tc, énergie consommée en kWh, puissance moyenne, taux de fonctionnement, nombre de démarrages, énergie perdue par la façade, températures) et les paramètres utilisés ;
- `series.csv` : l'évolution minute par minute (Text, température moyenne, min et max dans la pièce, température du mur de façade et du plafond, part de la minute où le chauffage était en marche, puissances moyennes sur la minute, énergie cumulée). Comme ce sont des moyennes, la somme des puissances multipliées par la durée redonne exactement l'énergie du résumé ;
- `cycle.xlsx` : les mêmes données dans un classeur Excel, avec une feuille de courbes ;
- `courbes.png` : les courbes en image.

Le fichier `resultats/tous_les_cycles.csv` reçoit une ligne par cycle, ce qui permet de comparer facilement plusieurs essais.

Les CSV utilisent le point-virgule et la virgule décimale pour s'ouvrir directement dans Excel.

## Modèle physique

La pièce est découpée en mailles carrées (20 cm par défaut). Chaque maille est une colonne d'air sur toute la hauteur de la pièce. Autour de l'air, les murs et le plafond en béton sont représentés par un modèle RC (des résistances thermiques et des capacités, comme un circuit électrique).

```
              fenêtres (U_fenêtre)
   air  ─────────────────────────────────────  extérieur
    │ │      renouvellement d'air (25 % des pertes)
    │ └──── R_int ──[ mur de façade ]── R_ext ──  extérieur
    └────── R_plafond ──[ plafond béton ]
```

Pour chaque maille d'air :

```
C dT/dt = C a / pas² × somme(T_voisine - T) + P_radiateur + P_occupants
          - P_fenêtre - P_air_neuf - P_vers_mur - P_vers_plafond
```

- `C` est la capacité de l'air, multipliée par un petit facteur (2 par défaut) pour tenir compte des meubles.
- `a` est une diffusivité effective. La diffusion moléculaire de l'air (2 × 10⁻⁵ m²/s) est bien trop lente pour une vraie pièce, où la chaleur est surtout transportée par les mouvements d'air. On prend 0,01 m²/s, à ajuster.
- Mur de façade : chaque maille de façade a un nœud « mur » au milieu du béton, avec la capacité de 20 cm de béton. Il est relié à l'air par `R_int` (résistance de surface plus demi-épaisseur de béton) et à l'extérieur par `R_ext`, de façon que la résistance totale vaille `1 / U_mur`. Si on baisse `U_mur` (rénovation), la différence est mise côté extérieur, comme une isolation par l'extérieur.
- Fenêtres : pas de masse, flux direct `U_fenêtre × S_fenêtre × (T - Text)`.
- Renouvellement d'air : flux `g × (T - Text)` réparti sur toute la pièce. `g` est choisi pour que l'air neuf représente 25 % des pertes en régime établi (réglable). Avec les valeurs par défaut, cela fait environ 0,8 volume de pièce par heure, l'ordre de grandeur d'une ventilation naturelle par conduit shunt.
- Plafond : dalle de béton de 18 cm, dont on garde la moitié, car on suppose que la chambre du dessus vit la même chose que la nôtre. Elle stocke la chaleur sans la perdre. Le sol (moquette) et les murs intérieurs (doublage en plâtre) sont considérés comme presque découplés de l'air.
- Les autres murs ne laissent pas passer de chaleur, car les pièces voisines sont à une température proche.
- Les occupants apportent 100 W chacun, répartis sur toute la pièce. Le soleil n'est pas pris en compte.
- Le thermostat allume tous les radiateurs quand la température moyenne de l'air passe sous Tc - 0,5 °C et les éteint au-dessus de Tc + 0,5 °C.

En régime établi, les pertes valent toujours `(U_mur S_mur + U_fenêtre S_fenêtre) / 0,75 × (T - Text)`, c'est-à-dire la loi de Newton `h S (T - Text)` du cahier des charges. Les murs en béton changent seulement la vitesse à laquelle la pièce se refroidit et se réchauffe.

Le calcul avance par petits pas de temps (schéma explicite), choisis automatiquement pour rester stable. À chaque cycle, le programme vérifie que l'énergie stockée dans l'air et le béton est bien égale aux apports moins les pertes (colonne `ecart_bilan_energie_pct` du résumé, qui doit rester proche de 0).

### Température ressentie

Le confort se juge sur la température ressentie (température opérative), moyenne de la température de l'air et de celle des parois :

```
T_ressentie = (T_air + T_parois) / 2
```

`T_parois` est la moyenne des températures de surface de toutes les parois, pondérée par leur surface. La surface d'une paroi est plus froide que l'air d'autant plus qu'elle laisse passer de chaleur (`T_surface = T_air - flux par m² × 0,13`). Le sol et les murs intérieurs sont pris à la température de l'air.

Par défaut, le thermostat régule sur cette température ressentie (`regulation_ressentie`). Avec des murs froids, l'air est donc chauffé au-dessus de 20 °C pour que l'on ressente 20 °C.

### Scénarios d'occupation et heure de relance

Un scénario (`scenario.py`) est une suite de périodes : heure de début, nombre d'occupants, consigne. Exemple d'une journée de ski : 20 °C la nuit, hors-gel (7 °C) à partir de 9 h, relance à une heure donnée, retour des skieurs à 17 h.

`relance.py` cherche l'heure de relance la plus tardive pour laquelle la température ressentie atteint 20 °C avant l'arrivée. Une fois atteinte, le thermostat la maintient en moyenne à 20 °C jusqu'au retour des occupants. Elle procède par dichotomie : chaque essai coupe en deux l'intervalle possible, donc une dizaine de simulations suffit pour une précision de 5 min sur une fenêtre de 24 h.

Pour comparer, l'option `--inertie_murs non` retire la masse des murs : la pièce redevient un simple volume d'air.

### Valeurs par défaut et sources

Les valeurs décrivent une chambre dans un immeuble de station de ski construit dans les années 1970, comme ceux de La Plagne : béton banché non isolé et convecteurs électriques. Nous n'avons pas trouvé de données publiées sur la composition exacte des murs des immeubles de La Plagne. Nous avons donc pris la fiche type des copropriétés de stations de sports d'hiver de l'Agence Qualité Construction.

| Paramètre | Valeur | Source ou justification |
|---|---|---|
| Puissance d'un radiateur | 2000 W | les pertes de la chambre atteignent environ 1,5 kW par grand froid |
| Consigne Tc | 20 °C | |
| Température initiale (air et béton) | 16 °C | |
| Mur de façade | béton 20 cm non isolé | fiche ProRénov LC-14-b, station de sport d'hiver 1969-1989 |
| U mur | 3,5 W/(m².K) | béton nu 20 cm : 1 / (0,13 + 0,20 / 1,75 + 0,04) |
| U fenêtre | 3,3 W/(m².K) | double vitrage 4/12/4 ancien en menuiserie alu ou bois (fiche LC-14-b) |
| Fenêtre | 1,6 m × 1,4 m | |
| Béton | 2300 kg/m³, 1000 J/(kg.K), 1,75 W/(m.K) | valeurs usuelles du béton plein (règles Th-U, NF EN ISO 10456) |
| Résistances de surface | 0,13 m².K/W dedans, 0,04 dehors | règles Th-U |
| Plafond | dalle béton 18 cm, demi-épaisseur | |
| Inertie totale | environ 7 MJ/K, soit 350 kJ/K par m² de plancher | proche de la classe « très lourde » de NF EN ISO 13790 (370 kJ/(m².K)) |
| Part de l'air neuf dans les pertes | 25 % | choix du groupe |
| Occupants | 1 | |
| Diffusivité effective | 0,01 m²/s | à ajuster |
| Air et meubles | 2 × la capacité de l'air | |

Sources :
- [Fiche typologie LC-14-b, logement collectif en station de sport d'hiver (AQC, ProRénov, 2021)](https://proreno.fr/storage/media/shares/pdf/00126/FicheTypologie-LC14b.pdf) : béton 20 cm non isolé, double vitrage 4/12/4, ventilation par conduit shunt, convecteurs électriques, 266 kWh/m² par an.
- [Notice Mérimée de la station de La Plagne](https://pop.culture.gouv.fr/notice/merimee/ACR0000164) : construction de 1961 à 1974 (Plagne Centre, Aime 2000, Bellecôte).
- [Atelier rénovation des copropriétés de Tignes (DREAL Auvergne-Rhône-Alpes, 2025)](https://www.auvergne-rhone-alpes.developpement-durable.gouv.fr/IMG/pdf/20251204-pre-l2c_tignes.pdf) : la moitié des lits des stations ont été construits avant 1975, 28 % des logements des stations sont classés F ou G.

Ordre de grandeur obtenu : sur 24 h de temps clair à 1800 m, en partant de 16 °C, la chambre consomme environ 34 kWh, soit 1,4 kW en moyenne. Sans la masse des murs, on obtient 28 kWh : l'écart vient de l'énergie qu'il faut mettre dans le béton pour le réchauffer.

### Profils de température extérieure

Chaque profil suit une journée type d'hiver : minimum vers 7 h, maximum vers 15 h. Le même profil est répété chaque jour pour les cycles de plusieurs jours. Le cycle commence à minuit.

| Profil | Minimum | Maximum |
|---|---|---|
| Montagne 1800 m, temps clair | -14 °C | -1 °C |
| Montagne 1800 m, couvert | -7 °C | -3 °C |
| Vague de froid 2300 m | -22 °C | -12 °C |
| Redoux | -2 °C | 6 °C |

Ce sont des ordres de grandeur pour une station des Alpes du Nord en janvier. On pourra les remplacer par de vraies mesures (Météo-France) dans `simulateur_chauffage/profils.py`.

## Campagne de simulation (en préparation)

Le simulateur va servir à chiffrer, en kWh, ce que fait gagner un pilotage intelligent du chauffage par rapport à des pilotages classiques, pour une location au ski à La Plagne chauffée à l'électricité. Le détail est dans le document `Campagne_de_simulation.pdf` du projet. Rien n'est encore lancé.

**Pilotages comparés**

- Classiques : consigne fixe 19 °C, consigne fixe 21 °C (24 h sur 24), et double consigne 21 °C de 8 h à 21 h, 19 °C sinon.
- Intelligent : réduit ou coupure pendant l'absence (hors-gel à 7 °C quand le logement est vide), relance pour avoir 20 °C ressentis (moyenne de l'air et des parois) au plus tard à l'arrivée, sans tolérance, et jamais moins de 19 °C la nuit.

**Scénarios.** Une semaine de ski classique, et une rotation de location (départ à 12 h, un jour entier vide, arrivée à 12 h le surlendemain). Chaque semaine est précédée de 2 jours de chauffe pour mettre le béton dans un état réaliste.

**Plan proposé (à valider).** Profils de Text doux, moyen et froid de décembre-janvier ; radiateur de 1000, 1500 ou 2000 W ; 1 à 4 occupants ; 3 niveaux d'isolation (béton nu, rénovation légère, isolé par l'extérieur) ; retour du ski à 16 h ou 18 h. Cela fait 432 situations. Pour chacune : les 3 pilotages classiques et le pilotage intelligent avec 6 températures de réduit (de 7 à 18 °C) et 5 erreurs de prévision de l'heure d'arrivée (−1 h, −30 min, exacte, +30 min, +1 h). Au total, environ 14 000 semaines simulées.

**Coût de calcul.** Une semaine simulée prend environ 34 s sur un cœur. Le pas de calcul (environ 1 s) est imposé par la stabilité du schéma, donc décider toutes les 5 min ne coûte pas plus cher que toutes les 20 min. La campagne représente environ 135 h de calcul sur un cœur, soit environ 17 h sur une machine à 8 cœurs. Un maillage de 40 cm serait environ 5 fois plus rapide, à condition de vérifier que les résultats restent proches.

**Validation d'abord.** Avant la campagne, on compare le simulateur aux ordres de grandeur connus, puis aux mesures des maisons jumelles du Fraunhofer IBP ([IEA EBC Annexe 58](https://www.ibp.fraunhofer.de/en/projects-references/bes_model_validation_validation_datasets_from_the_fraunhofer_ibp_twin_houses.html)), en reproduisant leur configuration.

**Ensuite.** Simuler 3 chambres mitoyennes avec 3 emplois du temps différents, pour mesurer l'effet des chambres voisines sur la stratégie de chauffage.

## Changer la pièce

La pièce est décrite dans un fichier TOML, sans toucher au code. Il suffit de copier `pieces/chambre_type.toml` et de modifier :

- les dimensions et le pas du maillage ;
- le côté de la façade (`nord`, `sud`, `est` ou `ouest`) ;
- les fenêtres (début et fin le long de la façade, hauteur vitrée) ;
- la table `[construction]` (épaisseurs et propriétés du béton, surface de parois intérieures qui échange avec l'air) ;
- les radiateurs (position x, y), autant qu'on veut ;
- les obstacles, c'est-à-dire les zones sans air (salle de bain, placard, mur intérieur). Plusieurs rectangles permettent de faire une pièce en L ou plusieurs pièces.

Le programme refuse une description incohérente : dimension qui n'est pas un multiple du pas, radiateur hors de la pièce ou dans un obstacle, fenêtre hors du mur, obstacle plus fin qu'une maille, poche d'air complètement isolée par des obstacles.

Repère : x va de l'ouest vers l'est, y va du sud vers le nord, en mètres, avec l'origine dans le coin sud-ouest.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `piece.py` | lecture du fichier TOML et construction du maillage |
| `physique.py` | équations sur le maillage (diffusion, flux, sources, pas de temps stable) |
| `parois.py`, `enveloppe.py` | béton, fenêtres et air neuf : résistances et capacités du modèle RC |
| `regulation.py` | thermostat tout ou rien |
| `profils.py` | profils de température extérieure |
| `simulation.py` | boucle de calcul, bilan d'énergie, enregistrement des séries |
| `cycle.py` | déroulement d'un cycle complet |
| `confort.py` | température ressentie (air et parois) |
| `scenario.py`, `relance.py` | scénarios d'occupation, recherche de l'heure de relance |
| `resultats.py` | indicateurs de fin de cycle |
| `export.py`, `graphiques.py` | fichiers CSV, Excel et PNG |
| `widgets.py`, `vue.py`, `interface.py` | fenêtre matplotlib (commandes, affichage, déroulement) |
| `unites.py` | conversions d'unités |
| `cli.py` | lancement sans interface |

## Tests

```
python -m pytest
```

Les tests vérifient entre autres :

- la conservation de l'énergie par la diffusion et le bilan global à chaque cycle, murs et air neuf compris ;
- les pertes en régime établi, identiques avec ou sans masse des murs, et la part de 25 % pour l'air neuf ;
- le ralentissement du refroidissement par le béton, et l'inertie proche de la classe « très lourde » ;
- la stabilité du schéma (stable avec le pas choisi, instable 10 % au-dessus de la limite théorique) ;
- le refroidissement et la montée en température comparés à la solution exacte du modèle à une seule température ;
- l'équilibre avec les seuls occupants (100 W apportés, 100 W perdus) ;
- le fait que le résultat change peu quand on affine le maillage ou le pas de temps ;
- la cohérence entre les séries exportées et l'énergie du résumé ;
- le refus des descriptions de pièce incohérentes ;
- l'hystérésis du thermostat, les profils de Text, les exports et le verrouillage de l'interface.

## Limites actuelles

- Pas de soleil, pas d'échanges avec les chambres voisines.
- Les radiateurs sont ponctuels (une maille chacun) et tous commandés ensemble.
- Le chauffage de l'air par un radiateur est simplifié : pas de panache d'air chaud ni de stratification en hauteur.
- La diffusivité effective et la surface de béton qui échange avec l'air sont des paramètres de réglage, à caler sur des mesures quand on en aura.
- Le plafond suppose que la chambre du dessus suit le même chauffage. Si elle reste chauffée, notre chambre se refroidit moins vite que ce que donne le simulateur.
