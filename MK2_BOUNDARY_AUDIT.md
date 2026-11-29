# MK-II-C4 — Fictional sign boundary audit

C3.1 user-reported results: 64 tests passed in 3.167 seconds;
32 scenes, 96 repeated calls, 78 TP, 36 FP (27 valid negative
regions and 9 malformed), 0 FN, 78/78 exact localized words.
All 36 negative calls produced errors, and parsed outputs were
repeatable on 32/32 scenes. Median 139.2 ms, peak allocated
628.5 MiB. These repeated observations are not independent samples.

C4 is a diagnostic audit of the distinction between word coordinates
and complete object bounds. It uses 12 in-memory ordinary fictional
sign scenes: eight word-bearing signs, two blank signs, two scenes
without signs. No plate/vehicle imagery, external files, streams,
training, filtering, or exports. The existing live application is
unchanged.

```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv-vlm\Scripts\python.exe boundary_audit_lab.py
```

Expected 72 unit tests (64+8), pending Windows execution.
The same pinned offline model and dependencies are reused.

The candidate with highest word IoU is scored against the word
reference and against the full axis-aligned object reference.
A boundary hit requires a word hit and object IoU >= 0.5.
This is a deliberately diagnostic comparison, not a dedicated
object detector benchmark. Blank signs have object bounds but
no word target, so object IoU is not reported for them. All
unexpected or malformed text outputs count as false positives.
Matched-word IoU means exclude missed words; hit counts include
all positive scenes. Timings exclude initialization and warm-up,
include preprocessing and postprocessing, and synchronize CUDA.

A result cannot establish physical license plate localization or
field accuracy. The prior physical plate detector objective remains
unresolved; this experiment documents why word boxes cannot simply
be treated as physical object bounds.
