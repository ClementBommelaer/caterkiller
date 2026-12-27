# Étape 3 — Trianguler les nids (2 photos ou plus)

> **Objectif :** pour **chaque nid** de `detections.csv`, croiser les rayons de **toutes les photos**
> où il apparaît (2 ou plus) pour trouver sa **position** en mètres et son **point GPS**.

**Fichier :** `triangulation.py` **Entrées :** `metadata.csv` + `detections.csv`
**Sortie :** `nests.csv` : position GPS, hauteur et indicateur de qualité de chaque nid (pour la cartographie)
**Dépendances :** `pip install numpy` · utilise `geometry.py`

---

## Sommaire

1. [Le principe](#le-principe)
2. [Le fichier `detections.csv`](#le-fichier-detectionscsv)
3. [Partie 1 — Les imports et réglages](#partie-1--les-imports-et-réglages)
4. [Partie 2 — `read_detections` : lire les détections](#partie-2--read_detections--lire-les-détections)
5. [Partie 3 — `build_rays` : un rayon par photo](#partie-3--build_rays--un-rayon-par-photo)
6. [Partie 4 — `triangulate` : le point le plus proche des rayons](#partie-4--triangulate--le-point-le-plus-proche-des-rayons)
7. [Partie 5 — `locate_nests` : tous les nids d'un coup](#partie-5--locate_nests--tous-les-nids-dun-coup)
8. [Partie 6 — Le programme et le fichier `nests.csv`](#partie-6--le-programme-et-le-fichier-nestscsv)
9. [Résultat attendu](#résultat-attendu)
10. [Est-ce juste ?](#est-ce-juste-)

---

## Le principe

Il n'y a qu'**un seul drone**. En vol, il prend des photos depuis des **positions différentes**.
Chaque photo où le nid apparaît donne un **rayon** : une demi-droite qui part de la **position du drone
au moment de cette photo** (`gps_to_meters`), dans la direction du nid (`camera_to_world`).
Le nid se trouve **là où les rayons se croisent**.

```
 photo 1 ●          ● photo 2          ● photo 3      (le même drone, à 3 endroits de son vol)
           \        |                /
            \       |              /
             \      |            /
              \     |          /
               ●  ←  nid  (les rayons se croisent presque)
```

> **En 3D, les rayons ne se coupent jamais exactement** : à cause des petites erreurs (GPS, angles,
> pixel), ils passent les uns à côté des autres. On cherche donc le point **le plus proche de tous
> les rayons** : c'est la méthode des **moindres carrés**.

| Nombre de photos | Ce qui se passe |
|---|---|
| 1 | Impossible : on connaît la direction, pas la distance |
| 2 | Le point au milieu des deux rayons, à l'endroit où ils sont le plus proches |
| 3 et plus | Le point qui minimise la somme des distances au carré à tous les rayons. Plus **sûr** : une mauvaise photo est compensée par les autres |

---

## Le fichier `detections.csv`

C'est le format de l'**énoncé du projet** : une ligne par nid détecté sur une photo.

```
image,u,v,nest_id
dji_0017.jpg,599,858,N3
dji_0017.jpg,1795,2384,N1
dji_0017.jpg,3345,1341,N2
dji_0018.jpg,353,2587,N1
...
```

| Colonne | Contenu | Plus tard fourni par |
|---|---|---|
| `image` | Nom de la photo | Le drone |
| `u`, `v` | Pixel du centre du nid | **YOLO** (centre du rectangle) |
| `nest_id` | Identifiant unique du nid | **Calculé automatiquement** à l'étape 2 (`assign_nest_ids.py`) |

> Le fichier fourni contient **40 détections** de **3 points réels** du tas de rondins (jeu mygla),
> vus sur 10 à 17 photos chacun. Ils jouent le rôle de nids.

---

## Partie 1 — Les imports et réglages

```python
from geometry import read_photo, pixel_to_direction, camera_to_world, gps_to_meters, meters_to_gps

DETECTIONS = "detections.csv"
REFERENCE = "dji_0032.jpg"
OUTPUT = "nests.csv"
```

| Élément | Rôle |
|---|---|
| `read_photo`, `pixel_to_direction` | `geometry.py`, chapitre 1 : métadonnées d'une photo, pixel → direction caméra |
| `camera_to_world` | `geometry.py`, chapitre 2 : direction caméra → (Nord, Est, Bas) |
| `gps_to_meters`, `meters_to_gps` | `geometry.py`, chapitre 3 : GPS ↔ mètres |
| `DETECTIONS` | Le fichier des détections à lire |
| `REFERENCE` | La photo qui sert d'**origine des mètres**, la **même pour tous les nids** : leurs positions sont ainsi comparables |
| `OUTPUT` | Le fichier où sont enregistrées les coordonnées GPS des nids |

---

## Partie 2 — `read_detections` : lire les détections

```python
def read_detections(csv_file):
    nests = {}
    with open(csv_file, newline="") as file:
        for row in csv.DictReader(file):
            nests.setdefault(row["nest_id"], {})[row["image"]] = (float(row["u"]), float(row["v"]))
    return nests
```

Le CSV est réorganisé **par nid** :

```python
{"N1": {"dji_0017.jpg": (1795, 2384), "dji_0018.jpg": (353, 2587), ...},
 "N2": {"dji_0017.jpg": (3345, 1341), ...},
 "N3": {...}}
```

| Élément | Rôle |
|---|---|
| `csv.DictReader` | Lit chaque ligne comme un dictionnaire `{colonne: valeur}`. |
| `nests.setdefault(nest_id, {})` | Renvoie le dictionnaire du nid ; le **crée vide** s'il n'existe pas encore. |
| `[row["image"]] = (u, v)` | Ajoute le pixel de cette photo pour ce nid. |

> **Une seule détection par nid et par photo :** si un nid apparaissait deux fois sur la même photo,
> la seconde remplacerait la première.

---

## Partie 3 — `build_rays` : un rayon par photo

```python
def build_rays(nest_pixels, ref, csv_file="metadata.csv"):
    images = list(nest_pixels)
    starts, directions = [], []
    for image in images:
        m = read_photo(csv_file, image)
        u, v = nest_pixels[image]
        d_cam, f = pixel_to_direction(u, v, m)
        directions.append(camera_to_world(d_cam, m))
        starts.append(gps_to_meters(m, ref))
    return images, starts, directions
```

### Les paramètres

| Paramètre | Signification |
|---|---|
| `nest_pixels` | `{photo: (u, v)}` pour **un** nid (une entrée du dictionnaire de la Partie 2) |
| `ref` | Les métadonnées de la photo de référence (origine des mètres) |
| `csv_file="metadata.csv"` | Le CSV de l'étape 1. Le `=` donne une **valeur par défaut** : on peut l'omettre. |

### Le calcul

Pour chaque photo, la boucle enchaîne les étapes précédentes :

| Étape | Appel | Résultat |
|---|---|---|
| 1 | `read_photo(csv_file, image)` | Métadonnées de la photo |
| 2 | `pixel_to_direction(u, v, m)` | Direction dans la caméra |
| 3 | `camera_to_world(d_cam, m)` | Direction (Nord, Est, Bas) → liste `directions` |
| 4 | `gps_to_meters(m, ref)` | Position du drone en mètres → liste `starts` |

### Ce qu'elle renvoie

| Valeur | Contenu |
|---|---|
| `images` | La liste des photos |
| `starts` | Le **point de départ** de chaque rayon : la position du drone **au moment de la photo**, en mètres |
| `directions` | La **direction** de chaque rayon (vers le nid, longueur 1) |

> `images[i]`, `starts[i]` et `directions[i]` décrivent la **même photo** : les listes sont dans le même ordre.

---

## Partie 4 — `triangulate` : le point le plus proche des rayons

```python
def triangulate(starts, directions):
    if len(starts) < 2:
        raise ValueError("At least 2 photos are needed to triangulate.")

    A = np.zeros((3, 3))
    b = np.zeros(3)
    for C, d in zip(starts, directions):
        P = np.eye(3) - np.outer(d, d)
        A += P
        b += P @ C
    if np.linalg.cond(A) > 1e6:
        raise ValueError("The rays are (almost) parallel: impossible to triangulate.")
    point = np.linalg.solve(A, b)
```

### Les entrées

| Variable | Signification |
|---|---|
| `C` (dans `starts`) | Point de départ d'un rayon : la position du drone au moment de la photo |
| `d` (dans `directions`) | Direction du rayon, de longueur 1 |

Un point quelconque du rayon s'écrit `C + t × d`, où `t` est la distance depuis le drone.

### Le calcul, ligne par ligne

| Ligne | Rôle |
|---|---|
| `len(starts) < 2` | Avec une seule photo, on ne peut pas trianguler : on arrête avec un message clair. |
| `np.zeros((3, 3))`, `np.zeros(3)` | Une matrice 3 × 3 et un vecteur, remplis de zéros au départ. |
| `np.outer(d, d)` | Matrice `d · dᵀ` : garde la partie d'un vecteur **le long** du rayon. |
| `P = np.eye(3) − np.outer(d, d)` | Garde au contraire la partie **perpendiculaire** au rayon : c'est elle qui mesure la distance au rayon. `np.eye(3)` est la matrice identité. |
| `A += P`, `b += P @ C` | Additionne la contribution de chaque rayon. |
| `np.linalg.cond(A) > 1e6` | Si les rayons sont presque **parallèles**, le système n'a pas de solution fiable : on arrête. |
| `np.linalg.solve(A, b)` | Résout `A · point = b` : le point **le plus proche de tous les rayons**. |

### D'où vient cette formule ?

On cherche le point `X` qui rend la plus petite possible la somme des distances au carré à tous les rayons :

```
somme sur les rayons de  ‖ P · (X − C) ‖²
```

Ce minimum est atteint quand la dérivée est nulle, ce qui donne le système `(Σ P) · X = Σ P · C`,
c'est-à-dire `A · X = b`.

### Les résidus : un indicateur de qualité

```python
for C, d in zip(starts, directions):
    v = point - C
    residuals.append(np.linalg.norm(v - (v @ d) * d))
```

| Élément | Rôle |
|---|---|
| `v = point − C` | Vecteur allant de la position du drone (à cette photo) au point trouvé. |
| `(v @ d) * d` | Partie de `v` **le long** du rayon. |
| `v − (v @ d) * d` | Partie **perpendiculaire** : sa longueur est la **distance du point au rayon**. |

> Plus les résidus sont **petits**, plus les rayons sont cohérents. Un résidu bien plus grand que
> les autres signale une **photo suspecte** (mauvais pixel, angle faux, ou un autre nid).

---

## Partie 5 — `locate_nests` : tous les nids d'un coup

```python
def locate_nests(detections_file=DETECTIONS, reference=REFERENCE, csv_file="metadata.csv"):
    ref = read_photo(csv_file, reference)
    results = {}
    for nest_id, pixels in read_detections(detections_file).items():
        images, starts, directions = build_rays(pixels, ref, csv_file)
        point, residuals = triangulate(starts, directions)
        results[nest_id] = {"point": point, "residuals": residuals,
                            "images": images, "starts": starts}
    return results, ref
```

Cette fonction **assemble tout** et sera réutilisée par l'étape 4 (`from triangulation import locate_nests`).

| Ligne | Rôle |
|---|---|
| `ref = read_photo(..., reference)` | Lit la photo de référence **une seule fois**. |
| `read_detections(...).items()` | Parcourt les nids un par un : `nest_id` et ses pixels. |
| `build_rays(...)` | Construit les rayons de ce nid. |
| `triangulate(...)` | Calcule sa position. |
| `results[nest_id] = {...}` | Range le résultat du nid dans un dictionnaire. |

| Clé du résultat | Contenu |
|---|---|
| `"point"` | Position du nid en mètres (Nord, Est, Bas) |
| `"residuals"` | Distance du point à chaque rayon |
| `"images"` | Les photos où le nid apparaît |
| `"starts"` | La position du drone au moment de chaque photo (utile à l'étape 4) |

---

## Partie 6 — Le programme et le fichier `nests.csv`

```python
if __name__ == "__main__":
    results, ref = locate_nests()

    with open(OUTPUT, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["nest_id", "latitude", "longitude", "height_m",
                         "photos", "mean_distance_to_rays_m"])

        for nest_id, r in results.items():
            point, residuals = r["point"], r["residuals"]
            lat, lon, height = meters_to_gps(point, ref)
            writer.writerow([nest_id, round(lat, 7), round(lon, 7), round(height, 1),
                             len(r["images"]), round(float(residuals.mean()), 2)])
```

| Élément | Rôle |
|---|---|
| `if __name__ == "__main__":` | Ne s'exécute que si on lance `python triangulation.py`, **pas** quand l'étape 4 importe ses fonctions. |
| `results, ref = locate_nests()` | Calcule tous les nids. Sans argument, utilise les valeurs par défaut (`DETECTIONS`, `REFERENCE`). |
| `open(OUTPUT, "w", newline="")` | Crée `nests.csv`, ou l'**écrase** s'il existe déjà : il contient toujours les résultats du dernier calcul. |
| `writer.writerow([...])` | Écrit l'en-tête, puis **une ligne par nid**. |
| `meters_to_gps(point, ref)` | Convertit la position en **latitude / longitude** (`geometry.py`, chapitre 3). |
| `round(lat, 7)` | 7 décimales de degré ≈ **1 cm** : largement assez précis. |
| `residuals.mean()` | Distance moyenne aux rayons : un **indicateur de qualité** du nid. |
| `residuals.argmax()` | (affichage) La photo dont le rayon est **le plus éloigné** du point. |

### Le fichier `nests.csv`

| Colonne | Contenu |
|---|---|
| `nest_id` | Identifiant du nid |
| `latitude`, `longitude` | **Coordonnées GPS** du nid, en degrés décimaux |
| `height_m` | Hauteur du nid au-dessus du point de décollage, en mètres |
| `photos` | Nombre de photos utilisées pour le calculer |
| `mean_distance_to_rays_m` | Qualité : plus c'est petit, plus le résultat est fiable |

### Cartographier les nids

Un CSV avec des colonnes `latitude` et `longitude` s'importe directement dans la plupart des outils de carte :

| Outil | Comment |
|---|---|
| **Google My Maps** | Créer une carte → *Importer* → choisir `nests.csv` → indiquer les colonnes latitude / longitude |
| **uMap** (OpenStreetMap) | *Importer des données* → format CSV |
| **QGIS** | *Couche* → *Ajouter une couche de texte délimité* |

> **Attention :** la précision dépend du GPS du drone (1 à 5 m sans RTK) et des erreurs vues plus bas.

---

## Résultat attendu

```
N3: 10 photos | north = -3.0 m, east = 7.1 m, height = 7.8 m | GPS 49.5939931, 18.8733136
     distance to the rays: mean 2.72 m, max 6.24 m (dji_0032.jpg)
N1: 17 photos | north = 2.9 m, east = 8.9 m, height = 5.4 m | GPS 49.5940456, 18.8733386
     distance to the rays: mean 2.74 m, max 5.23 m (dji_0036.jpg)
N2: 12 photos | north = 5.0 m, east = 3.3 m, height = 4.8 m | GPS 49.5940644, 18.8732609
     distance to the rays: mean 1.70 m, max 3.67 m (dji_0034.jpg)

Saved to nests.csv
```

Contenu de `nests.csv` :

```
nest_id,latitude,longitude,height_m,photos,mean_distance_to_rays_m
N3,49.5939931,18.8733136,7.8,10,2.72
N1,49.5940456,18.8733386,5.4,17,2.74
N2,49.5940644,18.8732609,4.8,12,1.7
```

> **Vérification avec 2 photos :** avec seulement `dji_0032` et `dji_0038`, la fonction donne
> Nord 0,3 m, Est 9,7 m, hauteur 0,6 m : exactement le résultat de l'ancienne version à 2 photos.

---

## Est-ce juste ?

Comparaison avec les positions de référence (reconstruction PyCOLMAP) :

| Nid | Photos | Erreur, 2 photos (médiane des paires) | Erreur, 2 photos (**pire** paire) | Erreur, toutes les photos |
|---|---|---|---|---|
| N1 | 17 | 4,8 m | 17,9 m | **4,2 m** |
| N2 | 12 | 3,7 m | 18,9 m | **3,1 m** |
| N3 | 10 | 6,6 m | 27,1 m | **6,9 m** |

### Ce qu'on apprend

1. **Le vrai gain : la sécurité.** Avec deux photos, une paire mal choisie peut donner plus de 20 m
   d'erreur. Avec toutes les photos, ce risque disparaît.
2. **La précision s'améliore peu.** Les nids sortent tous **3 à 6 m trop haut** : c'est une
   **erreur systématique**, toujours dans le même sens.
3. **Une erreur systématique ne se compense pas** en ajoutant des photos : chaque rayon est faussé
   de la même façon. Seules les erreurs **aléatoires** se compensent.

### D'où viennent les erreurs systématiques ?

| Cause | Test réalisé | Effet |
|---|---|---|
| **Focale EXIF fausse** (2311 px au lieu de 2727) | Refaire le calcul avec 2727 px | N1 : 4,2 m → **1,9 m** ; N2 : 3,1 m → **2,2 m** |
| **Angles du drone biaisés** (cap faux d'environ 10°, tangage d'environ 4°) | — | Explique le reste du biais en hauteur |

| Correction | Corrige |
|---|---|
| **Calibration au damier** (`calibration.py`) | La focale et la distorsion |
| **Recalage PyCOLMAP** | Les angles : erreur ramenée à environ 0,1 m lors d'un test précédent |

> **À retenir :** plus de photos rend le résultat **plus sûr**, mais pas forcément **plus précis**.
> Pour la précision, il faut corriger les **causes systématiques**.
