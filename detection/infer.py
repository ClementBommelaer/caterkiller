"""Detect nests with YOLO26 and write the tables used later in the project.

Stock COCO weights will not find nests. Pass a fine-tuned checkpoint.

Outputs, in --out:
  boxes.csv             one row per box, pixels and confidence
  yolo_detections.csv   image,u,v box centers, the input expected by positioning/assign_nest_ids.py

u is the horizontal center, v the vertical center, origin at the top-left pixel.
"""

import argparse
import csv
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".h264"}


def default_weights():
    trained = ROOT / "outputs" / "train" / "yolo26m-nests" / "weights" / "best.pt"
    if trained.exists():
        return trained
    return ROOT / "models" / "yolo26m.pt"


def sources(path: Path):
    if path.is_file():
        return [path]
    files = []
    for item in sorted(path.iterdir()):
        if item.suffix.lower() in IMAGE_EXTS or item.suffix.lower() in VIDEO_EXTS:
            files.append(item)
    if not files:
        raise SystemExit(f"No images or videos in {path}")
    return files


def image_name(result, source: Path, frame_idx: int):
    result_path = Path(result.path) if result.path else source
    if source.suffix.lower() in VIDEO_EXTS or result_path.suffix.lower() in VIDEO_EXTS:
        return f"{source.stem}_{frame_idx:06d}.jpg"
    return result_path.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Image, video, or folder")
    parser.add_argument("--weights", default=str(default_weights()))
    parser.add_argument("--out", default=str(ROOT / "outputs" / "infer"))
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="0")
    parser.add_argument("--track", action="store_true", help="Keep a track id across video frames")
    parser.add_argument("--save", action="store_true", help="Save images with boxes drawn")
    args = parser.parse_args()

    weights = Path(args.weights)
    if not weights.exists():
        raise SystemExit(f"Weights not found: {weights}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(weights))

    box_rows = []
    center_rows = []
    for source in sources(Path(args.source)):
        predict = model.track if args.track else model.predict
        kwargs = dict(
            source=str(source),
            conf=args.conf,
            imgsz=args.imgsz,
            device=args.device,
            stream=True,
            save=args.save,
            project=str(out),
            name="preview",
            exist_ok=True,
            verbose=False,
        )
        if args.track:
            kwargs["persist"] = True
        results = predict(**kwargs)
        for frame_idx, result in enumerate(results):
            name = image_name(result, source, frame_idx)
            if result.boxes is None:
                continue
            for box in result.boxes:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                conf = float(box.conf[0])
                cls_id = int(box.cls[0])
                cls_name = result.names.get(cls_id, str(cls_id))
                track_id = ""
                if box.id is not None:
                    track_id = int(box.id[0])
                u = (x1 + x2) / 2
                v = (y1 + y2) / 2
                box_rows.append([name, x1, y1, x2, y2, conf, cls_id, cls_name, track_id])
                center_rows.append([name, round(u, 2), round(v, 2)])

    boxes_path = out / "boxes.csv"
    centers_path = out / "yolo_detections.csv"
    with boxes_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["image", "x1", "y1", "x2", "y2", "conf", "class_id", "class_name", "track_id"])
        writer.writerows(box_rows)
    with centers_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["image", "u", "v"])
        writer.writerows(center_rows)

    print(f"{len(box_rows)} boxes")
    print(f"Wrote {boxes_path}")
    print(f"Wrote {centers_path}")
    if weights.name == "yolo26m.pt":
        print("These weights are the stock COCO checkpoint. They do not detect nests until fine-tuned.")


if __name__ == "__main__":
    main()
