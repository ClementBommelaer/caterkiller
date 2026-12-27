"""Download the stock YOLO26 Medium checkpoint used as the training start."""

from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "models" / "yolo26m.pt"
URL = "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt"


def main():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists() and DEST.stat().st_size > 1_000_000:
        print(f"Already present: {DEST}")
        return
    print(f"Downloading {URL}")
    urlretrieve(URL, DEST)
    print(f"Saved {DEST} ({DEST.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
