# Protocole AndroidRelay ↔ PCReceiver (v1)

Ce document est identique dans les deux dépôts (`AndroidRelay/docs/PROTOCOL.md` et
`PCReceiver/docs/PROTOCOL.md`). Toute évolution du protocole doit être faite des deux côtés.

## Vue d'ensemble

```
Mavic 2 Zoom ──OcuSync 2.0──> Radiocommande ──USB──> AndroidRelay (Galaxy Z Fold)
                                                       │  serveur TCP :5600  vidéo H.264
                                                       │  serveur TCP :5601  télémétrie NDJSON
                                                       ▼
                                   Point d'accès Wi-Fi du téléphone
                                                       ▼
                                                PCReceiver (client)
```

* Le **téléphone est serveur**, le **PC est client**. Le téléphone étant la passerelle de son propre
  point d'accès, son adresse est stable et le PC peut la retrouver seul (passerelle par défaut).
* Deux connexions TCP indépendantes : une coupure de l'une n'affecte pas l'autre.
* TCP garantit l'ordre et l'intégrité des octets : aucune image n'est altérée entre le téléphone et le PC.
* Un seul client par flux. Un nouveau client remplace le précédent.
* Les deux côtés se reconnectent automatiquement.

## Horodatage

`ts_ns` = horloge du téléphone, en **nanosecondes depuis l'époque Unix**, calculée ainsi :

```
ts_ns = heure_murale_au_démarrage_de_l'app + (elapsedRealtimeNanos() - elapsedRealtimeNanos_au_démarrage)
```

