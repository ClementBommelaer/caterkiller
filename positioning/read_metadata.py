import re
from PIL import Image
import csv
from pathlib import Path


# GPS is in degrees, minutes, seconds: convert it
def to_degrees(dms):
    degrees, minutes, seconds = dms
    return float(degrees) + float(minutes) / 60 + float(seconds) / 3600

def read_metadata(path):
    m = {}

    # DJI's XMP: read the file as a sequence of bytes
    raw_bytes = open(path, "rb").read()
    matches = re.findall(rb'drone-dji:(\w+)="([^"]*)"', raw_bytes)
    for name, value in matches:
        name = name.decode()
        if name.endswith("Degree") or name.endswith("Altitude"):
            m[name] = float(value)

    # EXIF: Pillow knows how to read it
    with Image.open(path) as image:
        m["width"], m["height"] = image.size
        exif = image.getexif()
        details = exif.get_ifd(0x8769)   # "shooting details" sub-section
        gps = exif.get_ifd(0x8825)       # "GPS" sub-section

    m["focal_35mm"] = float(details[41989])

    m["lat"] = to_degrees(gps[2])
    m["lon"] = to_degrees(gps[4])
    if gps[1] == "S":
        m["lat"] = -m["lat"]
    if gps[3] == "W":
        m["lon"] = -m["lon"]
    return m


photos = sorted(Path("odm_mygla_dataset/images").glob("*.jpg"))

with open("metadata.csv", "w", newline="") as file:
    writer = None
    for photo in photos:
        m = read_metadata(photo)
        m = {"image": photo.name, **m}          # photo name in the first column
        if writer is None:                      # first photo: write the header
            writer = csv.DictWriter(file, fieldnames=m.keys())
            writer.writeheader()
        writer.writerow(m)

print(len(photos), "photos saved to metadata.csv")
