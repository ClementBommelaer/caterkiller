# Online datasets

Checked on 27 December 2026. None of the public labeled sets below is a pine processionary nest set from a Mavic 2. They can prove the training and inference scripts. A model for this project still needs boxes drawn on frames from this drone.

## Usable now as a proof of concept

| Dataset | What it contains | Why it helps | Limit |
| --- | --- | --- | --- |
| [ylh-nest-detection](https://universe.roboflow.com/mareeb-students-kennesaw-edu/ylh-nest-detection) | 4,076 images, version 2. Classes include `ylh_nest`. CC BY 4.0. Roboflow offers a YOLO26 export. Split 2,875 / 795 / 406. | Labeled nest boxes, downloadable, already in a YOLO layout. | Yellow-legged hornet nests, not pine processionary nests. |
| [Velu Detect](https://universe.roboflow.com/vespavelutina/velu-detect) | Version 7 has 16,167 images. Classes include `Nest` and `Nest false`. CC BY 4.0. YOLO26 export is offered. | Larger nest / not-nest set, useful to test false boxes. | Hornet and wasp nests. Later versions are augmented, so the raw image count is smaller than 16,167. |
| [EPR_Nest](https://universe.roboflow.com/wurdataset/epr_nest) | 121 images, one class `EPR-Nest`, MIT. The preview image is an oak processionary nest. | Closest public labeled processionary-nest set found. Small enough for a short training smoke test. | 121 images is too few to train the flight model. The page does not name the species in text; the preview does. |

Roboflow downloads need a free Roboflow account. Export YOLO26, then remap the nest class to `0` and point `detection/data/nests.yaml` at the folder.

## Useful, but not a training set

| Source | What is public | Use |
| --- | --- | --- |
| [Garcia et al., NeoBiota 2023](https://doi.org/10.3897/neobiota.84.95692) | Paper on UAV detection of *Thaumetopoea pityocampa* nests. 22,904 images, 2,858 nest views. No image download was found. | Method and pixel-size lessons. Not trainable from the public page. |
| [Jaber, Daher, Asmar 2022](https://doi.org/10.13031/aea.14715) | Describes 1,386 RGB, 514 thermal, and 542 paired pine processionary nest images. No public download was found. | Same species. Ask the authors if the images can be shared. |
| [Gençtürk et al. 2025](https://dergipark.org.tr/en/pub/bsengineering/article/1644650) | 700 aerial images, 86 nests, YOLOv7. The paper says the set is not released. | Reference score only. |
| [Tent counts, France](https://doi.org/10.57745/ZJI3P0) | Tabular nest counts. No images. | Not usable for detection. |
| [Wikimedia, Thaumetopoea pityocampa](https://commons.wikimedia.org/wiki/Category:Thaumetopoea_pityocampa) and [oak processionary nests](https://commons.wikimedia.org/wiki/Category:Thaumetopoea_processionea_(tent)) | Photos, licenses vary by file. No bounding boxes. | Visual reference. Labeling them by hand would still not match this drone, altitude, or season. |
| [odm_mygla_dataset](https://github.com/merkato/odm_mygla_dataset) | 29 DJI Phantom 3 photos with EXIF and XMP. No nests. | Positioning proof of concept only, the set named in the M11 positioning notes. |
| [SDU oak processionary project](https://www.sdu.dk/en/forskning/sduuascenter/researchprojects/drone-based-monitoring-of-oak-processionary-moth) | Project page. Dataset not released at the time of the earlier review. | Watch for a later release. |

## Not suitable

- [PINEPESTIFY](https://universe.roboflow.com/research-vsbxs/pinepestify): pine pests and caterpillars, no nest class.
- VisDrone: aerial people and vehicles. Useful as a small-object benchmark, not as nest training data. License CC BY-NC-SA.
- Hornet3000+ on Kaggle: hornet and wasp bodies, not nests.

## What training still needs

Winter frames from this Mavic 2, white woven nests, several altitudes and angles, plus empty crowns and white clutter as negatives. Split by nest or by tree, not by random frame.
