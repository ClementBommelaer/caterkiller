# GPU training and inference image for the RTX 50 laptop.
# CUDA 12.8+ is required for Blackwell. This base image ships a CUDA 12.8 PyTorch build.
FROM pytorch/pytorch:2.7.1-cuda12.8-cudnn9-runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MLFLOW_TRACKING_URI=sqlite:////workspace/outputs/mlflow/mlflow.db \
    MLFLOW_EXPERIMENT_NAME=caterkiller-nests

WORKDIR /workspace

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /workspace/requirements.txt
RUN pip install --no-cache-dir -r /workspace/requirements.txt

COPY detection /workspace/detection
COPY positioning /workspace/positioning
COPY docs /workspace/docs

CMD ["python", "detection/train.py", "--help"]
