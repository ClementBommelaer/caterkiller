# Étape 2 — Calculer l'identifiant des nids automatiquement

> **Objectif :** à partir des détections **sans identifiant** (ce que fournira YOLO), trouver
> **combien il y a de nids** et **quelles détections correspondent au même nid**, puis remplir
> la colonne `nest_id`.

**Fichier :** `assign_nest_ids.py` **Entrées :** `metadata.csv` + `yolo_detections.csv` (`image,u,v`)
**Sorties :** `detections.csv` (`image,u,v,nest_id`) + `unassigned_detections.csv`
**Dépendances :** `pip install numpy` · utilise `geometry.py`

---

## Sommaire

1. [Où se place cette étape](#où-se-place-cette-étape)
2. [Le principe](#le-principe)
3. [Partie 1 — Les réglages](#partie-1--les-réglages)
4. [Partie 2 — Lire les détections et construire les rayons](#partie-2--lire-les-détections-et-construire-les-rayons)
5. [Partie 3 — `tolerance` : à quel point un rayon peut rater le nid](#partie-3--tolerance--à-quel-point-un-rayon-peut-rater-le-nid)
6. [Partie 4 — `crossing` : deux rayons se croisent-ils ?](#partie-4--crossing--deux-rayons-se-croisent-ils-)
7. [Partie 5 — `supporters` : quelles détections visent ce point ?](#partie-5--supporters--quelles-détections-visent-ce-point-)
8. [Partie 6 — `assign_nest_ids` : former les nids un par un](#partie-6--assign_nest_ids--former-les-nids-un-par-un)
9. [Partie 7 — Le programme](#partie-7--le-programme)
10. [Résultat attendu](#résultat-attendu)
11. [Le réglage de la tolérance](#le-réglage-de-la-tolérance)

---

## Où se place cette étape

```
YOLO ─► yolo_detections.csv ─► étape 2 (assign_nest_ids.py) ─► detections.csv ─► étape 3 ─► étape 4
         image,u,v                                               image,u,v,nest_id
```

| Fichier | Rôle |
|---|---|
| `yolo_detections.csv` | Ce que YOLO produira : **où** il voit un nid sur chaque photo, sans identifiant. Le fichier fourni est le fichier de test, **sans** sa colonne `nest_id`. |
| `detections.csv` | Le même tableau, avec `nest_id` **calculé**. C'est le fichier que lit `triangulation.py`. |
| `unassigned_detections.csv` | Les détections rattachées à aucun nid (vues sur trop peu de photos, ou fausses alertes). |

> **Attention :** l'étape 2 **écrase** `detections.csv`. Si tu veux garder le fichier de test
> d'origine (avec les identifiants donnés à la main), renomme-le avant, par exemple
> `detections_reference.csv`.

> **Ordre d'exécution :** étape 1 → **étape 2** → étape 3 → étape 4.

---

## Le principe

Chaque détection donne un **rayon**, grâce aux fonctions de `geometry.py`.

| Deux détections… | Leurs rayons… |
|---|---|
| du **même nid** | **se croisent** (presque) au même endroit |
| de **deux nids différents** | passent **loin** l'un de l'autre |

L'algorithme forme les nids **un par un** :

1. Il essaie **chaque paire** de détections venant de deux photos différentes, et calcule où leurs rayons se croisent.
2. Pour chaque croisement, il compte **combien de photos** ont un rayon qui passe tout près : c'est le **soutien** de ce point.
3. Le croisement le plus soutenu devient un **nid** : ses détections reçoivent un identifiant (`N1`), puis sont **retirées**.
4. On recommence avec les détections restantes (`N2`, `N3`…), jusqu'à ce qu'aucun point ne soit vu sur assez de photos.

> **Pourquoi chercher le point le plus soutenu ?** Deux rayons de nids différents peuvent se croiser
> **par hasard**. Mais il est très improbable que **beaucoup** de rayons se croisent au même endroit
> par hasard : un point vu sur 15 photos est presque sûrement un vrai nid.

---

## Partie 1 — Les réglages

```python
INPUT = "yolo_detections.csv"
OUTPUT = "detections.csv"
UNASSIGNED = "unassigned_detections.csv"
REFERENCE = "dji_0032.jpg"

ANGLE_TOLERANCE_DEG = 10.0
DISTANCE_TOLERANCE_M = 1.0
MIN_ANGLE_DEG = 3.0
MIN_PHOTOS = 3
```

| Réglage | Rôle | Valeur |
|---|---|---|
| `INPUT` / `OUTPUT` / `UNASSIGNED` | Fichiers d'entrée et de sortie | — |
| `REFERENCE` | Photo servant d'origine des mètres | `dji_0032.jpg` |
| `ANGLE_TOLERANCE_DEG` | Écart d'angle admis entre un rayon et le nid, vu depuis le drone | 10° |
| `DISTANCE_TOLERANCE_M` | Marge fixe en plus (erreur GPS entre deux photos) | 1 m |
| `MIN_ANGLE_DEG` | Angle minimal entre deux rayons pour les croiser (sinon presque parallèles) | 3° |
| `MIN_PHOTOS` | Nombre minimal de photos pour accepter un nid | 3 |

> **Pourquoi 10° ?** Sur les photos mygla, le cap du drone est faux de **10 à 20°**. Une tolérance plus
> petite coupe un même nid en plusieurs morceaux (voir [Le réglage de la tolérance](#le-réglage-de-la-tolérance)).

---

## Partie 2 — Lire les détections et construire les rayons

```python
def read_raw_detections(csv_file):
    with open(csv_file, newline="") as file:
        return [{"image": r["image"], "u": float(r["u"]), "v": float(r["v"])}
                for r in csv.DictReader(file)]


def add_rays(detections, ref, csv_file="metadata.csv"):
    for det in detections:
        m = read_photo(csv_file, det["image"])
        d_cam, f = pixel_to_direction(det["u"], det["v"], m)
        det["direction"] = camera_to_world(d_cam, m)
        det["start"] = gps_to_meters(m, ref)
```

| Élément | Rôle |
|---|---|
| `read_raw_detections` | Lit le CSV : une **liste** de détections, chacune un dictionnaire `{"image", "u", "v"}`. |
| `[... for r in ...]` | **Liste en compréhension** : construit la liste en une ligne. |
| `add_rays` | Ajoute à chaque détection son rayon, avec les fonctions de `geometry.py`. |
| `det["direction"]` | Direction du rayon (Nord, Est, Bas), longueur 1. |
| `det["start"]` | Point de départ : la position du drone, en mètres. |

> `add_rays` **modifie** les dictionnaires de la liste : elle ne renvoie rien, mais après l'appel,
> chaque détection a ses clés `"direction"` et `"start"`.

---

## Partie 3 — `tolerance` : à quel point un rayon peut rater le nid

```python
def tolerance(distance):
    return DISTANCE_TOLERANCE_M + distance * math.tan(math.radians(ANGLE_TOLERANCE_DEG))
```

Une erreur d'**angle** fait rater le nid d'autant plus que le nid est **loin** :

| Distance du nid | Tolérance (10° + 1 m) |
|---|---|
| 10 m | 1 + 10 × tan(10°) ≈ **2,8 m** |
| 30 m | 1 + 30 × tan(10°) ≈ **6,3 m** |

> `distance × tan(angle)` = l'écart latéral produit par un angle à une distance donnée
> (trigonométrie du triangle rectangle).

---

## Partie 4 — `crossing` : deux rayons se croisent-ils ?

```python
def crossing(a, b):
    C1, d1, C2, d2 = a["start"], a["direction"], b["start"], b["direction"]
    cos_angle = d1 @ d2
    if cos_angle > math.cos(math.radians(MIN_ANGLE_DEG)):
        return None
    w = C1 - C2
    den = 1 - cos_angle ** 2
    t1 = (cos_angle * (d2 @ w) - (d1 @ w)) / den
    t2 = ((d2 @ w) - cos_angle * (d1 @ w)) / den
    if t1 <= 0 or t2 <= 0:
        return None
    P1, P2 = C1 + t1 * d1, C2 + t2 * d2
    if np.linalg.norm(P1 - P2) > tolerance((t1 + t2) / 2):
        return None
    return (P1 + P2) / 2
```

C'est le calcul de la triangulation à **2 rayons** : on cherche les deux points les plus proches,
un sur chaque rayon (`P1` et `P2`). La fonction renvoie leur **milieu**, ou `None` (« rien ») dans trois cas :

| Test | Signification | Pourquoi on refuse |
|---|---|---|
| `cos_angle > cos(3°)` | Les rayons font moins de 3° entre eux | **Presque parallèles** : le croisement serait très imprécis |
| `t1 <= 0 or t2 <= 0` | Le croisement est **derrière** une caméra | Impossible : la caméra ne voit pas derrière elle |
| `norm(P1 − P2) > tolerance(...)` | Les rayons **se ratent** trop | Probablement **deux nids différents** |

| Élément | Rôle |
|---|---|
| `d1 @ d2` | Produit scalaire = **cosinus** de l'angle entre les rayons (car les directions ont une longueur de 1). |
| `t1`, `t2` | Distances le long de chaque rayon jusqu'aux points les plus proches. |
| `(t1 + t2) / 2` | Distance moyenne, utilisée pour calculer la tolérance. |

---

## Partie 5 — `supporters` : quelles détections visent ce point ?

```python
def supporters(point, detections, free):
    best = {}
    for i in free:
        det = detections[i]
        v = point - det["start"]
        t = v @ det["direction"]
        if t <= 0:
            continue
        gap = np.linalg.norm(v - t * det["direction"])
        if gap <= tolerance(t):
            score = gap / t
            if det["image"] not in best or score < best[det["image"]][1]:
                best[det["image"]] = (i, score)
    return [i for i, _ in best.values()]
```

Pour un point donné, on cherche toutes les détections **encore libres** dont le rayon passe assez près.

| Élément | Rôle |
|---|---|
| `free` | Les numéros des détections **pas encore rattachées** à un nid. |
| `v = point − start` | Vecteur du drone vers le point. |
| `t = v @ direction` | Distance du point **le long** du rayon. Si `t ≤ 0`, le point est derrière la caméra : on passe (`continue`). |
| `gap` | Distance **perpendiculaire** entre le point et le rayon. |
| `gap <= tolerance(t)` | Le rayon passe assez près : cette détection **soutient** le point. |
| `score = gap / t` | Écart **angulaire** : sert à choisir la meilleure détection d'une même photo. |
| `best[image] = (i, score)` | **Une seule détection par photo** : un nid n'apparaît qu'une fois sur une photo. Si deux détections d'une même photo conviennent, on garde la plus proche. |

> Le **nombre de soutiens** = le nombre de **photos différentes** qui voient un nid à cet endroit.

---

## Partie 6 — `assign_nest_ids` : former les nids un par un

```python
def assign_nest_ids(detections):
    free = set(range(len(detections)))
    ids = {}
    number = 1
    while True:
        best_group = []
        for i in free:
            for j in free:
                if i < j and detections[i]["image"] != detections[j]["image"]:
                    point = crossing(detections[i], detections[j])
                    if point is not None:
                        group = supporters(point, detections, free)
                        if len(group) > len(best_group):
                            best_group = group
        if len(best_group) < MIN_PHOTOS:
            break
        nest_id = f"N{number}"
        for i in best_group:
            ids[i] = nest_id
        free -= set(best_group)
        number += 1
    return ids
```

| Élément | Rôle |
|---|---|
| `free = set(range(len(...)))` | Au départ, **toutes** les détections sont libres (un **ensemble** de numéros 0, 1, 2…). |
| `ids = {}` | Le résultat : `{numéro de détection: nest_id}`. |
| `while True:` | Boucle **sans fin**… jusqu'au `break`. Chaque tour forme **un nid**. |
| `for i … for j …` | Toutes les **paires** de détections libres. |
| `i < j` | Chaque paire une seule fois (pas `(i, j)` **et** `(j, i)`). |
| `image différente` | Deux détections d'une même photo ne peuvent pas être le même nid. |
| `crossing(...)` | Où les deux rayons se croisent (ou `None`). |
| `supporters(...)` | Combien de photos visent ce croisement. |
| `best_group` | Le groupe le **plus soutenu** trouvé pendant ce tour. |
| `len(best_group) < MIN_PHOTOS` → `break` | Plus aucun point vu sur assez de photos : **fin**. |
| `f"N{number}"` | Construit le nom du nid : `N1`, `N2`… |
| `free -= set(best_group)` | Retire ces détections des libres : elles ne peuvent plus servir à un autre nid. |

---

## Partie 7 — Le programme

```python
detections = read_raw_detections(INPUT)
ref = read_photo("metadata.csv", REFERENCE)
add_rays(detections, ref)
ids = assign_nest_ids(detections)

with open(OUTPUT, "w", newline="") as out, open(UNASSIGNED, "w", newline="") as rest:
    ...
    for i, det in enumerate(detections):
        row = [det["image"], det["u"], det["v"]]
        (w_out.writerow(row + [ids[i]]) if i in ids else w_rest.writerow(row))
```

| Élément | Rôle |
|---|---|
| `with open(...) as out, open(...) as rest` | Ouvre **deux fichiers** en même temps. |
| `enumerate(detections)` | Parcourt les détections **avec leur numéro** `i`. |
| `i in ids` | Cette détection a-t-elle reçu un identifiant ? |
| `row + [ids[i]]` | Ajoute la colonne `nest_id` à la ligne → `detections.csv`. |
| sinon | La ligne va dans `unassigned_detections.csv`. |

---

## Résultat attendu

```
40 detections -> 3 nests
   N1: 19 photos
   N2: 12 photos
   N3: 6 photos
3 detections not assigned (see unassigned_detections.csv)
Saved to detections.csv
```

Comparaison avec les identifiants donnés **à la main** dans le fichier de test :

| Nid de référence | Détections | Bien regroupées | Rattachées au mauvais nid | Non rattachées |
|---|---|---|---|---|
| N1 | 17 | **16** | 0 | 1 |
| N2 | 12 | **12** | 0 | 0 |
| N3 | 11 | **6** | 3 (mises avec N1) | 2 |
| **Total** | **40** | **34 (85 %)** | **3** | **3** |

- Le programme trouve **le bon nombre de nids** (3), sans qu'on le lui dise.
- N1 et N2 sont **parfaitement** reconnus.
- N3 est le plus difficile : il est vu sur moins de photos, et ses rayons sont les plus faussés.

Ensuite, `python3 triangulation.py` calcule les positions à partir de ce `detections.csv`, comme avant.

---

## Le réglage de la tolérance

Résultats sur les données de test selon `ANGLE_TOLERANCE_DEG` :

| Tolérance | Nids trouvés | Rattachées au mauvais nid | Non rattachées |
|---|---|---|---|
| 4° | 5 (des nids **coupés en deux**) | 5 | 4 |
| 6° | 3 | 3 | 6 |
| **10°** | **3** | **3** | **3** |
| 12° | 3 | 3 | 2 |

| Tolérance trop **petite** | Tolérance trop **grande** |
|---|---|
| Un même nid est **coupé** en plusieurs nids | Deux nids **proches** sont **fusionnés** |

> **La bonne tolérance dépend de la précision des angles.** Ici, il faut 10° parce que le cap du drone
> est faux de 10 à 20°. Avec des angles corrigés (calibration, recalage PyCOLMAP), on pourra
> descendre à **2 ou 3°**, et alors séparer des nids à **2 ou 3 m** l'un de l'autre.
> Lors d'un test précédent avec le recalage PyCOLMAP, **aucune** détection n'était mal regroupée.
