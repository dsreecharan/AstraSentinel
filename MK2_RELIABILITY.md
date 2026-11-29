# MK-II-C3.1 — Diagnostic reliability audit

C3 user-reported Windows results: 56 tests passed in 2.977s; 22 TP,
8 FP (5 valid hallucinated negative regions, 3 malformed negative
regions), 0 FN, precision 73.3%, recall 100%, exact 22/22,
mean matched IoU .870, median 130.9ms, max 224.2ms, peak allocated
628.5 MiB and reserved 672 MiB. These are generated sign results.

This independent audit reuses all 24 original synthetic scenes and adds
four pairs of ordinary fictional word signs and matching blank controls
(32 scenes total, 26 reference words, 12 negative scenes).
Three identical-input runs per scene (96 timed calls) measure parsed
output repeatability, not independent samples. No correction/filtering,
threshold tuning, training, model downloads, external inputs or exports.
The live detector and earlier tools are unchanged.

```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv-vlm\Scripts\python.exe reliability_lab.py
```

Expected 64 tests (56+8), pending Windows validation. Each group reports
valid and malformed regions separately; both are penalized as FP if
unmatched. Empty outputs are counted even on positives, where missed
references remain FN. Geometry matching uses the unchanged C3 method.
The whole-schema failure behavior remains fail-fast. The exact parsed
signature includes region order and text; repeatability does not imply
correctness. Group totals contain repeated references and must not be
interpreted as independent dataset observations. No real vehicle or
plate-boundary accuracy claims.
