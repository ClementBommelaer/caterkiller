# `geometry.py` — La boîte à outils géométrique

> **Rôle :** regrouper toutes les fonctions de calcul utilisées par les étapes 2, 3 et 4.
> Ce fichier **n'est pas à lancer** pour le projet : les autres fichiers l'importent avec
> `from geometry import ...`.

**Fichier :** `geometry.py` **Données utilisées :** `metadata.csv`
**Dépendances :** `pip install numpy`

> Lancé seul (`python3 geometry.py`), il affiche un **exemple** sur `dji_0032.jpg`, pour vérifier les calculs :
>
> ```
> 1. focal length = 2311 px | camera direction = [-0.106, 0.196, 1.000]
> 2. world direction = [0.051, 0.222, 0.974] -> heading 77°, 77° below the horizon
> 3. dji_0038.jpg seen from dji_0032.jpg: north = 8.2 m, east = 13.1 m, down = -22.6 m
> ```
>
> Ce bloc est placé sous `if __name__ == "__main__":` : il s'exécute avec `python3 geometry.py`,
> mais **pas** quand un autre fichier fait `from geometry import ...`.

---

## Sommaire

| Chapitre | Fonctions | Ce qu'elles font | Utilisées par |
|---|---|---|---|
| [1 — Du pixel à la direction](#chapitre-1--du-pixel-à-la-direction) | `read_photo`, `pixel_to_direction` | Métadonnées d'une photo ; pixel `(u, v)` → direction dans la caméra | Étapes 2, 3, 4 |
| [2 — De la caméra au monde](#chapitre-2--de-la-caméra-au-monde) | `rotation`, `camera_to_world` | Direction caméra → direction (Nord, Est, Bas) | Étapes 2, 3 ; `rotation` aussi à l'étape 4 |
| [3 — Du GPS aux mètres](#chapitre-3--du-gps-aux-mètres) | `gps_to_meters`, `meters_to_gps` | Position GPS ↔ position en mètres | Étapes 2, 3, 4 |

**Comment les fonctions s'enchaînent pour une détection :**

```
read_photo ──► pixel_to_direction ──► camera_to_world ──► direction du rayon (Nord, Est, Bas)
read_photo ──► gps_to_meters ─────────────────────────► point de départ du rayon (mètres)
```

---

## Chapitre 1 — Du pixel à la direction

### Les notions à connaître

#### Les coordonnées du pixel `(u, v)`

| Coordonnée | Sens | Origine |
|---|---|---|
| `u` | Horizontale (colonne), vers la **droite** | Bord gauche |
| `v` | Verticale (ligne), vers le **bas** | Bord haut |

```
(0, 0) ────────── u ──────────► (3999, 0)
  │
  │        • nid (u = 1754, v = 1954)
  v
  │
  ▼
(0, 2999)                        (3999, 2999)
```

> Plus tard, `(u, v)` sera donné par **YOLO** : c'est le centre du rectangle autour du nid
> (`boite.xywh`).

#### Le repère de la caméra

| Axe | Direction |
|---|---|
| `x` | Vers la **droite** de l'image |
| `y` | Vers le **bas** de l'image |
| `z` | **Droit devant**, dans l'axe de visée |

---

### Partie 1 — Relire la photo dans le CSV (`read_photo`)

```python
def read_photo(csv_file, image_name):
    with open(csv_file, newline="") as file:
        for row in csv.DictReader(file):
            if row["image"] == image_name:
                return {key: (value if key == "image" else float(value))
                        for key, value in row.items()}
    raise ValueError(f"{image_name} not found in {csv_file}")
```

| Élément | Rôle |
|---|---|
| `csv.DictReader` | Lit le CSV ligne par ligne ; chaque ligne devient un **dictionnaire** `{colonne: valeur}`. |
| `if row["image"] == image_name` | Cherche la ligne de la photo voulue. |
| `float(value)` | Le CSV ne contient que du texte : on reconvertit tout en nombres, sauf le nom de l'image. |
| `raise ValueError(...)` | Arrête le programme avec un message clair si la photo n'existe pas. |

---

### Partie 2 — Calculer la focale en pixels

```python
diagonal = math.hypot(m["width"], m["height"])
f = m["focal_35mm"] * diagonal / 43.27
```

La **focale en pixels** `f` traduit un écart en pixels en un angle. Plus `f` est grand,
plus le champ de vision est étroit (zoom).

| Élément | Rôle | Valeur (dji_0032) |
|---|---|---|
| `math.hypot(width, height)` | Diagonale de l'image : √(4000² + 3000²) | 5000 px |
| `43.27` | Diagonale d'un capteur 24 × 36 mm, en mm | — |
| `focal_35mm × diagonal / 43.27` | Focale convertie en pixels | **2311 px** |

---

### Partie 3 — Le centre de l'image

```python
cx = m["width"] / 2
cy = m["height"] / 2
```

Le centre `(cx, cy)` correspond à l'**axe de visée** : un nid pile au centre est droit devant la caméra.
Ici : `(2000, 1500)`.

---

### Partie 4 — Du pixel à la direction (`pixel_to_direction`)

```python
x = (u - cx) / f
y = (v - cy) / f
return [x, y, 1.0], f
```

| Calcul | Signification | Valeur |
|---|---|---|
| `u - cx` | Écart horizontal au centre : 1754 − 2000 | −246 px |
| `v - cy` | Écart vertical au centre : 1954 − 1500 | +454 px |
| `(u - cx) / f` | Écart ramené à 1 m devant la caméra | **−0.106** → à **gauche** |
| `(v - cy) / f` | Écart ramené à 1 m devant la caméra | **+0.196** → en **bas** |

> **Note :** `m` contient les métadonnées d'**une** photo, relues dans le CSV de l'étape 1 (`metadata.csv`)
> (mêmes clés : `width`, `height`, `focal_35mm`…).

> **Lecture du vecteur `[x, y, 1]` :** « en avançant de 1 m dans l'axe de la caméra, le nid est
> décalé de 0,106 m à gauche et de 0,196 m vers le bas ». Il donne la **direction**, pas la distance.

Pour visualiser, on convertit en angles avec `math.atan` :

```python
math.degrees(math.atan(direction[0]))   # angle horizontal
math.degrees(math.atan(direction[1]))   # angle vertical
```

---

### Résultat attendu

```
focal length = 2311 px
camera direction = [-0.106, 0.196, 1.000]
the nest is -6.1° to the right of the axis and 11.1° below it
```

Soit **6° à gauche** et **11° en dessous** de l'axe de visée.

---

### Limites

| Approximation | Conséquence | Correction prévue |
|---|---|---|
| Focale déduite de l'EXIF | Pour cette caméra, la vraie focale est d'environ **2727 px** | Calibration de la caméra |
| Distorsion de l'objectif ignorée | Légère erreur sur les bords de l'image | Calibration de la caméra |

---

## Chapitre 2 — De la caméra au monde

### Pourquoi ce calcul ?

Au chapitre 1, on sait que le nid est « 6° à gauche et 11° en dessous **de l'axe de la caméra** ».
Mais où regarde la caméra ? Vers le nord ? Vers le sol ? Sans cette information, la direction ne sert à rien.

Les angles du gimbal répondent à cette question. En les appliquant, on obtient une direction
**commune à toutes les photos** (Nord, Est, Bas), ce qui permettra à l'étape 3 (`triangulation.py`) de croiser
les rayons venant de photos différentes.

---

### Les trois repères

| Repère | Axe 1 | Axe 2 | Axe 3 | Utilisé par |
|---|---|---|---|---|
| **Caméra** | x : droite de l'image | y : bas de l'image | z : devant (axe de visée) | Chapitre 1 |
| **Gimbal** | avant | droite | bas | Angles DJI |
| **Monde (NED)** | Nord | Est | Bas | Chapitres 2 et 3, étapes 2 à 4 |

> **NED** = *North, East, Down*. C'est le repère standard en aéronautique.
> Attention : l'axe vertical pointe **vers le bas**. Une valeur `bas` positive veut dire « sous le drone ».

Le passage **caméra → gimbal** est un simple réordonnancement des axes :

| Gimbal | = | Caméra |
|---|---|---|
| avant | = | z (devant) |
| droite | = | x (droite) |
| bas | = | y (bas) |

---

### Partie 1 — La matrice de rotation (`rotation`)

```python
def rotation(yaw, pitch, roll):
    y, p, r = math.radians(yaw), math.radians(pitch), math.radians(roll)
    Rz = ...   # cap
    Ry = ...   # tangage
    Rx = ...   # roulis
    return Rz @ Ry @ Rx
```

Une **matrice de rotation** est un tableau 3 × 3 qui fait tourner un vecteur.
L'orientation de la caméra est décrite par **trois rotations successives** :

| Angle | Nom DJI | Rotation autour de | Effet | Matrice |
|---|---|---|---|---|
| Cap (*yaw*) | `GimbalYawDegree` | l'axe vertical | tourne à gauche / droite (0° = nord, 90° = est) | `Rz` |
| Tangage (*pitch*) | `GimbalPitchDegree` | l'axe droite | lève / baisse (−90° = vers le sol) | `Ry` |
| Roulis (*roll*) | `GimbalRollDegree` | l'axe avant | penche sur le côté | `Rx` |

| Élément | Rôle |
|---|---|
| `math.radians(...)` | Les fonctions `cos` et `sin` travaillent en **radians**, pas en degrés. |
| `np.array([[...]])` | Crée une matrice 3 × 3 avec NumPy. |
| `Rz @ Ry @ Rx` | `@` = **produit de matrices**. Combine les trois rotations en une seule. |

> **L'ordre compte.** Faire tourner puis incliner ne donne pas le même résultat qu'incliner puis
> faire tourner. `Rz @ Ry @ Rx` est la convention aéronautique utilisée par DJI.

Forme d'une matrice de rotation autour de l'axe vertical, pour un angle θ :
```
     | cos θ   −sin θ   0 |
Rz = | sin θ    cos θ   0 |
     |   0        0     1 |
```

---

### Partie 2 — Changer de repère (`camera_to_world`)

```python
def camera_to_world(d_cam, m):
    d_gimbal = np.array([d_cam[2], d_cam[0], d_cam[1]])
    R = rotation(m["GimbalYawDegree"], m["GimbalPitchDegree"], m["GimbalRollDegree"])
    d_world = R @ d_gimbal
    return d_world / np.linalg.norm(d_world)
```

| Ligne | Rôle |
|---|---|
| `[d_cam[2], d_cam[0], d_cam[1]]` | Réordonne les axes : caméra (droite, bas, devant) → gimbal (avant, droite, bas). |
| `rotation(...)` | Construit la rotation à partir des 3 angles du gimbal lus dans le CSV. |
| `R @ d_gimbal` | Applique la rotation : la direction est maintenant en (Nord, Est, Bas). |
| `/ np.linalg.norm(...)` | Ramène le vecteur à une **longueur de 1** : seule la direction compte, pas la longueur. |

> On utilise les angles **du gimbal**, pas ceux du drone : c'est la caméra qui regarde, et sur les
> photos DJI, ses angles sont déjà exprimés par rapport au nord et à l'horizon.

---

### Partie 3 — Afficher le résultat

```python
heading = math.degrees(math.atan2(d_world[1], d_world[0]))
down = math.degrees(math.asin(d_world[2]))
```

Pour vérifier facilement, on convertit le vecteur en deux angles :

| Calcul | Signification |
|---|---|
| `atan2(est, nord)` | **Cap** vers le nid, depuis le nord (0° = nord, 90° = est, ±180° = sud). |
| `asin(bas)` | **Angle sous l'horizon** (0° = horizontal, 90° = droit vers le sol). |

---

### Résultat attendu

```
dji_0032.jpg: north = 0.051, east = 0.222, down = 0.974
   -> the nest is at heading 77° and 77° below the horizon
dji_0038.jpg: north = -0.395, east = -0.043, down = 0.918
   -> the nest is at heading -174° and 67° below the horizon
```

| Photo | Caméra (gimbal) | Direction du nid | Lecture |
|---|---|---|---|
| `dji_0032` | cap 104°, −67° | cap 77°, 77° sous l'horizon | Le nid est un peu à **gauche** de la visée (77° < 104°) et **plus bas** (77° > 67°), comme trouvé au chapitre 1 |
| `dji_0038` | cap −99°, −67° | cap −174°, 67° sous l'horizon | Les deux photos regardent le nid depuis des côtés **opposés** : idéal pour trianguler |

On a maintenant **un rayon par photo** : une demi-droite qui part du drone dans la direction du nid.
Il manque leur **point de départ** (la position du drone en mètres) : c'est le chapitre 3.

---

### Vérifications de bon sens

| Test | Angles du gimbal | Pixel | Résultat attendu | Obtenu |
|---|---|---|---|---|
| Caméra vers le sol | cap 0°, tangage −90° | centre | `[0, 0, 1]` (droit vers le bas) | `[0, 0, 1]` |
| Caméra vers le sol | cap 0°, tangage −90° | haut de l'image | vers le **nord** et le bas | `[0.707, 0, 0.707]` |
| Caméra horizontale vers l'est | cap 90°, tangage 0° | centre | `[0, 1, 0]` (est) | `[0, 1, 0]` |

> Ce genre de test simple permet de vérifier que les conventions (sens des axes, signes, ordre
> des rotations) sont correctes avant de travailler sur de vraies photos.

---

## Chapitre 3 — Du GPS aux mètres

### Pourquoi convertir en mètres ?

Les directions du chapitre 2 sont exprimées en **Nord, Est, Bas**. Pour croiser les rayons à l'étape 3,
leur point de départ (le drone) doit être exprimé **dans le même repère et dans la même unité**.

Or le GPS donne des **degrés**, et un degré n'a pas la même longueur partout :

| Coordonnée | Longueur d'un degré | Pourquoi |
|---|---|---|
| Latitude (nord–sud) | ≈ 111 km, partout | Les méridiens font tous le tour complet de la Terre |
| Longitude (est–ouest) | ≈ 111 km × cos(latitude) | Les parallèles rétrécissent vers les pôles. À 49° de latitude : ≈ 73 km |

On ne peut donc pas faire de géométrie directement en degrés : il faut passer en mètres.

---

### Le point de référence

On choisit un point qui sert d'**origine** `(0, 0, 0)` :

| Axe | Origine |
|---|---|
| Nord, Est | Position GPS de la **première photo** (`dji_0032.jpg`) |
| Bas | Le **sol du point de décollage** (car `RelativeAltitude` est mesurée depuis le décollage) |

> Le choix de l'origine n'a pas d'importance pour la suite, à condition d'utiliser **la même
> référence pour toutes les photos** d'un vol.

---

### Partie 1 — Du GPS aux mètres

```python
EARTH_RADIUS = 6378137.0

def gps_to_meters(m, ref):
    north = math.radians(m["lat"] - ref["lat"]) * EARTH_RADIUS
    east = math.radians(m["lon"] - ref["lon"]) * EARTH_RADIUS * math.cos(math.radians(ref["lat"]))
    down = -m["RelativeAltitude"]
    return np.array([north, east, down])
```

| Ligne | Rôle |
|---|---|
| `EARTH_RADIUS = 6378137.0` | Rayon de la Terre à l'équateur, en mètres (norme WGS84, celle du GPS). |
| `m["lat"] - ref["lat"]` | Écart de latitude avec la référence, en degrés. |
| `math.radians(...) * EARTH_RADIUS` | **Longueur d'arc** : un angle en radians × le rayon = une distance. Donne les mètres vers le nord. |
| `* math.cos(math.radians(ref["lat"]))` | Corrige le **rétrécissement** des parallèles avec la latitude. Donne les mètres vers l'est. |
| `-m["RelativeAltitude"]` | L'axe « Bas » pointe **vers le bas** : un drone à 32 m de haut est à **−32 m** sur cet axe. |
| `np.array([...])` | Regroupe les trois valeurs en un vecteur, pour pouvoir faire des calculs avec. |

> **Rappel :** un angle en **radians** multiplié par un rayon donne la longueur de l'arc correspondant.
> C'est la définition même du radian.

---

### Partie 2 — Des mètres au GPS

```python
def meters_to_gps(point, ref):
    north, east, down = point
    lat = ref["lat"] + math.degrees(north / EARTH_RADIUS)
    lon = ref["lon"] + math.degrees(east / (EARTH_RADIUS * math.cos(math.radians(ref["lat"]))))
    height = -down
    return lat, lon, height
```

C'est **exactement l'opération inverse** de la partie 1 :

| Partie 1 (GPS → mètres) | Partie 2 (mètres → GPS) |
|---|---|
| `radians(...)` puis `× rayon` | `÷ rayon` puis `degrees(...)` |
| `× cos(latitude)` | `÷ cos(latitude)` |
| `down = −hauteur` | `hauteur = −down` |

> Elle sert à l'**étape 3** (`triangulation.py`) : une fois la position du nid trouvée en mètres, on la convertit
> en **latitude / longitude**. C'est ce point GPS qui permettra de rendre un nid **unique**.

---

### Partie 3 — Exemple d'utilisation

```python
ref = read_photo("metadata.csv", PHOTOS[0])
for image in PHOTOS:
    m = read_photo("metadata.csv", image)
    positions[image] = gps_to_meters(m, ref)
```

| Élément | Rôle |
|---|---|
| `ref = read_photo(..., PHOTOS[0])` | Les métadonnées de la première photo servent de **référence**. |
| `positions[image] = ...` | Stocke dans un dictionnaire la position en mètres du drone au moment de chaque photo. |
| `np.linalg.norm(a - b)` | **Distance** entre les deux positions (théorème de Pythagore en 3D). |
| `meters_to_gps(...)` | **Vérification** : la conversion aller-retour doit redonner le GPS du CSV. |

---

### Résultat attendu

```
dji_0032.jpg: north =    0.0 m, east =    0.0 m, down =  -32.0 m
dji_0038.jpg: north =    8.2 m, east =   13.1 m, down =  -22.6 m
distance between the two shots: 18.1 m
check dji_0038.jpg: 49.5940934, 18.8733971, 22.6 m (CSV: 49.5940934, 18.8733971, 22.6 m)
```

| Photo | Position | Lecture |
|---|---|---|
| `dji_0032` | (0 ; 0 ; −32) | L'origine, à 32 m de haut |
| `dji_0038` | (8,2 ; 13,1 ; −22,6) | 8 m plus au nord, 13 m plus à l'est, à 22,6 m de haut |

Les deux photos ont été prises à **18 m l'une de l'autre** : c'est cet écart qui permettra
de trianguler le nid. La vérification redonne exactement le GPS d'origine.

---

### Précision de l'approximation

On traite la Terre comme **localement plate**. Comparaison avec un calcul géodésique exact :

| Méthode | Nord | Est |
|---|---|---|
| Approximation (ce code) | 8,199 m | 13,144 m |
| Calcul exact (ellipsoïde WGS84) | 8,199 m | 13,144 m |

| Distance au point de référence | Erreur de l'approximation |
|---|---|
| < 1 km | millimétrique |
| ≈ 10 km | de l'ordre du mètre |

> Pour un vol de drone (quelques centaines de mètres), l'approximation est **largement suffisante** :
> l'erreur du GPS lui-même (1 à 5 m sans RTK) est bien plus grande.
