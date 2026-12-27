# Labeling

YOLO26 Medium is the flight detector. A frontier vision model can propose boxes on extracted frames. A person then corrects those boxes and assigns nest IDs. Training uses the corrected labels only.

## Workflow

1. Extract frames from a session, or take stills from the SD card.
2. Ask a frontier vision model to propose nest boxes on each frame.
3. Review every box. Delete false nests. Draw missed nests. Keep one box per nest.
4. Assign a nest ID when the same nest appears on several frames.
5. Export YOLO labels with class `0` named `nest`.
6. Split by nest or by tree. Frames of one nest stay in one split.
7. Train with `detection/train.py`. The run is logged to MLflow.

The frontier model does not run on the drone link. Live detection stays on the laptop with the trained YOLO26 weights.

## What to label

Winter frames from this Mavic 2: white woven nests, several altitudes and angles, empty crowns, and white clutter that is not a nest.
