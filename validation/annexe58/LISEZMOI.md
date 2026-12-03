> Données : IEA EBC Annexe 58, Twin Houses Empirical Validation Dataset, Experiment 2, University of Strathclyde, DOI 10.15129/94559779-e781-4318-8842-80a2b1201668, licence CC BY 4.0

# Maisons jumelles Fraunhofer IBP (Holzkirchen) – Expérience 2, maison O5

Extrait des données mesurées pour valider le simulateur thermique, et résumé de la
spécification *Empirical Whole Model Validation and Common Exercise for Identification –
Modelling Specification – Test Case Twin_House_Experiment_2* (Strachan, Heusler, Kersken,
Jiménez, 11.02.2016), notée « spec. » ci-dessous. Les numéros de page sont ceux du PDF (p. 1 = page de titre).

Vocabulaire : la spécification ne parle pas de « zone 1 / zone 2 ». Ici :

- **zone 1** = les 4 pièces sud reliées par de grandes ouvertures sans porte : séjour (*living room*),
  couloir (*corridor*), chambre enfant / chambre sud (*children's bedroom*), salle de bain (*bathroom*) ;
- **zone 2** = les 3 pièces nord, isolées de la zone 1 par des portes scotchées et tenues à 22 °C :
  cuisine (*kitchen*), entrée (*lobby*, colonne `doorway`), chambre nord-est (*bedroom*, colonne `parents`)
  (spec. p. 5, p. 8, p. 12 note 1).

## 1. Le fichier `O5_exp2_10min.csv`

- Source : `Supplementary_files/Measured_data_supplied/Experiment_2/Twin_house_exp2_10min.xlsx`
  (feuille `test_case_2`), seule maison mesurée dans cette expérience : O5 (spec. p. 3).
- Pas de temps : 10 min (moyennes de mesures à 1 min). L'horodatage est la **fin** de l'intervalle :
  la ligne 00:10:00 est la moyenne de 00:00 à 00:10 (spec. p. 28).
- Période : du 09.04.2014 00:10 au 03.06.2014 00:00, 7 920 lignes.
- Heure : les données sont en **heure d'hiver d'Europe centrale (CET = UTC+1) toute l'année**, sans heure d'été
  (spec. p. 6). Les colonnes `Date` et `Time` sont celles d'origine (CET) ; la colonne `timestamp_UTC`
  est ajoutée (= CET − 1 h).
- Format : séparateur virgule, point décimal, UTF-8. Les en-têtes sont les noms d'origine suivis de
  l'unité d'origine entre crochets ; les en-têtes qui contiennent une virgule sont entre guillemets.
- Cellules vides :
  - 389 pas (du 23.05.2014 17:40 au 26.05.2014 10:20) : panne de l'acquisition, toutes les mesures de la maison
    sont absentes (la météo est présente). Les pièces voisines ont continué à être régulées (spec. p. 26 et p. 29) ;
  - 38 pas le 28.04.2014 sur `living_SUA_AT` (`#VALUE!` dans le classeur) ;
  - 5 valeurs isolées de rayonnement global horizontal.
- À savoir (spec. p. 29) : les trous du 16.04 20:09 → 17.04 07:46 et du 28.04 01:33 → 08:01 ont été comblés
  par interpolation linéaire dans le classeur (en rouge dans l'original ; l'information de couleur est perdue
  dans le CSV). `living_SUA_AT` (température de soufflage à l'entrée du séjour, colonne « AI » du classeur)
  est **estimée** par calcul de pertes dans la gaine jusqu'au 14.05.2014, puis **mesurée** (spec. p. 19 et p. 29).
- Pas de radiateur dans le couloir (spec. p. 20) : il n'y a donc pas de colonne de puissance pour le couloir.

| Groupe | Colonnes |
|---|---|
| Temps | `timestamp_UTC`, `Date`, `Time` |
| Météo | `Ambient temperature` ; rayonnement `global horizontal`, `diffuse horizontal`, `south vertical`, `east vertical`, `west vertical`, `north vertical` (W/m²) |
| Zone 1, air | `living_h010cm_AT`, `living_h110cm_AT` (capteur de régulation), `living_h170cm_AT`, `corridor_AT`, `child_h010/h110/h170_AT`, `bath_h010/h110/h170_AT` (hauteurs 10, 110, 170 cm) |
| Zone 2, air | `kitchen_AT`, `doorway_AT`, `parents_AT` |
| Sous-sol, combles | `cellar_AT`, `attic_west_h010/h110/h170_AT`, `attic_east_h010/h110/h170_AT` |
| Chauffage zone 1 (W) | `heat_elP_living_room`, `heat_elP_children_room`, `heat_elP_bath_room` |
| Ventilation | `vent_SUA_VFR` (débit soufflé, m³/h), `vent_SUA_AT` (soufflage mesuré au sous-sol), `living_SUA_AT` (soufflage à l'entrée du séjour), `vent_EHA_VFR`, `vent_EHA_AT` (air extrait) |

## 2. Phases de l'expérience

Réalisées (spec. tableau 8, p. 28–29, et `Minute_book_Test_Case_TWIN_House_2.pdf` cité p. 22) :

| Phase | Début | Fin | Consigne |
|---|---|---|---|
| Initialisation / température constante | 09.04.2014 00:00 | 29.04.2014 01:00 | 30 °C dans les 4 pièces sud |
| ROLBS (séquence binaire pseudo-aléatoire de puissance) | 29.04.2014 01:00 | 14.05.2014 01:00 | 1800 W séjour, 500 W chambre sud, 500 W salle de bain |
| Réinitialisation (température constante) | 14.05.2014 01:00 | 20.05.2014 01:00 | 30 °C |
| Évolution libre | 20.05.2014 01:00 | 03.06.2014 00:00 | aucun chauffage dans la zone 1 |
| dont panne d'acquisition | 23.05.2014 17:29 | 26.05.2014 10:24 | |

Pendant toute l'expérience, sous-sol, combles et pièces nord sont tenus à 22 °C (spec. p. 5, tableau 5 p. 22).

- Le tableau 8 indique « 20.5.14 00:00 » pour le début de l'évolution libre, mais la ligne précédente
  finit à 01:00 et les données montrent l'arrêt des radiateurs après 20.05.2014 01:00. J'ai retenu 01:00.
- Le planning prévu (tableau 5, p. 22) était : jours 1–10 initialisation, 11–24 ROLBS, 25–31 réinitialisation,
  32–40 évolution libre. Une panne d'acquisition le 23.04 a fait perdre le calendrier : le ROLBS n'a pas
  démarré le 19.04 et l'initialisation a été relancée (cahier de manip).
- La séquence ROLBS (pas de 1 h, impulsions de 1 h à 90 h, 342 h au total) est donnée au tableau 6 (p. 23).

## 3. Parois de la zone 1 (spec. tableau 2, p. 10–11)

Couches de l'extérieur vers l'intérieur. e = épaisseur, λ = conductivité, ρ = masse volumique, c = capacité thermique massique.

**Mur extérieur sud et nord `extwall_S_N` (U = 0,2 W/m²K)**

| Couche | e (m) | λ (W/m·K) | ρ (kg/m³) | c (J/kg·K) |
|---|---|---|---|---|
| Enduit extérieur | 0,01 | 0,8 | 1200 | 1000 |
| Isolant PU | 0,12 | 0,035 | 80 | 840 |
| Ancien enduit extérieur | 0,03 | 1,0 | 1200 | 1000 |
| Brique alvéolaire | 0,30 | 0,22 | 800 | 1000 |
| Enduit intérieur | 0,01 | 1,0 | 1200 | 1000 |

Sous la fenêtre de type 3 (`extwall_S_N under window type 3`, U = 0,22) : la même chose avec 0,20 m de brique.

**Mur extérieur est `extwall_E` (U = 0,19)** : comme ci-dessus mais isolant PU de 0,08 m, λ = 0,022.

**Mur extérieur ouest** : il est partagé verticalement en deux moitiés d'isolants différents (note 3, p. 12) :
`extwall_Ws` (U = 0,28), EPS 0,08 m, λ = 0,04 ; `extwall_Wn` (U = 0,26), laine minérale 0,08 m, λ = 0,036.
Autres couches identiques à `extwall_S_N`.

Absorptivité solaire / émissivité : 0,23 / 0,9 à l'extérieur, 0,17 / 0,9 à l'intérieur.

**Cloisons intérieures**

| Paroi | Couches |
|---|---|
| `intwall_1` (IW) | enduit 0,01 m (λ 0,35 ; ρ 1200 ; c 1000) + brique alvéolaire 0,24 m (λ 0,331 ; ρ 1000 ; c 1000) + enduit 0,01 m |
| `int_wall_2` (IW_DÜNN) | idem avec 0,115 m de brique |

**Plafond, vers les combles `ceiling` (U = 0,233)** : couches dans l'ordre du tableau

| Couche | e (m) | λ | ρ | c |
|---|---|---|---|---|
| Chape | 0,04 | 1,4 | 2000 | 1000 |
| Isolant | 0,04 | 0,04 | 80 | 840 |
| Béton | 0,22 | 2,0 | 2400 | 1000 |
| Enduit | 0,01 | 1,0 | 1200 | 1000 |
| Isolant sous plafond | 0,10 | 0,035 | 80 | 840 |

**Plancher, sur le sous-sol `Ground` (U = 0,29)**

| Couche | e (m) | λ | ρ | c |
|---|---|---|---|---|
| Béton | 0,22 | 2,1 | 2400 | 1000 |
| Ravoirage (*levelling fill*) | 0,029 | 0,060 | 80 | 840 |
| Panneau PUR 025 | 0,030 | 0,025 | 80 | 840 |
| Panneau composite PUR | 0,033 | 0,023 | 80 | 840 |
| Chape | 0,065 | 1,4 | 2000 | 1000 |

Portes intérieures (bois 0,04 m, λ 0,131, ρ 600 ; 1,98 × 0,935 m avec un vitrage simple de 0,38 × 0,64 m)
entre cuisine et séjour, entrée et séjour, chambre nord et couloir : fermées et scotchées (p. 11–12).
Hauteur intérieure mesurée du rez-de-chaussée : 2,495 m (p. 7).
Ponts thermiques : tableaux 4a–4d (p. 15) ; appuis 0,14, tableaux 0,08, linteaux 0,05 W/m·K (p. 15–16).

## 4. Pièces de la zone 1 : surfaces et volumes

**Absents de la spécification.** Elle ne donne aucune surface de mur ou de fenêtre par pièce, ni de surface au sol
ou de volume. Elle renvoie aux plans (`Zwillingshäuser_Plansatz.pdf`, `Plan EG_Experimentierhäuser*.dwg`,
p. 7). Ce sont des dessins vectoriels sans texte exploitable : il faudra relever les cotes à la main.
Ce qu'on trouve dans la spécification :

- types de fenêtres (tableau 1, p. 9 ; affectation aux façades sur la figure 3, image uniquement) :

| Type | Hors-tout avec caisson de volet (m²) | Hors-tout sans caisson (m²) | Vitrage (m²) | Longueur de bord du vitrage (m) | Cadre (m²) |
|---|---|---|---|---|---|
| 1 | 1,74 × 1,23 = 2,14 | 1,54 × 1,23 = 1,89 | 1,30 × 0,99 = 1,29 | 4,62 | 0,60 |
| 2 | 2,57 × 1,11 = 2,85 | 2,37 × 1,11 = 2,63 | 2,13 × 0,865 = 1,84 | 6,04 | 0,79 |
| 3 (porte-fenêtre du séjour, sud) | 1,74 × 3,34 = 5,81 | 1,54 × 3,34 = 5,14 | 3 × 1,385 × 0,99 = 4,11 | 14,4 | 1,03 |
| 4 (combles, est) | 2,57 × 1,11 = 2,85 | 2,37 × 1,11 = 2,63 | 1,84 | 6,04 | 0,79 |

- le vitrage sud du séjour diffère des plans (p. 7) ;
- hauteur sous plafond : 2,495 m (p. 7).

## 5. Fenêtres et volets

- Double vitrage peu émissif, lame d'argon à 90 % : float clair 4 mm, gaz 16 mm, Interpane Iplus E 4 mm (p. 12).
- U fenêtre = **1,2 W/m²K** (EN ISO 10077-1) ; U vitrage 1,1 ; U cadre 1,0 ; ψ du bord du vitrage 0,05 W/m·K (p. 12).
- Facteur solaire g (SHGC) en incidence normale : **0,602** (spectre EN 410), 0,571 (NFRC) ; valeur hémisphérique 0,525 / 0,497 ;
  le fabricant annonce 0,62. Transmission solaire directe en incidence normale : 0,543 (EN 410). Valeurs selon l'angle : tableaux 3a et 3b (p. 12–13).
- Volets roulants (p. 6 et p. 13) : **levés dans toutes les pièces sud (zone 1)**, baissés dans la cuisine, la chambre nord
  et les combles. Volets en aluminium remplis de mousse PUR (λ 0,023) ; absorptivité mesurée 0,32.

## 6. Infiltration et ventilation

- Infiltration : seuls des essais de pressurisation sont donnés, pas de taux en conditions normales (p. 21).
  Maison O5 : n50 = 1,54 vol/h pour tout le rez-de-chaussée ; **n50 = 2,3 vol/h pour la zone séjour–couloir–salle de bain–chambre enfant**
  portes scotchées (mesure préliminaire : 2,49). Les fuites de la porte-fenêtre du séjour ne sont pas comptées (la porte soufflante y était montée).
  Fenêtres de classe 4 (EN 12207).
- Ventilation mécanique (p. 6, p. 17–19) : soufflage nominal **60 m³/h** dans le séjour, reprise de **30 m³/h** dans la
  chambre enfant et **30 m³/h** dans la salle de bain, bouches au plafond, gaines de 10,1 cm. Le débit et la température de soufflage
  sont mesurés (colonnes du CSV). La gaine non isolée qui traverse la cuisine réchauffe l'air soufflé ; l'échange est estimé dans la
  colonne « Kitchen heat exchange with ductwork » du classeur (non reprise dans le CSV).
- Radiateurs électriques Dimplex AKO K 810/K 811, 30 % rayonnement / 70 % convection, réponse en 1–2 min ;
  un par pièce sauf le couloir (p. 19–20).

## 7. Comparaison avec le simulateur

Lancer depuis la racine du dépôt (environ 6 min sur un cœur) :

    PYTHONPATH=. python -m validation.annexe58.comparer

- `zone1.toml` : la zone 1 vue comme une seule pièce de 9 m x 6 m (dimensions **estimées**), maillage 60 cm.
- `donnees.py` : lecture du CSV en séries à pas de 10 min (temps compté depuis le 09.04.2014 00:00 CET).
- `modele.py` : valeurs de la spécification, et ce que la chambre type n'a pas (voisins à température mesurée,
  ventilation mesurée, soleil à travers les vitrages, puissance de chauffage imposée).
- `comparer.py` : réglage d'un paramètre sur la fin de l'initialisation (24 au 29 avril), simulation des
  8 semaines, indicateurs par phase, test en énergie sur la réinitialisation, figures.
- `resultats/` : figures, indicateurs (`indicateurs.csv`), réglage (`reglage.csv`), énergie, séries à 10 min.

Résultat (modèle réglé, température moyenne de la zone 1) : écart moyen absolu entre −0,2 et +0,2 K
selon la phase, RMSE de 0,5 à 0,7 K, énergie de chauffage à 30 °C sur 5 jours à +2,4 % de la mesure.
Le compte rendu détaillé est dans le dossier du projet.
