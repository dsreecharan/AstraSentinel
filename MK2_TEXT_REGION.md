# MK-II-C2 — Synthetic text-region experiment

This isolated experiment tests the existing cached Florence-2 base model with
`<OCR_WITH_REGION>` on six generated single-word fictional signs and one
blank negative. It does not accept files, video, camera or network streams.
It does not change the live console, plate inspector, OCR benchmark or
dependencies. No downloads, raw output exports or saved images.

From the existing CMD in D:\FlightMonitor, with other GPU apps closed:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv-vlm\Scripts\python.exe text_region_lab.py
```

Expected test count: 48 (41 existing + 7 new), pending execution on Windows.
The unit tests do not run model inference. Use --cpu only for explicit CPU tests.
The model is loaded from its existing pinned cache with remote code disabled.

Model output quadrilaterals are converted to clipped axis-aligned rectangles
and compared with rendered text ink bounds before blur, not the sign boundary.
At IoU >= 0.5 a single geometric match counts as a TP, other predictions
(including rejected malformed regions) count as FP, and unmatched reference
regions count as FN. Exact text on the geometric match is evaluated separately.
Negative has no target. Initialization and one warm-up are excluded from
synchronized timings; PyTorch peak memory includes loaded weights.
Single-word fixtures avoid word/line splitting ambiguity. Fonts can differ
between platforms; no claim of cross-platform pixel equivalence.

The prior plate-boundary benchmark and this text-region benchmark have
different targets and cannot be compared as equivalent recall measurements.
This synthetic-only experiment does not establish plate localization,
recognition on actual vehicles, or real-world accuracy. See the
[model card](https://huggingface.co/florence-community/Florence-2-base)
for task schema.
