"""Geometry toolbox used by the other scripts (not meant to be launched for the project).

  Chapter 1. read_photo, pixel_to_direction : metadata of one photo; pixel (u, v) -> camera direction
  Chapter 2. rotation, camera_to_world      : camera direction -> world direction (north, east, down)
  Chapter 3. gps_to_meters, meters_to_gps   : GPS <-> metres

Launch it alone (python3 geometry.py) to see a worked example on dji_0032.jpg.
"""
import csv
import math

import numpy as np

EARTH_RADIUS = 6378137.0        # metres (equatorial radius, WGS84)


# ---------------------------------------------------------------- Chapter 1. Read one photo
def read_photo(csv_file, image_name):
    """Return the metadata of one photo from the CSV written by read_metadata.py."""
    with open(csv_file, newline="") as file:
        for row in csv.DictReader(file):
            if row["image"] == image_name:
                # the CSV only stores text: convert everything to numbers, except the name
                return {key: (value if key == "image" else float(value))
                        for key, value in row.items()}
    raise ValueError(f"{image_name} not found in {csv_file}")


# ---------------------------------------------------------------- Chapter 1. Pixel -> camera direction
def pixel_to_direction(u, v, m):
    """Pixel (u, v) -> direction [x, y, 1] in the camera frame (x right, y down, z forward)."""
    # focal length in pixels (43.27 mm = diagonal of a 24x36 mm sensor)
    diagonal = math.hypot(m["width"], m["height"])
    f = m["focal_35mm"] * diagonal / 43.27

    # image centre = optical axis
    cx = m["width"] / 2
    cy = m["height"] / 2

    # offset from the centre, scaled to a distance of 1 in front of the camera
    x = (u - cx) / f
    y = (v - cy) / f
    return [x, y, 1.0], f


# ---------------------------------------------------------------- Chapter 2. Camera -> world
def rotation(yaw, pitch, roll):
    """Rotation matrix (angles in degrees, DJI convention).
    Turns a vector (forward, right, down) into (north, east, down)."""
    y, p, r = math.radians(yaw), math.radians(pitch), math.radians(roll)

    Rz = np.array([[math.cos(y), -math.sin(y), 0],      # yaw: turn around the vertical axis
                   [math.sin(y),  math.cos(y), 0],
                   [0,            0,           1]])
    Ry = np.array([[ math.cos(p), 0, math.sin(p)],      # pitch: tilt up / down
                   [ 0,           1, 0          ],
                   [-math.sin(p), 0, math.cos(p)]])
    Rx = np.array([[1, 0,            0           ],     # roll: tilt left / right
                   [0, math.cos(r), -math.sin(r)],
                   [0, math.sin(r),  math.cos(r)]])
    return Rz @ Ry @ Rx


def camera_to_world(d_cam, m):
    """Direction in the camera frame (right, down, forward) -> world frame (north, east, down)."""
    # reorder the axes: camera (right, down, forward) -> gimbal (forward, right, down)
    d_gimbal = np.array([d_cam[2], d_cam[0], d_cam[1]])

    # rotate with the gimbal angles
    R = rotation(m["GimbalYawDegree"], m["GimbalPitchDegree"], m["GimbalRollDegree"])
    d_world = R @ d_gimbal

    # length 1: only the direction matters
    return d_world / np.linalg.norm(d_world)


# ---------------------------------------------------------------- Chapter 3. GPS <-> metres
def gps_to_meters(m, ref):
    """Drone position in metres (north, east, down) relative to a reference photo.
    Local approximation: valid within a few kilometres."""
    north = math.radians(m["lat"] - ref["lat"]) * EARTH_RADIUS
    east = math.radians(m["lon"] - ref["lon"]) * EARTH_RADIUS * math.cos(math.radians(ref["lat"]))
    down = -m["RelativeAltitude"]          # height above take-off; "down" axis points downwards
    return np.array([north, east, down])


def meters_to_gps(point, ref):
    """Inverse conversion: (north, east, down) in metres -> latitude, longitude, height."""
    north, east, down = point
    lat = ref["lat"] + math.degrees(north / EARTH_RADIUS)
    lon = ref["lon"] + math.degrees(east / (EARTH_RADIUS * math.cos(math.radians(ref["lat"]))))
    height = -down
    return lat, lon, height


# ---------------------------------------------------------------- Worked example
if __name__ == "__main__":
    IMAGE, U, V = "dji_0032.jpg", 1754, 1954       # a point seen on dji_0032.jpg
    m = read_photo("metadata.csv", IMAGE)

    d_cam, f = pixel_to_direction(U, V, m)
    print(f"1. focal length = {f:.0f} px | camera direction = "
          f"[{d_cam[0]:.3f}, {d_cam[1]:.3f}, {d_cam[2]:.3f}]")

    d_world = camera_to_world(d_cam, m)
    heading = math.degrees(math.atan2(d_world[1], d_world[0]))
    down = math.degrees(math.asin(d_world[2]))
    print(f"2. world direction = [{d_world[0]:.3f}, {d_world[1]:.3f}, {d_world[2]:.3f}]"
          f" -> heading {heading:.0f}°, {down:.0f}° below the horizon")

    other = read_photo("metadata.csv", "dji_0038.jpg")
    position = gps_to_meters(other, m)
    print(f"3. dji_0038.jpg seen from {IMAGE}: north = {position[0]:.1f} m, "
          f"east = {position[1]:.1f} m, down = {position[2]:.1f} m")
