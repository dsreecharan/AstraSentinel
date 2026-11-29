
import torch
import time

from PIL import Image, ImageDraw
from pathlib import Path
from transformers import (
    AutoProcessor,
    Florence2ForConditionalGeneration
)
from florence_lab import MODEL_ID, REVISION
from plate_inspection import synthetic_scene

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

processor = AutoProcessor.from_pretrained(
    MODEL_ID, **kw
)

model = Florence2ForConditionalGeneration.from_pretrained(
    MODEL_ID,
    use_safetensors=True,
    dtype=dtype,
    **kw
).to(device).eval()

image, expected = synthetic_scene()

task = "<OPEN_VOCABULARY_DETECTION>"

def iou(a, b):
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    intersection = (
        max(0, x2-x1) * max(0, y2-y1)
    )

    area_a = (a[2]-a[0]) * (a[3]-a[1])
    area_b = (b[2]-b[0]) * (b[3]-b[1])

    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0

def detect(image, query):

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
            max_new_tokens=128,
            num_beams=1,
            do_sample=False
        )

    raw = processor.batch_decode(
        ids,
        skip_special_tokens=False
    )[0]

    result = processor.post_process_generation(
        raw,
        task=task,
        image_size=image.size
    )[task]

    torch.cuda.synchronize()

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return result, elapsed

output = Path("florence_plate_results")
output.mkdir(exist_ok=True)

queries = [
    "license plate",
    "number plate",
    "vehicle registration plate"
]

print("Expected box:", expected)

for index, query in enumerate(queries):

    result, elapsed = detect(image, query)

    boxes = result.get("bboxes", [])

    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)

    draw.rectangle(
        expected,
        outline="green",
        width=5
    )

    print("\nPrompt:", query)
    print("Latency:", round(elapsed, 2), "ms")
    print("Candidates:", len(boxes))

    for box in boxes:

        score = iou(box, expected)

        print("Detected box:", box)
        print("IoU:", round(score, 4))

        draw.rectangle(
            box,
            outline="#C084FC",
            width=4
        )

    annotated.save(
        output / f"plate_test_{index+1}.png"
    )

# Negative control: no plate present
negative = Image.new(
    "RGB", image.size, "#667788"
)

print("\nNEGATIVE CONTROL")

for query in queries:
    result, elapsed = detect(negative, query)

    print(
        query,
        "| False candidates:",
        len(result.get("bboxes", []))
    )

print("\nTesting completed.")
print("Results:", output.resolve())
