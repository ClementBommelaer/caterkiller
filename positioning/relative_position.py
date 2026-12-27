import csv

import numpy as np

from geometry import read_photo, rotation
from triangulation import locate_nests

OUTPUT = "relative_positions.csv"


def relative_to_drone(nest, drone, m):
    """Nest position seen from the drone, in metres:
    X = forward, Y = right, Z = down (the drone's own frame)."""
    # 1) offset drone -> nest in the world frame (north, east, down)
    offset = nest - drone

    # 2) world -> drone frame: inverse rotation of the drone's attitude
    R_drone = rotation(m["FlightYawDegree"], m["FlightPitchDegree"], m["FlightRollDegree"])
    return R_drone.T @ offset          # .T = transpose = inverse of a rotation


if __name__ == "__main__":
    results, ref = locate_nests()      # step 3: position of every nest

    with open(OUTPUT, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["nest_id", "image", "X_forward_m", "Y_right_m", "Z_down_m", "distance_m"])

        for nest_id, r in results.items():
            print(f"{nest_id}:")
            for image, drone in zip(r["images"], r["starts"]):
                m = read_photo("metadata.csv", image)
                X, Y, Z = relative_to_drone(r["point"], drone, m)
                distance = np.linalg.norm([X, Y, Z])
                writer.writerow([nest_id, image, round(X, 2), round(Y, 2), round(Z, 2), round(distance, 2)])
                print(f"   {image}: X = {X:5.1f} m, Y = {Y:5.1f} m, Z = {Z:5.1f} m | distance {distance:.1f} m")

    print(f"\nSaved to {OUTPUT}")
