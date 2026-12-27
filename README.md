# CaterKiller

Detect, track, and locate pine processionary nests from a DJI Mavic 2 Zoom.

The field laptop runs YOLO26 Medium on an RTX 5070. Stock COCO weights do not know the class `nest`. Training starts from `models/yolo26m.pt` and is logged to MLflow.

## Architectures

Details: [docs/architecture.md](docs/architecture.md). Eraser file: [CaterKiller logical architecture](https://app.eraser.io/workspace/PJ5EWFqXoAcIox9KHwBN).

### Development

![Development architecture](docs/architecture-dev.png)

```mermaid
flowchart LR
  frames[Labeled frames] --> docker[Docker train container]
  docker --> gpu[RTX 5070]
  docker --> mlflow[MLflow :5000]
  mlflow --> ui[MLflow UI]
  docker --> weights[best.pt]
  weights --> infer[Offline inference]
```

Development is local. Docker runs training. MLflow stores every run. No AWS resource is required.

### Production, live map

![Production architecture](docs/architecture-prod.png)

```mermaid
flowchart LR
  drone[Mavic 2 Zoom] --> phone[AndroidRelay]
  phone --> laptop[Field laptop]
  laptop --> detect[Detect and track]
  laptop --> map[Live nest map]
  laptop --> s3[S3 archive]
  s3 --> ec2[Optional EC2 retrain in eu-north-1]
  ec2 --> laptop
```

Production keeps detection on the laptop during the flight, because the drone video arrives through the phone hotspot. The map is updated as nests are confirmed. S3 stores sessions, reviewed labels, and promoted weights. An EC2 GPU instance can retrain later. The live loop, the map writer, and the AWS resources are designed here and not fully built yet. See [docs/gaps.md](docs/gaps.md).

## Labeling with a frontier model

A frontier vision model can propose boxes on drone frames. A person then corrects those boxes and assigns nest IDs. YOLO26 trains on the corrected labels. The live detector stays YOLO26, running locally. The frontier model is a labeling aid, not the in-flight model. Steps: [docs/labeling.md](docs/labeling.md).

Manual review stays required. The first proof-of-concept train on oak processionary photos reached mAP50 0.16 after 20 epochs. That score is not the project target. Reviewed labels from this drone are.

## Repository layout

| Path | Role |
| --- | --- |
| `detection/` | Download weights, check a YOLO dataset, train with MLflow, run inference |
| `positioning/` | Nest IDs, triangulation, relative position, from M11 |
| `docker/` | Training image and MLflow image |
| `docker-compose.yml` | Local MLflow server and GPU training |
| `docs/architecture.md` | Development and production architectures |
| `docs/architecture-dev.png` | Eraser diagram of the development setup |
| `docs/architecture-prod.png` | Eraser diagram of the production live map |
| `docs/labeling.md` | Frontier-model proposals, then human correction |
| `docs/capture/` | Video and telemetry protocol, from M11 |
| `docs/data-structures.md` | Record layout at each step |
| `docs/datasets.md` | Public datasets checked for a proof of concept |
| `docs/gaps.md` | Steps not built yet |
| `docs/positioning/` | M11 positioning notes |

Datasets, session recordings, trained weights, and `.env` stay out of git.

## Setup

Python 3.12. The RTX 5070 needs PyTorch with CUDA 12.8 or newer.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r requirements.txt
python detection\download_weights.py
```

## Docker and MLflow

```powershell
docker compose up -d mlflow
docker compose run --rm train
```

MLflow UI: [http://127.0.0.1:5000](http://127.0.0.1:5000).

Without Docker:

```powershell
$env:MLFLOW_TRACKING_URI = "sqlite:///outputs/mlflow/mlflow.db"
python detection\train.py --data data\datasets\epr_nest_boxes\data.yaml --epochs 20 --name yolo26m-nests
mlflow ui --backend-store-uri sqlite:///outputs/mlflow/mlflow.db
```

`train.py` refuses to start if MLflow is missing. Ultralytics logs parameters, epoch metrics, weights, and plots to the run.

## Data and telemetry

A flight is one session folder. The phone serves video on port 5600 and telemetry on port 5601. `ts_ns` joins a frame to the nearest flight, gimbal, and camera row within 200 ms. On the Mavic 2 the SDK transcodes the video. Record the SD card as well when full-quality frames are needed.

Positioning expects `yolo_detections.csv` with `image,u,v`, plus pose for each image. Record layouts: [docs/data-structures.md](docs/data-structures.md).

## Train

```powershell
python detection\check_dataset.py --root data\datasets\nests
python detection\train.py --data detection\data\nests.yaml --epochs 100 --imgsz 640 --batch 8 --device 0
```

Hold out whole nests or trees. Class `0` is `nest`.

## Infer

```powershell
python detection\infer.py --source path\to\images --weights outputs\train\yolo26m-nests\weights\best.pt --out outputs\infer
```

## Position nests

Run the copied scripts from `positioning/`, with photos, `metadata.csv`, and `yolo_detections.csv` beside them.

```powershell
cd positioning
python read_metadata.py
python assign_nest_ids.py
python triangulation.py
python relative_position.py
```

## License note

YOLO26 weights are AGPL-3.0. That is acceptable for this non-commercial project.
