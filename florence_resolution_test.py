
import time
import torch

from pathlib import Path
from statistics import median
from PIL import Image, ImageOps
from transformers import (
    AutoProcessor,
    Florence2ForConditionalGeneration
)
from florence_lab import MODEL_ID, REVISION

# ==========================================
# CONFIGURATION
# ==========================================

TEST_DIR = Path(__file__).resolve().parent / "florence_test_images"

RESOLUTIONS = [
    (64, 36),
    (320, 180),
    (640, 360),
    (1280, 720)
]

ALLOWED = {
    "tree", "trees",
    "building", "buildings",
    "house", "houses",
    "grass", "field",
    "road", "street",
    "sky", "cloud", "clouds",
    "water", "lake", "river",
    "mountain", "mountains"
}

REPETITIONS = 3
TASK = "<OD>"

# ==========================================
# GPU INITIALIZATION
# ==========================================

if not torch.cuda.is_available():
    raise RuntimeError("CUDA is unavailable.")

device = torch.device("cuda:0")

dtype = (
    torch.bfloat16
    if torch.cuda.is_bf16_supported()
    else torch.float32
)

print("GPU:", torch.cuda.get_device_name(0))
print("Device:", device)
print("Precision:", dtype)
print("Model:", MODEL_ID)
print("Revision:", REVISION)

# ==========================================
# LOAD CACHED FLORENCE-2 MODEL
# ==========================================

kw = dict(
    revision=REVISION,
    local_files_only=True,
    trust_remote_code=False
)

print("\nLoading Florence-2...")

processor = AutoProcessor.from_pretrained(
    MODEL_ID,
    **kw
)

model = Florence2ForConditionalGeneration.from_pretrained(
    MODEL_ID,
    use_safetensors=True,
    dtype=dtype,
    **kw
).to(device).eval()

# ==========================================
# DETECTION FUNCTION
# ==========================================

def detect(image):

    inputs = processor(
        text=TASK,
        images=image,
        return_tensors="pt"
    )

    inputs = {
        k: v.to(device=device, dtype=dtype)
        if v.is_floating_point()
        else v.to(device)
        for k, v in inputs.items()
    }

    with torch.inference_mode():
        ids = model.generate(
            **inputs,
            max_new_tokens=128,
            num_beams=1,
            do_sample=False
        )

    raw = processor.batch_decode(
        ids,
        skip_special_tokens=False
    )[0]

    return processor.post_process_generation(
        raw,
        task=TASK,
        image_size=image.size
    )[TASK]

# ==========================================
# LOAD TEST IMAGES
# ==========================================

files = sorted(
    p for p in TEST_DIR.iterdir()
    if p.suffix.lower() in {
        ".jpg", ".jpeg", ".png", ".webp"
    }
)

if not files:
    raise SystemExit("No test images found.")

print("\nImages found:", len(files))

for path in files:
    print(" -", path.name)

# ==========================================
# MODEL WARM-UP
# ==========================================

print("\nWarming up model...")

with Image.open(files[0]) as source:
    warmup = ImageOps.pad(
        ImageOps.exif_transpose(source).convert("RGB"),
        (1280, 720)
    )

detect(warmup)
torch.cuda.synchronize()

print("Warm-up completed.")

# ==========================================
# BENCHMARK
# ==========================================

summary = {
    size: {
        "latencies": [],
        "raw": 0,
        "allowed": 0,
        "peak_vram": 0
    }
    for size in RESOLUTIONS
}

for path in files:

    with Image.open(path) as source:
        original = ImageOps.pad(
            ImageOps.exif_transpose(source).convert("RGB"),
            (1280, 720)
        )

    print("\n" + "=" * 70)
    print("IMAGE:", path.name)
    print("=" * 70)

    for size in RESOLUTIONS:

        image = original.resize(
            size,
            Image.Resampling.BOX
        )

        timings = []
        torch.cuda.reset_peak_memory_stats()

        for _ in range(REPETITIONS):

            torch.cuda.synchronize()
            start = time.perf_counter()

            result = detect(image)

            torch.cuda.synchronize()

            timings.append(
                (time.perf_counter() - start) * 1000
            )

        labels = result["labels"]

        accepted = [
            label for label in labels
            if label.strip().lower() in ALLOWED
        ]

        rejected = [
            label for label in labels
            if label.strip().lower() not in ALLOWED
        ]

        latency = median(timings)

        vram = (
            torch.cuda.max_memory_allocated()
            / 1024**2
        )

        summary[size]["latencies"].extend(timings)
        summary[size]["raw"] += len(labels)
        summary[size]["allowed"] += len(accepted)

        summary[size]["peak_vram"] = max(
            summary[size]["peak_vram"],
            vram
        )

        print("\nResolution:", size)
        print("Median inference:", round(latency, 2), "ms")
        print("Raw candidates:", len(labels))
        print("Raw labels:", labels)
        print("Allowed labels:", accepted)
        print("Rejected labels:", rejected)
        print("Peak VRAM:", round(vram, 2), "MiB")

# ==========================================
# FINAL SUMMARY
# ==========================================

print("\n" + "=" * 70)
print("FLORENCE-2 RESOLUTION BENCHMARK SUMMARY")
print("=" * 70)

for size, data in summary.items():

    print(f"\nResolution: {size[0]} x {size[1]}")
    print(
        "Median inference:",
        round(median(data["latencies"]), 2),
        "ms"
    )
    print("Total raw candidates:", data["raw"])
    print("Total allowed labels:", data["allowed"])
    print(
        "Peak VRAM:",
        round(data["peak_vram"], 2),
        "MiB"
    )

print("\nBenchmark completed successfully.")
print("Offline environmental image testing only.")
