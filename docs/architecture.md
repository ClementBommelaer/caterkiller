# Architectures

Two setups. Development stays on the laptop. Production keeps live detection on the laptop beside the drone, because the video link is the phone hotspot. EC2 and S3 are the planned store and the optional batch trainer, in `eu-north-1`. They are not created yet.

Eraser file: [CaterKiller logical architecture](https://app.eraser.io/workspace/PJ5EWFqXoAcIox9KHwBN).

## Development

![Development architecture](architecture-dev.png)

```mermaid
flowchart LR
  frames[Labeled frames] --> docker[Docker train container]
  docker --> gpu[RTX 5070]
  docker --> mlflow[MLflow :5000]
  mlflow --> ui[MLflow UI]
  docker --> weights[outputs/.../best.pt]
  weights --> infer[detection/infer.py]
  infer --> csv[yolo_detections.csv]
```

- Code, labels, and runs stay on the laptop.
- Training runs in Docker with the GPU.
- Every training run is logged to MLflow: parameters, epoch metrics, weights, and plots.
- Inference is offline, on images or a recorded video.

## Production, live map

![Production architecture](architecture-prod.png)

```mermaid
flowchart LR
  drone[Mavic 2 Zoom] --> phone[AndroidRelay]
  phone --> pc[Field laptop]
  pc --> detect[YOLO26 Medium plus tracker]
  pc --> pose[Telemetry aligned to the frame]
  detect --> map[Live nest map]
  pose --> map
  pc --> s3[S3 session archive]
  s3 --> ec2[Optional EC2 GPU retrain]
  ec2 --> mlflow[MLflow]
  mlflow --> pc
```

During the flight the laptop:

1. Reads the live H.264 stream and telemetry.
2. Detects nests and keeps one track ID while a nest stays in view.
3. Estimates a provisional position from GPS, altitude, gimbal angles, and the box.
4. Updates the map as new nests appear. A nest seen again keeps the same map marker.
5. Writes the session locally, then uploads it to S3 after landing.

A single live view gives a direction, not a reliable distance. The live marker is provisional. The triangulated GPS position, from several viewpoints, replaces it when enough views exist.

Batch retraining can run later on an EC2 GPU instance in `eu-north-1`, reading labeled frames from S3 and logging to MLflow. The promoted `best.pt` is copied back to the field laptop. Live inference stays on the laptop.

## Planned S3 layout

```text
s3://caterkiller-<suffix>/
  sessions/<flight-id>/          raw video, telemetry CSVs, session.json
  labels/<dataset-version>/      reviewed YOLO labels
  models/<mlflow-run-id>/best.pt promoted detector
  maps/<flight-id>/nests.geojson live and final nest positions
```

No bucket, instance, or tracking server in AWS has been created.
