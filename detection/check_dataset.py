"""Check that a YOLO detection dataset matches the layout in nests.yaml."""

import argparse
from pathlib import Path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def image_files(folder: Path):
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTS)


def check_split(root: Path, split: str):
    images = root / "images" / split
    labels = root / "labels" / split
    if not images.is_dir():
        raise SystemExit(f"Missing folder: {images}")
    if not labels.is_dir():
        raise SystemExit(f"Missing folder: {labels}")

    files = image_files(images)
    missing = []
    bad = []
    boxes = 0
    for image in files:
        label = labels / f"{image.stem}.txt"
        if not label.exists():
            missing.append(image.name)
            continue
        for line_no, line in enumerate(label.read_text(encoding="utf-8").splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) != 5:
                bad.append(f"{label.name}:{line_no} expected 5 values")
                continue
            cls, *coords = parts
            if cls != "0":
                bad.append(f"{label.name}:{line_no} class {cls} is not 0 (nest)")
            values = [float(v) for v in coords]
            if any(v < 0 or v > 1 for v in values):
                bad.append(f"{label.name}:{line_no} box values must be between 0 and 1")
            boxes += 1
    return files, missing, bad, boxes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1] / "data" / "datasets" / "nests"),
        help="Dataset root containing images/ and labels/",
    )
    args = parser.parse_args()
    root = Path(args.root)

    problems = 0
    for split in ("train", "val"):
        files, missing, bad, boxes = check_split(root, split)
        print(f"{split}: {len(files)} images, {boxes} boxes, {len(missing)} images without a label file")
        for name in missing[:10]:
            print(f"  no label: {name}")
        for item in bad[:10]:
            print(f"  bad label: {item}")
        problems += len(missing) + len(bad)
        if not files:
            problems += 1
            print(f"  {split} has no images")

    if problems:
        raise SystemExit(f"Dataset check failed with {problems} problem(s).")
    print("Dataset check passed.")


if __name__ == "__main__":
    main()
