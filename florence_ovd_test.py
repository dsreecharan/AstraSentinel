
import time
import math
import torch

from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
from transformers import (
    AutoProcessor,
    Florence2ForConditionalGeneration
)
from florence_lab import MODEL_ID, REVISION

ROOT = Path(__file__).resolve().parent
TEST_DIR = ROOT / "florence_test_images"
OUTPUT_DIR = ROOT / "florence_ovd_results"

OUTPUT_DIR.mkdir(exist_ok=True)

SIZE = (1280, 720)

CATEGORIES = [
    "tree",
    "building",
    "house",
    "road",
    "grass",
    "field",
    "sky",
    "cloud",
    "water",
    "mountain"
]

device = torch.device("cuda:0")

dtype = (
    torch.bfloat16
    if torch.cuda.is_bf16_supported()
    else torch.float32
)

kw = dict(
    revision=REVISION,
    local_files_only=True,
    trust_remote_code=False
)

print("Loading Florence-2...")
print("GPU:", torch.cuda.get_device_name(0))

processor = AutoProcessor.from_pretrained(
    MODEL_ID, **kw
)

model = Florence2ForConditionalGeneration.from_pretrained(
    MODEL_ID,
    use_safetensors=True,
    dtype=dtype,
    **kw
).to(device).eval()

def detect(image, task, query=""):

    inputs = processor(
        text=task + query,
        images=image,
        return_tensors="pt"
    )

    inputs = {
        k: v.to(device=device, dtype=dtype)
        if v.is_floating_point()
        else v.to(device)
        for k, v in inputs.items()
    }

    torch.cuda.synchronize()
    start = time.perf_counter()

    with torch.inference_mode():
        ids = model.generate(
            **inputs,
            max_new_tokens=256,
            num_beams=1,
            do_sample=False
        )

    raw = processor.batch_decode(
        ids,
        skip_special_tokens=False
    )[0]

    parsed = processor.post_process_generation(
        raw,
        task=task,
        image_size=image.size
    )[task]

    torch.cuda.synchronize()

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return parsed, elapsed


def valid_box(box):

    return (
        len(box) == 4
        and all(math.isfinite(v) for v in box)
        and 0 <= box[0] < box[2] <= SIZE[0]
        and 0 <= box[1] < box[3] <= SIZE[1]
    )


files = sorted(
    p for p in TEST_DIR.iterdir()
    if p.suffix.lower() in {
        ".jpg", ".jpeg", ".png", ".webp"
    }
)

if not files:
    raise SystemExit("No test images found.")

with Image.open(files[0]) as source:
    warmup = ImageOps.pad(
        source.convert("RGB"), SIZE
    )

detect(warmup, "<OD>")

torch.cuda.reset_peak_memory_stats()

for path in files:

    with Image.open(path) as source:
        image = ImageOps.pad(
            ImageOps.exif_transpose(
                source
            ).convert("RGB"),
            SIZE
        )

    print("\n" + "=" * 65)
    print("IMAGE:", path.name)
    print("=" * 65)

    # Generic object detection baseline

    baseline, elapsed = detect(
        image, "<OD>"
    )

    print("Generic OD:", baseline)
    print("OD latency:", round(elapsed, 2), "ms")

    # Targeted environmental detection

    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)

    total = 0
    total_ms = 0

    for category in CATEGORIES:

        result, elapsed = detect(
            image,
            "<OPEN_VOCABULARY_DETECTION>",
            category
        )

        boxes = result.get("bboxes", [])

        labels = result.get(
            "bboxes_labels",
            result.get("labels", [])
        )

        valid_count = 0

        for i, box in enumerate(boxes):

            if not valid_box(box):
                continue

            label = (
                str(labels[i])
                if i < len(labels)
                else "unlabelled"
            )

            draw.rectangle(
                box,
                outline="#C084FC",
                width=4
            )

            draw.text(
                (box[0] + 5, box[1] + 5),
                category + ": " + label,
                fill="#C084FC",
                stroke_width=2,
                stroke_fill="black"
            )

            valid_count += 1

        total += valid_count
        total_ms += elapsed

        print(
            f"{category:12s} | "
            f"Boxes: {valid_count:3d} | "
            f"{elapsed:7.2f} ms | "
            f"Labels: {labels} | "
            f"Polygons: "
            f"{len(result.get('polygons', []))}"
        )

    destination = (
        OUTPUT_DIR / (path.stem + "_OVD.jpg")
    )

    annotated.save(destination)

    print("\nTotal candidate boxes:", total)
    print("Combined OVD time:", round(total_ms, 2), "ms")
    print("Saved:", destination.name)

print("\n" + "=" * 65)
print("BENCHMARK COMPLETED")
print(
    "Peak VRAM:",
    round(
        torch.cuda.max_memory_allocated()
        / 1024**2, 2
    ),
    "MiB"
)

print("Results:", OUTPUT_DIR)
print("All detections require manual verification.")
