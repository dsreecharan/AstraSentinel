# MK-II v2 — synthetic model evaluation

Keep the existing live console and MK-II inspector unchanged. This lab only accepts generated fictional fixtures, not photos, recordings, streams or directories. It evaluates six artificial positives and one negative, plus optional OCR on known ground-truth crops. No recognition history or exports. Synthetic scores are not real-road accuracy.

From the existing environment:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv\Scripts\python.exe plate_model_lab.py --ocr
.venv\Scripts\python.exe plate_model_lab.py --world
```

The baseline uses the existing model and settings. Model initialization and warm-up are separated from timed cases. A match requires IoU >= .5; duplicate and nonmatching boxes count as false positives. Precision and recall are undefined when their denominators are zero.

A local, trusted, Ultralytics-compatible single-class detector checkpoint can be evaluated using the optional --weights and --trust-weights flags. No third-party checkpoint is bundled, downloaded or endorsed. Review license, provenance, output classes and compatibility before using any weights; untrusted PyTorch files can execute code. The Qualcomm model card describes a UAE-specific detector with character and emirate classes, not a verified drop-in single-class locator. Do not assume that its export is compatible with this harness.

No new packages required. Tesseract must be on PATH for --ocr. Florence-2 and other VLMs are deferred until baseline metrics are available. This is not a real-world deployment or registration collection feature.
