# Data structures at each step

Clock for the live path: `ts_ns`, phone time in nanoseconds since the Unix epoch. It is the join key between video and telemetry. See [capture/DATA_FORMAT.md](capture/DATA_FORMAT.md) and [capture/PROTOCOL.md](capture/PROTOCOL.md).

## 1. Live packets, phone to laptop

Video, TCP port 5600. One packet = 32-byte header + H.264 payload.

| Field | Type | Meaning |
| --- | --- | --- |
| magic | ASCII `DSV1` | Protocol marker |
| version | uint16 | `1` |
| flags | uint16 | bit 0 = discontinuity |
| seq | uint64 | SDK packet number |
| ts_ns | int64 | Phone clock when the packet arrived |
| payload_len | uint32 | Payload size |
| payload | bytes | H.264 Annex B |

Telemetry, TCP port 5601. One JSON object per line. Field `t` is the type: `hello`, `flight`, `gimbal`, `camera`, `event`.

## 2. Session folder

Written by the receiver. One folder per flight.

| File | One row is | Key columns |
| --- | --- | --- |
| `session.json` | the session | drone model, `video_source` (`direct` or `transcoded`), `clock_base_ns` |
| `video.h264` / `video.mkv` | the stream | bytes indexed by `video_frames.csv` |
| `video_frames.csv` | one image | `frame_idx`, `ts_ns`, `pc_recv_ns`, `byte_offset`, `size`, `keyframe`, `segment` |
| `video_chunks.csv` | one packet | `seq`, `ts_ns`, `flags`, `payload_size`, `byte_offset` |
| `flight.csv` | one flight sample, about 10 Hz | `ts_ns`, `lat`, `lon`, `alt_rel_m`, `pitch_deg`, `roll_deg`, `yaw_deg`, `vx_ms`, `vy_ms`, `vz_ms`, `heading_deg`, `sat_count`, `gps_level` |
| `gimbal.csv` | one gimbal sample, about 10 Hz | `ts_ns`, `pitch_deg`, `roll_deg`, `yaw_deg`, `yaw_rel_aircraft_deg`, `mode` |
| `camera.csv` | one camera sample, about 5 Hz | `ts_ns`, `focal_length_mm`, `hybrid_focal_raw`, `is_recording`, `iso` |
| `events.csv` | one event | `pc_ns`, `source`, `event`, `detail` |

Units that matter later:

- `lat`, `lon`: WGS84 degrees. Empty until the GPS has a fix.
- `alt_rel_m`: metres above the take-off point.
- velocities: NED, `vz_ms` positive downward.
- gimbal pitch: 0 = horizon, negative = looking down. The positioning code uses the same sign convention (`GimbalPitchDegree`).

## 3. Frame aligned with pose

Not built yet. Target table, one row per kept frame:

| Column | Source |
| --- | --- |
| `frame_idx`, `ts_ns` | `video_frames.csv` |
| `image` | extracted file name, for example `frame_000123.jpg` |
| `width`, `height` | decoded frame |
| `lat`, `lon`, `alt_rel_m` | nearest `flight.csv` row within 200 ms |
| `yaw_deg`, `pitch_deg`, `roll_deg` | aircraft attitude, nearest flight row |
| `gimbal_pitch_deg`, `gimbal_yaw_deg`, `gimbal_roll_deg` | nearest `gimbal.csv` row |
| `focal_length_mm` | nearest `camera.csv` row |

The current positioning scripts do not read this table. They read EXIF and DJI XMP from original SD-card JPEGs.

## 4. Detection

Produced by `detection/infer.py`.

`boxes.csv`

| Column | Meaning |
| --- | --- |
| `image` | photo name, or `video_stem_000123.jpg` for a video frame |
| `x1`, `y1`, `x2`, `y2` | box corners in pixels |
| `conf` | confidence |
| `class_id`, `class_name` | model class |
| `track_id` | empty unless `--track` was used |

`yolo_detections.csv`, the positioning input:

| Column | Meaning |
| --- | --- |
| `image` | same name as in the metadata table |
| `u` | box center, pixels to the right |
| `v` | box center, pixels downward |

## 5. Photo metadata used by positioning today

`metadata.csv`, one row per SD-card JPEG, written by `positioning/read_metadata.py`.

| Column | Meaning |
| --- | --- |
| `image` | file name |
| `lat`, `lon` | drone position, degrees |
| `RelativeAltitude` | metres above take-off |
| `GimbalYawDegree`, `GimbalPitchDegree`, `GimbalRollDegree` | camera orientation |
| `FlightYawDegree`, `FlightPitchDegree`, `FlightRollDegree` | aircraft orientation |
| `width`, `height` | pixels |
| `focal_35mm` | 35 mm equivalent focal length |

The live telemetry does not use these column names. A bridge has to rename and convert them before the positioning scripts can run on a session.

## 6. Nest identity

`detections.csv`: `image`, `u`, `v`, `nest_id` (`N1`, `N2`, …).

`unassigned_detections.csv`: `image`, `u`, `v` for boxes seen on too few photos.

A nest is kept only if at least 3 photos support it, and two rays must differ by at least 3 degrees.

## 7. Nest position

`nests.csv`

| Column | Meaning |
| --- | --- |
| `nest_id` | id inside this flight |
| `latitude`, `longitude` | degrees |
| `height_m` | metres above take-off |
| `photos` | number of photos used |
| `mean_distance_to_rays_m` | smaller means the rays agree better |

`relative_positions.csv`

| Column | Meaning |
| --- | --- |
| `nest_id`, `image` | nest and photo |
| `X_forward_m` | metres in front of the drone |
| `Y_right_m` | metres to the right |
| `Z_down_m` | metres below the drone |
| `distance_m` | straight-line distance |

## 8. Training labels

YOLO text file next to each image, one box per line:

```text
0 x_center y_center width height
```

Values are fractions of the image width and height, between 0 and 1. Class `0` is `nest`. Layout:

```text
data/datasets/nests/
  images/train  images/val
  labels/train  labels/val
```
