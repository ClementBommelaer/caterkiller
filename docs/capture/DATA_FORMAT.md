# Format des données enregistrées

Tous les CSV sont en **UTF-8**, séparateur **virgule**, fins de ligne `\n`, avec un en-tête.
Booléens = `0`/`1`, valeur absente = cellule vide (`NaN` dans Pandas), flottants en précision
complète. Ils se lisent directement avec `pandas.read_csv`.

Pourquoi le CSV : écrit en ajout ligne par ligne, il reste exploitable même si le PC s'arrête
brutalement (au plus ~1 s de données perdue), il est lisible par tous les outils, et sa taille est
modeste (~1 Mo par minute pour les trois flux de télémétrie). Pour l'analyse, convertir une session
en Parquet prend une ligne : `pd.read_csv(...).to_parquet(...)`.

## Horodatages

| Colonne | Horloge | Usage |
|---------|---------|-------|
| `ts_ns` | téléphone, ns depuis l'époque Unix, monotone | **référence commune** vidéo ↔ télémétrie |
| `pc_recv_ns` | PC, ns depuis l'époque Unix, à la réception | latence réseau, datation de la session |

* Convertir en date : `pd.to_datetime(df.ts_ns, unit="ns", utc=True)`.
* Temps relatif en secondes : `(df.ts_ns - df.ts_ns.iloc[0]) / 1e9`.
* Pour les images, `ts_ns` est l'instant de réception par le téléphone du paquet qui contenait le
  début de l'image. La latence capteur → téléphone (~120 à 130 ms) est à peu près constante. Deux
  images arrivées dans le même paquet SDK partagent le même `ts_ns` (rare).

## Origine de la vidéo

Le champ `phone_hello[].video_source` de `session.json` et l'événement `video_source` de
`events.csv` indiquent d'où vient le flux :

| Valeur | Signification |
|--------|---------------|
| `direct` | flux original du drone, jamais réencodé |
| `transcoded` | flux décodé puis **réencodé sur le téléphone par le SDK DJI** (débit demandé : 20 Mbit/s, le maximum) |

Avec le **Mavic 2**, le SDK DJI ne livre pas le flux original aux applications : la source est
`transcoded`. Conséquences :

* l'image a subi une compression supplémentaire, et éventuellement la correction de distorsion de
  l'objectif faite par le SDK. À partir du téléphone, plus rien n'est modifié ;
* `ts_ns` est pris après ce réencodage : il est un peu plus tardif que l'image réelle, d'un délai
  à mesurer ;
* pour des images de qualité d'origine, lancez aussi l'enregistrement sur la **carte SD du drone**
  et recalez cette vidéo sur la télémétrie.

## `video_frames.csv` (une ligne par image)

| Colonne | Description |
|---------|-------------|
| `frame_idx` | numéro de l'image dans la session (continu même après une coupure) |
| `ts_ns`, `pc_recv_ns` | voir ci-dessus |
| `byte_offset`, `size` | position et taille de l'image dans `video.h264` |
| `keyframe` | 1 si image clé (IDR) |
| `nal_types` | types des unités NAL de l'image (7 = SPS, 8 = PPS, 5 = IDR, 1 = image P, 6 = SEI, 9 = AUD) |
| `segment` | incrémenté après chaque coupure / resynchronisation |

Extraire l'image *n* brute, sans décoder tout le fichier :

```python
row = frames.iloc[n]
with open(f"{s}/video.h264", "rb") as fh:
    fh.seek(row.byte_offset)
    data = fh.read(row["size"])
```

Décoder des images avec leur horodatage (PyAV) :

```python
import av
with av.open(f"{s}/video.mkv") as c:          # ou video.h264 avec format="h264"
    for i, frame in enumerate(c.decode(video=0)):
        img = frame.to_ndarray(format="rgb24")
        # img correspond à la ligne i de video_frames (à partir de la première image clé)
```

Remarque : le MKV/MP4 commence à la **première image clé**. Si `video_frames.csv` commence par
des images non clés (cas rare après une resynchronisation), décalez l'index en conséquence :
`first_key = frames.index[frames.keyframe == 1][0]`.

## `video_chunks.csv` (une ligne par paquet reçu)

| Colonne | Description |
|---------|-------------|
| `seq` | numéro de paquet du téléphone (un saut = paquets non transmis) |
| `ts_ns`, `pc_recv_ns` | horodatages |
| `flags` | 1 = discontinuité signalée par le téléphone |
| `payload_size` | taille reçue |
| `byte_offset`, `written_bytes` | position et nombre d'octets écrits (vide / 0 si le paquet précédait la resynchronisation) |

## `flight.csv`, `gimbal.csv`, `camera.csv`

Les colonnes et unités sont décrites dans [`PROTOCOL.md`](PROTOCOL.md) (section télémétrie), plus
`pc_recv_ns`. Rappels :

* vitesses dans le repère **NED** : `vx_ms` vers le nord, `vy_ms` vers l'est, `vz_ms` vers le **bas** ;
* `alt_rel_m` : hauteur au-dessus du point de décollage (baromètre) ;
* `lat`/`lon` vides tant que le GPS n'a pas de position ;
* `focal_length_mm` : focale du zoom hybride (la valeur brute du SDK est conservée dans
  `hybrid_focal_raw`).

## Aligner la télémétrie sur les images

```python
import pandas as pd

s = r"C:\DroneSureData\recordings\20261223_143000"
frames = pd.read_csv(f"{s}/video_frames.csv")
flight = pd.read_csv(f"{s}/flight.csv")
gimbal = pd.read_csv(f"{s}/gimbal.csv")
camera = pd.read_csv(f"{s}/camera.csv")

def nearest(left, right, cols, suffix):
    r = right[["ts_ns", *cols]].rename(columns={c: f"{c}_{suffix}" for c in cols})
    return pd.merge_asof(left.sort_values("ts_ns"), r.sort_values("ts_ns"), on="ts_ns",
                         direction="nearest", tolerance=200_000_000)  # 200 ms max

per_frame = nearest(frames, flight, ["lat", "lon", "alt_rel_m", "yaw_deg", "pitch_deg", "roll_deg"], "ac")
per_frame = nearest(per_frame, gimbal, ["pitch_deg", "yaw_deg", "roll_deg"], "gimbal")
per_frame = nearest(per_frame, camera, ["focal_length_mm"], "cam")
per_frame.to_parquet(f"{s}/per_frame.parquet")   # nécessite pyarrow
```

Pour une interpolation linéaire plutôt que la valeur la plus proche :

```python
import numpy as np
per_frame["gimbal_pitch_interp"] = np.interp(frames.ts_ns, gimbal.ts_ns, gimbal.pitch_deg)
```

## `events.csv`

| Colonne | Description |
|---------|-------------|
| `pc_ns` | horloge PC |
| `source` | `receiver`, `video`, `telemetry`, `phone` |
| `event` | `connected`, `disconnected`, `video_discontinuity`, `video_resync`, `hello`, `product_connected`… |
| `detail` | texte libre |

## `session.json`

Métadonnées : version du récepteur, configuration utilisée, adresse du téléphone, message(s)
`hello` du téléphone (version de l'application, modèle du drone, téléphone, `clock_base_ns`),
statistiques de fin de session et rappel des unités.
