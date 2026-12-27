.PHONY: mlflow train-local train-docker infer check

mlflow:
	docker compose up -d mlflow

train-local:
	python detection/train.py --data data/datasets/epr_nest_boxes/data.yaml --epochs 20 --name yolo26m-nests

train-docker:
	docker compose run --rm train

infer:
	python detection/infer.py --source $(SOURCE) --weights outputs/train/yolo26m-nests/weights/best.pt --out outputs/infer

check:
	python detection/check_dataset.py --root data/datasets/nests
