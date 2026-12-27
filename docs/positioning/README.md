# Projet CaterKiller — Localiser des nids à partir de photos de drone

À partir des photos prises par un drone DJI et de la position des nids repérés sur ces photos,
le projet calcule pour chaque nid :

- un **identifiant unique** (le même nid vu sur plusieurs photos n'est compté qu'une fois) ;
- sa **position GPS** (latitude, longitude, hauteur), pour le cartographier ;
- sa **position par rapport au drone** sur les 3 axes X (avant), Y (droite), Z (bas), pour chaque photo.

---

## Sommaire

1. [Installation](#installation)
2. [Fichiers du projet](#fichiers-du-projet)
3. [Lancer le projet](#lancer-le-projet)
4. [Les étapes en détail](#les-étapes-en-détail)
5. [Fichiers d'entrée et de sortie](#fichiers-dentrée-et-de-sortie)
6. [Données lues pour chaque photo](#données-lues-pour-chaque-photo)
7. [Les repères utilisés](#les-repères-utilisés)
8. [Précision et limites](#précision-et-limites)
9. [Pour aller plus loin](#pour-aller-plus-loin)

---

## Installation

```bash
pip install numpy pillow
```

Jeu de photos d'entraînement (29 photos d'un DJI Phantom 3, avec métadonnées complètes) :

```bash
git clone --depth 1 https://github.com/merkato/odm_mygla_dataset
```

Tous les fichiers `.py` et `.csv` doivent être dans **le même dossier**, et les commandes sont à
lancer **depuis ce dossier**.

---

## Fichiers du projet

| Étape | Fichier | À lancer ? | Rôle |
|---|---|---|---|
| 1 | `read_metadata.py` *(nom à adapter)* | **Oui** | Lit les métadonnées des photos → `metadata.csv` |
| 2 | `assign_nest_ids.py` | **Oui** | Regroupe les détections d'un même nid → `detections.csv` |
| 3 | `triangulation.py` | **Oui** | Position et GPS de chaque nid → `nests.csv` |
| 4 | `relative_position.py` | **Oui** | Position de chaque nid par rapport au drone → `relative_positions.csv` |
| — | `geometry.py` | **Non** | Boîte à outils : les fonctions de calcul utilisées par les étapes 2, 3 et 4 |

> **`geometry.py` n'est pas à lancer.** Il regroupe les fonctions de géométrie (pixel → direction,
> caméra → monde, GPS ↔ mètres) que les étapes 2, 3 et 4 importent automatiquement
> (`from geometry import ...`). Lancé seul (`python3 geometry.py`), il affiche un exemple de calcul
> sur une photo, pour vérifier que tout fonctionne, sans rien enregistrer.

Chaque fichier a son explication détaillée : `etape1_explication.md` à `etape4_explication.md`,
et `geometry_explication.md`.

---

## Lancer le projet

### Entrées nécessaires

| Entrée | Contenu |
|---|---|
| Les photos du drone | Fichiers **d'origine** (carte SD), dans `odm_mygla_dataset/images/` |
| `yolo_detections.csv` | Position des nids sur les photos : `image,u,v` (plus tard produit par YOLO) |

### Ordre d'exécution : 1 → 2 → 3 → 4

```bash
python3 read_metadata.py         # étape 1 : crée metadata.csv
python3 assign_nest_ids.py       # étape 2 : crée detections.csv (avec les identifiants des nids)
python3 triangulation.py         # étape 3 : crée nests.csv (GPS des nids)
python3 relative_position.py     # étape 4 : crée relative_positions.csv (X, Y, Z)
```

```
photos ──► étape 1 ──► metadata.csv ─────────────────┐
                                                     │      (geometry.py : fonctions utilisées par 2, 3, 4)
yolo_detections.csv ──► étape 2 ──► detections.csv ──┼──► étape 3 ──► nests.csv
                                                     │
                                                     └──► étape 4 ──► relative_positions.csv
```

| Quand relancer | Quoi |
|---|---|
| Nouvelles photos | Toutes les étapes, dans l'ordre |
| Nouvelles détections (même photos) | Étapes 2, 3, 4 |
| Changement d'un réglage de l'étape 2 (tolérance) | Étapes 2, 3, 4 |

> L'étape 4 n'a pas besoin de `nests.csv` : elle recalcule les positions elle-même.
> L'étape 3 sert à produire `nests.csv` pour la **cartographie**.

---

## Les étapes en détail

| Étape | Ce qu'elle fait | Principe |
|---|---|---|
| **1** Métadonnées | Lit, dans chaque photo, le GPS, l'altitude, les angles du gimbal et du drone, la focale et la taille de l'image | Bloc XMP de DJI + EXIF standard |
| **2** Identifiant des nids | Trouve combien il y a de nids et quelles détections correspondent au même nid | Les rayons d'un même nid se croisent au même endroit |
| **3** Triangulation | Calcule la position de chaque nid à partir de toutes ses photos, puis son GPS | Point le plus proche de tous les rayons (moindres carrés) |
| **4** Position relative | Exprime la position du nid par rapport au drone, pour chaque photo | Décalage drone → nid, tourné dans le repère du drone |

Les calculs communs sont dans **`geometry.py`** :

| Chapitre | Fonctions | Ce qu'elles font | Principe |
|---|---|---|---|
| 1 | `read_photo`, `pixel_to_direction` | Pixel du nid `(u, v)` → direction vue depuis la caméra | Écart au centre de l'image ÷ focale en pixels |
| 2 | `rotation`, `camera_to_world` | Direction caméra → direction réelle (Nord, Est, Bas) | Rotation par les angles du gimbal (cap, tangage, roulis) |
| 3 | `gps_to_meters`, `meters_to_gps` | Position du drone à chaque photo ↔ mètres | Rayon de la Terre × angle, corrigé par le cosinus de la latitude |

**Un rayon**, c'est une demi-droite qui part de la position du drone au moment d'une photo
(`gps_to_meters`), dans la direction du nid (`pixel_to_direction` puis `camera_to_world`).
Un seul rayon ne donne pas la distance : il faut **au moins 2 photos** prises depuis des endroits
différents pour la retrouver.

---

## Fichiers d'entrée et de sortie

### `yolo_detections.csv` (entrée)

| Colonne | Contenu |
|---|---|
| `image` | Nom de la photo |
| `u`, `v` | Pixel du centre du nid (u vers la droite, v vers le bas, depuis le coin en haut à gauche) |

### `metadata.csv` (étape 1)

Une ligne par photo, colonnes décrites dans [Données lues pour chaque photo](#données-lues-pour-chaque-photo).

### `detections.csv` (étape 2)

Le contenu de `yolo_detections.csv` **plus** la colonne `nest_id` (`N1`, `N2`…).
Les détections rattachées à aucun nid vont dans `unassigned_detections.csv`.

### `nests.csv` (étape 3)

| Colonne | Contenu |
|---|---|
| `nest_id` | Identifiant du nid |
| `latitude`, `longitude` | Coordonnées GPS, en degrés décimaux |
| `height_m` | Hauteur au-dessus du point de décollage, en mètres |
| `photos` | Nombre de photos utilisées |
| `mean_distance_to_rays_m` | Qualité : plus c'est petit, plus la position est fiable |

S'importe directement dans **Google My Maps**, **uMap** ou **QGIS** pour cartographier les nids.

### `relative_positions.csv` (étape 4)

| Colonne | Contenu |
|---|---|
| `nest_id`, `image` | Le nid et la photo |
| `X_forward_m` | Distance devant le drone (négatif = derrière) |
| `Y_right_m` | Distance à droite du drone (négatif = à gauche) |
| `Z_down_m` | Distance sous le drone (négatif = au-dessus) |
| `distance_m` | Distance totale drone → nid |

---

## Données lues pour chaque photo

Exemple : `dji_0032.jpg` (jeu mygla, DJI Phantom 3)

| Donnée | Source | Unité | Exemple | Signification | Utilisée |
|---|---|---|---|---|---|
| `lat` | EXIF (GPS) | degrés décimaux | 49.594020 | Latitude du drone au moment de la photo (négative au sud) | Oui |
| `lon` | EXIF (GPS) | degrés décimaux | 18.873215 | Longitude du drone (négative à l'ouest) | Oui |
| `RelativeAltitude` | XMP DJI | mètres | 32.0 | Hauteur du drone au-dessus du point de décollage | Oui |
| `AbsoluteAltitude` | XMP DJI | mètres | 600.29 | Altitude par rapport au niveau de la mer (baromètre, peu fiable) | Non |
| `GimbalYawDegree` | XMP DJI | degrés | 104.2 | Cap de la caméra : direction visée par rapport au nord, sens horaire (0 = nord, 90 = est, ±180 = sud, −90 = ouest) | Oui (`camera_to_world`) |
| `GimbalPitchDegree` | XMP DJI | degrés | −67.1 | Inclinaison de la caméra : 0 = horizon, −90 = droit vers le sol | Oui (`camera_to_world`) |
| `GimbalRollDegree` | XMP DJI | degrés | 0.0 | Bascule de la caméra sur le côté (presque toujours 0, compensée par le gimbal) | Oui (`camera_to_world`) |
| `FlightYawDegree` | XMP DJI | degrés | 103.9 | Cap du drone (direction de son nez) par rapport au nord | Oui (étape 4) |
| `FlightPitchDegree` | XMP DJI | degrés | 2.6 | Inclinaison avant/arrière du drone (positive = nez vers le haut) | Oui (étape 4) |
| `FlightRollDegree` | XMP DJI | degrés | −0.8 | Inclinaison gauche/droite du drone | Oui (étape 4) |
| `width` | EXIF | pixels | 4000 | Largeur de l'image | Oui (`pixel_to_direction`) |
| `height` | EXIF | pixels | 3000 | Hauteur de l'image | Oui (`pixel_to_direction`) |
| `focal_35mm` | EXIF | mm (équivalent 24×36) | 20.0 | Focale ramenée au format 35 mm ; donne le champ de vision (zoom). Sert à calculer la focale en pixels | Oui (`pixel_to_direction`) |

### Remarques
- **XMP DJI** : bloc de texte ajouté par DJI dans le JPEG (`drone-dji:Nom="valeur"`).
- **EXIF** : métadonnées standard de tous les appareils photo.
- Les angles `Gimbal*` donnent l'orientation de la **caméra** ; les angles `Flight*` celle du **drone**.
  Sur les photos DJI, les angles du gimbal sont exprimés par rapport au nord et à l'horizon.
- Les photos doivent être les fichiers **d'origine** de la carte SD : un export ou un envoi
  par messagerie peut effacer ces métadonnées.

---

## Les repères utilisés

| Repère | Axe 1 | Axe 2 | Axe 3 | Utilisé à |
|---|---|---|---|---|
| **Image** | u : vers la droite | v : vers le bas | — | Entrée (pixels) |
| **Caméra** | x : droite de l'image | y : bas de l'image | z : axe de visée | `pixel_to_direction` |
| **Monde (NED)** | Nord | Est | Bas | `camera_to_world`, `gps_to_meters`, étapes 2 et 3 |
| **Drone** | X : avant | Y : droite | Z : bas | Étape 4 (sortie) |

> Dans les repères NED et drone, l'axe vertical pointe **vers le bas** : une valeur positive
> signifie « en dessous ». L'origine des mètres est la photo de référence (`dji_0032.jpg`),
> au niveau du sol du point de décollage.

---

## Précision et limites

Résultats sur le jeu de test (3 points du tas de rondins jouant le rôle de nids, 40 détections) :

| Mesure | Résultat |
|---|---|
| Nombre de nids retrouvés par l'étape 2 | **3 sur 3** |
| Détections bien regroupées | 34 sur 40 (**85 %**) |
| Erreur de position des nids | **3 à 7 m** |

Les erreurs viennent surtout de deux causes **systématiques** :

| Cause | Effet mesuré | Correction |
|---|---|---|
| **Cap enregistré par le drone** faux de 10 à 20° (tangage biaisé d'environ 4°) | Les rayons se ratent de plusieurs mètres ; tolérance de l'étape 2 à 10° | Recalage des angles avec PyCOLMAP |
| **Focale EXIF** approximative (2311 px au lieu de 2727 px) | Environ 2 m d'erreur en plus | Calibration de la caméra au damier (`calibration.py`) |

- Ajouter des photos rend le résultat **plus sûr** (plus de paire de photos mal choisie), mais ne corrige pas les erreurs systématiques.
- Le GPS du drone sans RTK limite la précision absolue à **1 à 5 m**.
- L'identifiant d'un nid est unique **dans un vol**. D'un vol à l'autre, il faut comparer les positions GPS.

---

## Pour aller plus loin

| Amélioration | Statut |
|---|---|
| Brancher **YOLO** pour produire `yolo_detections.csv` | À faire (modèle à entraîner sur des photos de nids) |
| **Calibrer** la caméra du Mavic 2 Zoom au damier | Prêt : `calibration.py`, `damier_A4_25mm.pdf` |
| **Recaler les angles** avec PyCOLMAP | À intégrer comme étape supplémentaire |
| Traiter les photos **au fil de l'eau** (envoi depuis l'application Android) | À faire |

### Conseils de prise de vue (Mavic 2 Zoom)
- Garder **le même zoom** (24 mm conseillé) et **la même résolution** pendant tout le vol.
- Prendre des **photos**, pas de vidéo.
- **Tourner autour** de la zone pour voir chaque nid sous des angles variés (au moins 3 photos par nid).
- Récupérer les fichiers **d'origine**, sans passer par une messagerie.
