# Missing links

These are not built yet.

1. **AndroidRelay and PCReceiver code.** M11 only has the protocol and the CSV format. Without those two programs, a flight cannot be recorded into a session folder.
2. **Frame extraction.** Nothing decodes `video.h264` / `video.mkv` into images named from `frame_idx`.
3. **Telemetry alignment.** Nothing joins `flight.csv`, `gimbal.csv`, and `camera.csv` onto each frame by `ts_ns`.
4. **Pose bridge into positioning.** Positioning reads `metadata.csv` with EXIF/XMP names (`RelativeAltitude`, `GimbalPitchDegree`, `focal_35mm`). Live telemetry uses `alt_rel_m`, `pitch_deg`, `focal_length_mm`. The two schemas are not connected.
5. **SD-card photo path versus live path.** The positioning notes say to use original photos, not video. The capture protocol records a live transcoded stream. One of the two has to become the input, or both have to be supported.
6. **Sample inputs for positioning.** The scripts expect `odm_mygla_dataset/images`, `metadata.csv`, `yolo_detections.csv`, and the reference photo `dji_0032.jpg`. None of those files are in M11.
7. **Camera calibration.** The positioning notes say `calibration.py` and `damier_A4_25mm.pdf` are ready. They are not in the folder. Focal length error was measured at about 2 m.
8. **Angle correction.** The same notes say gimbal yaw can be wrong by 10 to 20 degrees, and that PyCOLMAP recalibration is still to do.
9. **Labeled frames from this drone.** Stock YOLO26m does not detect nests. Public hornet and oak-processionary sets are only a proof of concept.
10. **Live tracking loop.** `infer.py` can call the tracker on a video file. Nothing reads the drone stream at about 10 frames per second and keeps nest IDs during the flight.
11. **Track ID versus geometric nest ID.** ByteTrack IDs and the ray-crossing `nest_id` values are different. Nothing merges them, including across flights by GPS.
12. **Step 1 explanation.** The positioning README mentions `etape1_explication.md`. That file is not in M11.
13. **Map output.** `nests.csv` can be imported into a map tool. No script writes a map file.
