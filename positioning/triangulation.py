import csv

import numpy as np

from geometry import read_photo, pixel_to_direction, camera_to_world, gps_to_meters, meters_to_gps

DETECTIONS = "detections.csv"
REFERENCE = "dji_0032.jpg"       # photo used as origin of the metres (same for all nests)
OUTPUT = "nests.csv"             # GPS position of every nest, for mapping


def read_detections(csv_file):
    """detections.csv -> {nest_id: {image: (u, v)}}"""
    nests = {}
    with open(csv_file, newline="") as file:
        for row in csv.DictReader(file):
            nests.setdefault(row["nest_id"], {})[row["image"]] = (float(row["u"]), float(row["v"]))
    return nests


def build_rays(nest_pixels, ref, csv_file="metadata.csv"):
    """One ray per photo: start = drone position in metres, direction = towards the nest."""
    images = list(nest_pixels)
    starts, directions = [], []
    for image in images:
        m = read_photo(csv_file, image)
        u, v = nest_pixels[image]
        d_cam, f = pixel_to_direction(u, v, m)
        directions.append(camera_to_world(d_cam, m))  # direction (north, east, down)
        starts.append(gps_to_meters(m, ref))          # drone position in metres
    return images, starts, directions


def triangulate(starts, directions):
    """Point closest to all the rays (least squares), for 2 rays or more.
    Returns the point and its distance to each ray (residuals)."""
    if len(starts) < 2:
        raise ValueError("At least 2 photos are needed to triangulate.")

    A = np.zeros((3, 3))
    b = np.zeros(3)
    for C, d in zip(starts, directions):
        P = np.eye(3) - np.outer(d, d)     # keeps the part of a vector perpendicular to the ray
        A += P
        b += P @ C
    if np.linalg.cond(A) > 1e6:
        raise ValueError("The rays are (almost) parallel: impossible to triangulate.")
    point = np.linalg.solve(A, b)

    residuals = []
    for C, d in zip(starts, directions):
        v = point - C
        residuals.append(np.linalg.norm(v - (v @ d) * d))   # distance point <-> ray
    return point, np.array(residuals)


def locate_nests(detections_file=DETECTIONS, reference=REFERENCE, csv_file="metadata.csv"):
    """Position of every nest of detections.csv.
    Returns {nest_id: {"point", "residuals", "images", "starts"}} and the reference metadata."""
    ref = read_photo(csv_file, reference)
    results = {}
    for nest_id, pixels in read_detections(detections_file).items():
        images, starts, directions = build_rays(pixels, ref, csv_file)
        point, residuals = triangulate(starts, directions)
        results[nest_id] = {"point": point, "residuals": residuals,
                            "images": images, "starts": starts}
    return results, ref


if __name__ == "__main__":
    results, ref = locate_nests()

    with open(OUTPUT, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["nest_id", "latitude", "longitude", "height_m",
                         "photos", "mean_distance_to_rays_m"])

        for nest_id, r in results.items():
            point, residuals = r["point"], r["residuals"]
            lat, lon, height = meters_to_gps(point, ref)
            writer.writerow([nest_id, round(lat, 7), round(lon, 7), round(height, 1),
                             len(r["images"]), round(float(residuals.mean()), 2)])

            print(f"{nest_id}: {len(r['images'])} photos | north = {point[0]:.1f} m, east = {point[1]:.1f} m, "
                  f"height = {height:.1f} m | GPS {lat:.7f}, {lon:.7f}")
            print(f"     distance to the rays: mean {residuals.mean():.2f} m, max {residuals.max():.2f} m "
                  f"({r['images'][int(residuals.argmax())]})")

    print(f"\nSaved to {OUTPUT}")
