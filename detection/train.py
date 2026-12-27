"""Fine-tune YOLO26 Medium on nest boxes and log the run to MLflow.

Stock yolo26m.pt knows COCO classes only. Nest is not one of them.
Run detection/check_dataset.py before a long training job.

MLflow:
  MLFLOW_TRACKING_URI   default sqlite store under outputs/mlflow
  MLFLOW_EXPERIMENT_NAME default caterkiller-nests
"""

import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WEIGHTS = ROOT / "models" / "yolo26m.pt"
DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "nests.yaml"
DATASET_ROOT = ROOT / "data" / "datasets" / "nests"
DEFAULT_TRACKING = "sqlite:///" + (ROOT / "outputs" / "mlflow" / "mlflow.db").as_posix()


def configure_mlflow():
    try:
        import mlflow  # noqa: F401
    except ImportError as exc:
        raise SystemExit("MLflow is required. Install it with: pip install mlflow") from exc

    store = ROOT / "outputs" / "mlflow"
    store.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MLFLOW_TRACKING_URI", DEFAULT_TRACKING)
    os.environ.setdefault("MLFLOW_EXPERIMENT_NAME", "caterkiller-nests")

    from ultralytics import settings

    settings.update({"mlflow": True})
    return os.environ["MLFLOW_TRACKING_URI"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", default=str(DEFAULT_WEIGHTS))
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="0", help="0 for the RTX 5070, or cpu")
    parser.add_argument("--project", default=str(ROOT / "outputs" / "train"))
    parser.add_argument("--name", default="yolo26m-nests")
    args = parser.parse_args()

    weights = Path(args.weights)
    if not weights.exists():
        raise SystemExit(f"Weights not found: {weights}. Run detection/download_weights.py first.")

    tracking_uri = configure_mlflow()

    data_yaml = Path(args.data)
    if data_yaml.resolve() == DEFAULT_DATA.resolve():
        text = data_yaml.read_text(encoding="utf-8")
        resolved = []
        for line in text.splitlines():
            if line.startswith("path:"):
                resolved.append(f"path: {DATASET_ROOT.as_posix()}")
            else:
                resolved.append(line)
        data_yaml = ROOT / "outputs" / "nests.resolved.yaml"
        data_yaml.parent.mkdir(parents=True, exist_ok=True)
        data_yaml.write_text("\n".join(resolved) + "\n", encoding="utf-8")

    from ultralytics import YOLO

    model = YOLO(str(weights))
    model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.project,
        name=args.name,
        exist_ok=True,
    )
    best = Path(args.project) / args.name / "weights" / "best.pt"
    print(f"Best weights: {best}")
    print(f"MLflow tracking URI: {tracking_uri}")
    print("Open the UI with: mlflow ui --backend-store-uri " + tracking_uri)


if __name__ == "__main__":
    main()
