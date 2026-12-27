import csv
import math

import numpy as np

from geometry import read_photo, pixel_to_direction, camera_to_world, gps_to_meters

INPUT = "yolo_detections.csv"          # image,u,v  (what YOLO will produce)
OUTPUT = "detections.csv"              # image,u,v,nest_id  (read by triangulation.py)
UNASSIGNED = "unassigned_detections.csv"
REFERENCE = "dji_0032.jpg"             # origin of the metres

ANGLE_TOLERANCE_DEG = 10.0   # how far a ray may pass from the nest (angle seen from the drone)
DISTANCE_TOLERANCE_M = 1.0   # + a fixed margin (GPS error between two photos)
MIN_ANGLE_DEG = 3.0          # two rays must differ by at least this angle to be crossed
MIN_PHOTOS = 3               # a nest must be seen on at least this many photos


def read_raw_detections(csv_file):
    with open(csv_file, newline="") as file:
        return [{"image": r["image"], "u": float(r["u"]), "v": float(r["v"])}
                for r in csv.DictReader(file)]


def add_rays(detections, ref, csv_file="metadata.csv"):
    """Adds to each detection its ray: start (drone, metres) and direction (towards the nest)."""
    for det in detections:
        m = read_photo(csv_file, det["image"])
        d_cam, f = pixel_to_direction(det["u"], det["v"], m)
        det["direction"] = camera_to_world(d_cam, m)
        det["start"] = gps_to_meters(m, ref)


def tolerance(distance):
    """Allowed gap (metres) between a ray and the nest, at a given distance from the drone."""
    return DISTANCE_TOLERANCE_M + distance * math.tan(math.radians(ANGLE_TOLERANCE_DEG))


def crossing(a, b):
    """Where two rays cross. Returns the middle point, or None if they do not really cross."""
    C1, d1, C2, d2 = a["start"], a["direction"], b["start"], b["direction"]
    cos_angle = d1 @ d2
    if cos_angle > math.cos(math.radians(MIN_ANGLE_DEG)):
        return None                                   # (almost) parallel rays
    w = C1 - C2
    den = 1 - cos_angle ** 2
    t1 = (cos_angle * (d2 @ w) - (d1 @ w)) / den
    t2 = ((d2 @ w) - cos_angle * (d1 @ w)) / den
    if t1 <= 0 or t2 <= 0:
        return None                                   # crossing behind a camera
    P1, P2 = C1 + t1 * d1, C2 + t2 * d2
    if np.linalg.norm(P1 - P2) > tolerance((t1 + t2) / 2):
        return None                                   # rays miss each other: different nests
    return (P1 + P2) / 2


def supporters(point, detections, free):
    """Free detections whose ray passes close to the point: at most one per photo (the closest)."""
    best = {}
    for i in free:
        det = detections[i]
        v = point - det["start"]
        t = v @ det["direction"]                      # distance along the ray
        if t <= 0:
            continue
        gap = np.linalg.norm(v - t * det["direction"])
        if gap <= tolerance(t):
            score = gap / t                           # angular gap
            if det["image"] not in best or score < best[det["image"]][1]:
                best[det["image"]] = (i, score)
    return [i for i, _ in best.values()]


def assign_nest_ids(detections):
    """Groups the detections of the same nest. Returns {index: nest_id}."""
    free = set(range(len(detections)))
    ids = {}
    number = 1
    while True:
        # 1) every crossing of two free rays from different photos = a possible nest
        best_group = []
        for i in free:
            for j in free:
                if i < j and detections[i]["image"] != detections[j]["image"]:
                    point = crossing(detections[i], detections[j])
                    if point is not None:
                        group = supporters(point, detections, free)
                        if len(group) > len(best_group):
                            best_group = group
        # 2) keep the possible nest seen on the most photos, if it is seen enough
        if len(best_group) < MIN_PHOTOS:
            break
        nest_id = f"N{number}"
        for i in best_group:
            ids[i] = nest_id
        free -= set(best_group)
        number += 1
    return ids


if __name__ == "__main__":
    detections = read_raw_detections(INPUT)
    ref = read_photo("metadata.csv", REFERENCE)
    add_rays(detections, ref)
    ids = assign_nest_ids(detections)

    with open(OUTPUT, "w", newline="") as out, open(UNASSIGNED, "w", newline="") as rest:
        w_out, w_rest = csv.writer(out), csv.writer(rest)
        w_out.writerow(["image", "u", "v", "nest_id"])
        w_rest.writerow(["image", "u", "v"])
        for i, det in enumerate(detections):
            row = [det["image"], det["u"], det["v"]]
            (w_out.writerow(row + [ids[i]]) if i in ids else w_rest.writerow(row))

    found = sorted(set(ids.values()), key=lambda n: int(n[1:]))
    print(f"{len(detections)} detections -> {len(found)} nests")
    for nest_id in found:
        print(f"   {nest_id}: {sum(1 for v in ids.values() if v == nest_id)} photos")
    print(f"{len(detections) - len(ids)} detections not assigned (see {UNASSIGNED})")
    print(f"Saved to {OUTPUT}")
