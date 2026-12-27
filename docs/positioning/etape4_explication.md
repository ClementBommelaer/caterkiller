# Étape 4 — Position du nid par rapport au drone

> **Objectif :** exprimer la position du nid **vue depuis le drone**, sur les 3 axes du drone :
> **X avant, Y droite, Z bas**. C'est la **sortie demandée** dans l'énoncé du projet.

**Fichier :** `relative_position.py` **Entrées :** `metadata.csv` + `detections.csv`
**Sortie :** `relative_positions.csv` : `(X, Y, Z)` en mètres pour chaque nid et chaque photo
**Dépendances :** `pip install numpy` · utilise `geometry.py` et `triangulation.py`

---

## Sommaire

1. [Le principe](#le-principe)
2. [Partie 1 — Les imports](#partie-1--les-imports)
3. [Partie 2 — La fonction `relative_to_drone`](#partie-2--la-fonction-relative_to_drone)
4. [Partie 3 — Le programme](#partie-3--le-programme)
5. [Résultat attendu](#résultat-attendu)
6. [Vérifications de bon sens](#vérifications-de-bon-sens)
7. [Récapitulatif du projet](#récapitulatif-du-projet)

---

## Le principe

À l'étape 3, on a la position de chaque nid dans le **repère du monde** (Nord, Est, Bas).
Mais l'énoncé demande sa position **par rapport au drone**, sur les axes du drone :

| Axe | Direction | Valeur positive |
|---|---|---|
| **X** | Avant | le nid est **devant** le drone |
| **Y** | Droite | le nid est à **droite** du drone |
| **Z** | Bas | le nid est **sous** le drone |

Deux opérations suffisent :

1. **Soustraire** la position du drone : on obtient le décalage drone → nid, encore en (Nord, Est, Bas).
2. **Tourner** ce décalage dans le repère du drone, avec ses angles de vol (`Flight*`).

> **Pourquoi les angles `Flight*` et pas `Gimbal*` ?** Dans `camera_to_world` (`geometry.py`), on voulait savoir où regarde la
> **caméra** : on utilisait le gimbal. Ici, on veut les axes **du drone** lui-même (son avant, sa droite) :
> on utilise son orientation de vol.

---

## Partie 1 — Les imports

```python
from geometry import read_photo, rotation
from triangulation import locate_nests

OUTPUT = "relative_positions.csv"
```

| Élément | Fichier | Rôle |
|---|---|---|
| `rotation` | `geometry.py` | La matrice de rotation du chapitre 2, **réutilisée** pour le drone |
| `read_photo` | `geometry.py` | Relit les métadonnées d'une photo |
| `locate_nests` | `triangulation.py` | Position de **tous les nids** (étape 3) |
| `OUTPUT` | — | Le fichier CSV où sont enregistrés les résultats |

---

## Partie 2 — La fonction `relative_to_drone`

```python
def relative_to_drone(nest, drone, m):
    offset = nest - drone
    R_drone = rotation(m["FlightYawDegree"], m["FlightPitchDegree"], m["FlightRollDegree"])
    return R_drone.T @ offset
```

| Ligne | Rôle |
|---|---|
| `offset = nest - drone` | **Décalage** du drone vers le nid, en (Nord, Est, Bas). |
| `rotation(Flight...)` | Matrice qui tourne un vecteur du repère **drone** (avant, droite, bas) vers le repère **monde** (Nord, Est, Bas). |
| `R_drone.T` | La **transposée** de la matrice. Pour une rotation, c'est la **rotation inverse** : du monde vers le drone. |
| `R_drone.T @ offset` | Le décalage exprimé sur les axes du drone : **(X avant, Y droite, Z bas)**. |

### Pourquoi la transposée ?

| Matrice | Sens | Utilisée à |
|---|---|---|
| `R` | repère drone/caméra → repère monde | `camera_to_world` (direction de la caméra vers le monde) |
| `R.T` | repère monde → repère drone | Étape 4 (position du nid vers le repère du drone) |

> Pour une matrice de rotation, **l'inverse est simplement la transposée** (lignes et colonnes échangées).
> C'est une propriété des rotations : elles ne déforment rien, elles font seulement tourner.

---

## Partie 3 — Le programme

```python
results, ref = locate_nests()

with open(OUTPUT, "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["nest_id", "image", "X_forward_m", "Y_right_m", "Z_down_m", "distance_m"])
    for nest_id, r in results.items():
        for image, drone in zip(r["images"], r["starts"]):
            m = read_photo("metadata.csv", image)
            X, Y, Z = relative_to_drone(r["point"], drone, m)
            writer.writerow([...])
```

| Élément | Rôle |
|---|---|
| `locate_nests()` | Étape 3 : la position de **chaque nid** de `detections.csv`. |
| `csv.writer(file)` | Prépare l'écriture du fichier de résultats. |
| `writer.writerow([...])` | Écrit une ligne : d'abord l'en-tête, puis une ligne par nid et par photo. |
| `for nest_id, r in results.items()` | Parcourt les nids. |
| `zip(r["images"], r["starts"])` | Parcourt en même temps chaque photo du nid et la position du drone au moment de cette photo. |
| `relative_to_drone(...)` | Étape 4 : le nid vu depuis le drone, à l'endroit où il était pour cette photo. |
| `round(X, 2)` | Arrondit à 2 décimales (au centimètre) dans le CSV. |

### Le fichier `relative_positions.csv`

C'est la **sortie finale** demandée par l'énoncé : une ligne par nid et par photo.

```
nest_id,image,X_forward_m,Y_right_m,Z_down_m,distance_m
N3,dji_0017.jpg,3.58,-3.21,4.08,6.31
N3,dji_0021.jpg,8.5,-5.31,8.42,13.09
...
```

---

## Résultat attendu

```
N3:
   dji_0017.jpg: X =   3.6 m, Y =  -3.2 m, Z =   4.1 m | distance 6.3 m
   dji_0021.jpg: X =   8.5 m, Y =  -5.3 m, Z =   8.4 m | distance 13.1 m
   ...
N1:
   ...
   dji_0038.jpg: X =   9.1 m, Y =  -0.4 m, Z =  18.5 m | distance 20.6 m
   dji_0041.jpg: X =   0.8 m, Y =  -4.3 m, Z =   4.2 m | distance 6.0 m

Saved to relative_positions.csv
```

| Exemple | X (avant) | Y (droite) | Z (bas) | Lecture |
|---|---|---|---|---|
| N3 sur `dji_0017` | 3,6 m | −3,2 m | 4,1 m | Le nid est **un peu devant**, **3 m à gauche** et **4 m sous** le drone |

Le fichier contient **39 lignes** de résultats : 10 photos pour N3, 17 pour N1, 12 pour N2.

---

## Vérifications de bon sens

| Situation | Attendu | Obtenu |
|---|---|---|
| Drone tourné vers l'**est**, nid 10 m à l'**est** | 10 m **devant** : `(10, 0, 0)` | `(10, 0, 0)` |
| Drone tourné vers l'**est**, nid 10 m au **sud** | 10 m **à droite** : `(0, 10, 0)` | `(0, 10, 0)` |

---

## Récapitulatif du projet

| Étape | Fichier | Entrée | Sortie |
|---|---|---|---|
| 1 | `read_metadata.py` | Photos JPEG | `metadata.csv` (GPS, angles, focale) |
| 2 | `assign_nest_ids.py` | `yolo_detections.csv` (sans identifiant) | `detections.csv` : **identifiant unique** de chaque nid |
| 3 | `triangulation.py` | `detections.csv` : 2 photos ou plus par nid | `nests.csv` : position de chaque nid **en mètres et en GPS** |
| 4 | `relative_position.py` | Nids + positions du drone + angles de vol | `relative_positions.csv` : **X avant, Y droite, Z bas** |
| — | `geometry.py` | — | Boîte à outils : pixel → direction, caméra → monde, GPS ↔ mètres |

> **Ordre d'exécution :** 1 → 2 → 3 → 4. `geometry.py` ne se lance pas : ses fonctions sont
> utilisées par les étapes 2, 3 et 4.

> **Suite possible :** recevoir les pixels directement de YOLO, calibrer la caméra du Mavic,
> et recaler les angles avec PyCOLMAP.
