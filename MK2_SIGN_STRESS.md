# MK-II-C3 — Synthetic sign stress benchmark

The C2 workstation run passed 48 unit tests and returned 6 TP, 1 FP
(one rejected malformed negative region), 0 FN, 6/6 exact localized
fictional words, median 131.1 ms, peak allocated 628.5 MiB and reserved
672 MiB. This is a user-reported run, not a field benchmark.

C3 adds a separate offline experiment: 24 scenes, 16 positive scenes
with 22 word targets, and eight no-text negatives. It covers fonts,
contrast, size, rotation, projective distortion, defocus, horizontal
blur, clutter, multiple regions and repeated words. Images are generated
in memory; there are no external image, video or stream inputs, downloads,
exports or changes to live application behavior.

Run in CMD from the repository root:
```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv-vlm\Scripts\python.exe sign_stress_lab.py
```

Expected unit test count 56 (48 + 8); Windows execution pending. The
existing pinned Florence-2 cache and environments are reused. The token
budget increases from 128 to 256 for multi-region cases. Font availability
and rasterization vary by operating system.

Ground truth is pre-blur text ink extent, not sign or plate boundaries.
Matching maximizes the number of geometry matches at IoU >= 0.5; ties
are deterministic but not optimized for text accuracy or total IoU.
Exact text is scored separately, case/whitespace normalized. Every extra
valid prediction and rejected malformed region is counted as FP. A
malformed whole output schema stops the run rather than being treated as
an empty prediction. Negative valid and rejected region counts are also
reported separately. No inference error is hidden. Timings exclude
initialization and one warm-up, include preprocessing and postprocessing,
and synchronize CUDA. Peak memory is PyTorch memory, not total GPU usage.

This is an exploratory synthetic benchmark, not a representative dataset
or a deployment-ready detector. Do not infer real-world registration
recognition or plate-boundary localization performance from it. The live
vehicle detector, MK-II inspector and previous benchmark remain unchanged.