Elle est donc **monotone** pendant toute l'exécution de l'application (pas de saut si Android recale
l'heure) et comparable entre vidéo et télémétrie, puisque les deux flux utilisent la même horloge.

* Pour la vidéo, `ts_ns` est pris à la **réception du paquet par le SDK DJI** sur le téléphone. La
  latence capteur → téléphone (≈ 120 à 130 ms selon DJI) n'est pas incluse et peut être retranchée
  si besoin.
* Pour la télémétrie, `ts_ns` est pris dans le callback DJI correspondant.
* Le PC ajoute `pc_recv_ns` (son horloge, à la réception) pour mesurer la latence réseau et dater
  les sessions.

## Flux vidéo (port 5600 par défaut)

Suite de paquets. Chaque paquet = en-tête fixe de **32 octets big-endian** + charge utile.

| Offset | Taille | Type   | Champ         | Description |
|-------:|-------:|--------|---------------|-------------|
| 0      | 4      | ASCII  | `magic`       | `DSV1` (0x44 0x53 0x56 0x31) |
| 4      | 2      | uint16 | `version`     | `1` |
| 6      | 2      | uint16 | `flags`       | bit 0 = `DISCONTINUITY` |
| 8      | 8      | uint64 | `seq`         | numéro du paquet SDK (+1 à chaque paquet reçu du SDK, envoyé ou non) |
| 16     | 8      | int64  | `ts_ns`       | horodatage téléphone (voir ci-dessus) |
| 24     | 4      | uint32 | `payload_len` | taille de la charge utile en octets |
| 28     | 4      | uint32 | `reserved`    | `0` |
| 32     | n      | octets | `payload`     | H.264 Annex B livré par `VideoFeeder` (voir « Source vidéo et SPS/PPS ») |

Vecteur de test (identique dans `VideoProtocolTest.kt` et `test_protocol.py`) :
`seq=1, ts_ns=2, flags=1, payload=AA` →
`44535631 0001 0001 0000000000000001 0000000000000002 00000001 00000000 aa`

### Source vidéo et SPS/PPS

La vidéo vient du flux original du drone (`direct`) ou, si le SDK DJI ne le livre pas (Mavic 2), du
flux que le SDK réencode sur le téléphone (`transcoded`). La source est donnée par `video_source`.

Le téléphone transmet ce flux sans le modifier, à une exception près : quand le PC doit se
synchroniser et que la prochaine image clé n'est pas précédée de SPS/PPS, il insère juste avant elle
les derniers SPS/PPS émis par l'encodeur. Sans cela, un PC connecté en cours de route ne pourrait
rien décoder.

### Discontinuités

Le bit `DISCONTINUITY` est mis par le téléphone sur le premier paquet envoyé :

* après la connexion d'un PC ;
* après que des paquets ont été abandonnés parce que le réseau ne suivait pas (file d'attente
  de 16 Mo pleine, environ 10 s de vidéo).

Le récepteur traite aussi comme une discontinuité tout saut de `seq`. Après une discontinuité, il
n'écrit plus rien jusqu'au prochain **SPS** (NAL type 7), qui précède toujours une image clé IDR.
Ainsi le fichier enregistré ne contient jamais de fragment d'image recollé à un autre.

## Flux télémétrie (port 5601 par défaut)

UTF-8, **un objet JSON par ligne** (`\n`). Le champ `t` donne le type. Les valeurs absentes ou
invalides (pas de fix GPS, capteur inactif) valent `null`.

### `hello` (premier message de chaque connexion)

```json
{"t":"hello","schema":1,"app_version":"0.1.0","sdk_version":"4.18","product":"Mavic 2 Zoom",
 "device":"samsung SM-F9xx Android 16","video_source":"transcoded","clock_base_ns":1766448000000000000,"ts_ns":1766448123456789012}
```

### `flight` (callback `FlightControllerState`, ~10 Hz)

| Champ | Unité | Source DJI |
|-------|-------|-----------|
| `seq`, `ts_ns` | – , ns | compteur, horloge |
| `lat`, `lon` | degrés WGS84 | `aircraftLocation` |
| `alt_rel_m` | m au-dessus du point de décollage | `aircraftLocation.altitude` |
| `takeoff_alt_m` | m (altitude barométrique du décollage) | `takeoffLocationAltitude` |
| `pitch_deg`, `roll_deg`, `yaw_deg` | degrés | `attitude` |
| `vx_ms`, `vy_ms`, `vz_ms` | m/s, repère NED (nord, est, **bas**) | `velocityX/Y/Z` |
| `heading_deg` | degrés (boussole) | `compass.heading` |
| `sat_count` | – | `satelliteCount` |
| `gps_level` | `LEVEL_0`…`LEVEL_5`, `NONE` | `GPSSignalLevel` |
| `flight_mode` | texte (`P-GPS`…) | `flightModeString` |
| `is_flying`, `motors_on` | booléen | |
| `flight_time_s` | s | `flightTimeInSeconds` |
| `ultrasonic_m` | m (`null` si capteur inactif) | `ultrasonicHeightInMeters` |
| `home_lat`, `home_lon` | degrés | `homeLocation` |

### `gimbal` (callback `GimbalState`, ~10 Hz)

| Champ | Unité |
|-------|-------|
| `seq`, `ts_ns` | |
| `pitch_deg`, `roll_deg`, `yaw_deg` | degrés (`attitudeInDegrees`, yaw absolu) |
| `yaw_rel_aircraft_deg` | degrés, yaw de la nacelle par rapport au nez du drone |
| `mode` | `YAW_FOLLOW`, `FPV`, `FREE` |

### `camera` (instantané à 5 Hz par défaut, réglable 1 à 20 Hz)

| Champ | Unité / valeurs |
|-------|-----------------|
| `seq`, `ts_ns` | |
| `focal_length_mm` | focale du zoom hybride en mm (= `hybrid_focal_raw` / 10) |
| `hybrid_focal_raw` | valeur brute de `CameraKey.HYBRID_ZOOM_FOCAL_LENGTH` (unité SDK : 0,1 mm) |
| `is_recording`, `recording_time_s` | enregistrement sur la carte SD du drone |
| `camera_mode` | `SHOOT_PHOTO`, `RECORD_VIDEO`… |
| `iso` | entier |
| `shutter_speed`, `aperture`, `exposure_compensation` | noms d'énumérations DJI (`SHUTTER_SPEED_1_500`, `F_2_8`, `N_0_3`…) |

Les valeurs caméra sont « échantillonnées-bloquées » : chaque ligne reprend la dernière valeur
connue de chaque champ.

### `event`

```json
{"t":"event","ts_ns":1766448123456789012,"event":"product_connected","detail":"Mavic 2 Zoom"}
```

Événements émis : `product_connected`, `product_disconnected`, `video_source`. Le PC les recopie dans `events.csv`.

## Évolutions

* Ajout d'un champ : le PC ignore les champs inconnus (et le signale une fois dans `events.csv`),
  il faut ensuite l'ajouter au schéma CSV (`csv_sink.py`).
* Changement incompatible : incrémenter `version` (vidéo) ou `schema` (télémétrie) des deux côtés.
