# MK-II-C5 — Laboratory validation and disposition

## Decision

The controlled MK-II research laboratory has completed its planned diagnostic
experiments. The original physical number plate localization objective has
**not** been achieved. No model is approved for live registration recognition.
This checkpoint preserves negative findings rather than treating unit-test
success or word recognition as proof of a working physical detector.

All results below are transcribed from the developer's Windows console logs,
not independently rerun by the report author. Raw logs are not included.
The live application, prior branches, model weights and environments are
unchanged by this documentation-only checkpoint.

## Environment

Windows; NVIDIA GeForce RTX 5050 Laptop GPU, 8151 MiB reported total VRAM.
Main environment PyTorch 2.11.0+cu128, CUDA runtime 12.8, CUDA available.
Both virtual environments passed pip check before C2.
Florence-2: florence-community/Florence-2-base revision 00921df,
native Transformers, local cached safetensors, CUDA BF16.
Tesseract and Florence run in the existing controlled laboratories.

## Verified workstation evidence

| Stage | Commit | Unit tests | Model experiment |
|---|---|---|---|
| C1 | b6f45f9 | 41/41, 3.734 s | YOLO-World 0/6 fictional plate targets; known-crop OCR comparison |
| C2 | 50f7c59 | 48/48, 2.694 s | Seven fictional sign scenes |
| C3 | 4afe94d | 56/56, 2.977 s | 24 generated sign scenes |
| C3.1 | d564a7b | 64/64, 3.167 s | 32 scenes, three repeated runs each |
| C4 | f23d5dc | 72/72, 3.163 s | 12 fictional object/word boundary audit scenes |

### C1: known-crop recognition and original localization

YOLO-World: TP=0, FP=0, FN=6, recall 0%, precision undefined,
median 13.7 ms, initialization plus warm-up 20.34 s.
Known-crop comparison: five eligible fictional crops, one tiny crop rejected.
Tesseract exact 3/5, returned 4/5, CER 28.9%, median 83.9 ms.
Florence exact 5/5, returned 5/5, CER 0%, median 95.1 ms.
Three correct agreements and two abstentions. Agreement is not verification.
These are repeated variants of one fictional string, not a representative
registration dataset. The OCR stages received known ground-truth crops.

### C2 through C4: ordinary fictional signs

| Metric | C2 | C3 | C3.1 | C4 |
|---|---:|---:|---:|---:|
| Unique scenes | 7 | 24 | 32 | 12 |
| Timed inference calls | 7 | 24 | 96 | 12 |
| Word references counted | 6 | 22 | 78 | 8 |
| TP | 6 | 22 | 78 | 8 |
| FP (including malformed) | 1 | 8 | 36 | 4 |
| FN | 0 | 0 | 0 | 0 |
| Precision | 85.7% | 73.3% | 68.4% | 66.7% |
| Recall | 100% | 100% | 100% | 100% |
| Exact localized words | 6/6 | 22/22 | 78/78 | 8/8 |
| Median ms | 131.1 | 130.9 | 139.2 | 139.7 |
| Peak allocated MiB | 628.5 | 628.5 | 628.5 | 628.5 |
| Peak reserved MiB | 672 | 672 | 672 | 672 |

C3 mean matched text IoU .870. C3.1: 27 geometrically valid false
regions and nine malformed ones; zero correct empty outputs across 36
negative calls; parsed outputs repeatable on 32/32 scenes. There are
26 unique reference words in C3.1 before repetition. Repeated calls
are not independent observations. C4: mean matched word IoU .857,
mean same-box full object IoU .060, zero of eight word-bearing scenes
met both word and object IoU >= .5. Four text-free scenes produced
three valid false regions and one malformed one. Blank-sign object IoU
was not evaluated. C4 is not a dedicated object detector test.
Datasets, target geometry and repetition differ, so do not pool results
or interpret cross-stage precision as model degradation.

## Acceptance matrix

| Requirement | Evidence / criterion | Disposition |
|---|---|---|
| Existing test suite passes | 72/72 at C4 | Pass |
| Cached model executes on CUDA | C2–C4 BF16 runs | Pass |
| Known fictional crop OCR works | Florence 5/5 eligible, Tesseract 3/5 | Demonstrated within scope |
| C3 exploratory word recall >=90% | 100% | Pass |
| C3 exploratory exact localized words >=90% | 22/22 | Pass |
| C3 exploratory mean matched IoU >=.75 | .870 | Pass |
| C3 exploratory median <=200 ms | 130.9 ms | Pass |
| C3 exploratory peak allocated <1 GB | 628.5 MiB | Pass |
| C3 exploratory precision >=90% | 73.3% | Fail |
| Reliable empty output on blank scenes | 0/36 negative calls empty in C3.1 | Fail |
| Word boxes represent complete objects | 0/8 joint boundary hits in C4 | Fail |
| Original physical plate detector | 0/6 original World cases; no validated specialized detector | Unresolved |
| Integrated end-to-end physical recognition | No validated detector-to-OCR run | Not demonstrated |
| Live/field accuracy | Not evaluated by these experiments | Not approved |

## Reproduction and checkpoint verification

In the existing CMD at D:\FlightMonitor, with the live console closed:
```cmd
git status
git log -1 --oneline
.venv\Scripts\python.exe -m unittest discover -v
```

Expected: 72 tests (no new code or unit tests in C5). The earlier
laboratory commands remain in their individual documentation; there is
no need to rerun identical inference experiments just to close this report.
For individual reproduction see MK2_LAB.md, RECOGNITION_LAB.md,
MK2_TEXT_REGION.md, MK2_SIGN_STRESS.md, MK2_RELIABILITY.md,
and MK2_BOUNDARY_AUDIT.md.

## Scope of completion

C5 consolidates controlled component validation and records the missing
end-to-end physical detection result. It is not a successful physical
end-to-end validation. C6 is final local checkpoint verification and
preservation of the branch. No merge into main or MK-III/MK-IV is
required to preserve this evidence.

Recommend keeping the independent inspection and synthetic labs
as experimental tools. Do not integrate the generative text-region
output into live registration recognition, or equate its coordinates
with physical object boundaries. Further repeated runs of the same
fixtures cannot resolve these missing objectives.
