"""Offline text-region experiment on generated fictional signs only."""
import argparse
from dataclasses import dataclass
from math import isfinite
from statistics import median
import time

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from florence_lab import MODEL_ID, REVISION

TASK = '<OCR_WITH_REGION>'


@dataclass(frozen=True)
class Case:
    name: str
    image: Image.Image
    box: tuple | None
    text: str | None


def fixtures():
    # Single words avoid conflating line/word segmentation with localization.
    for name, word, font_size, position, angle, light, blur in (
        ('clean', 'DEMO', 80, (180, 220), 0, 1, 0),
        ('smaller', 'SAMPLE', 40, (650, 120), 0, 1, 0),
        ('tilted', 'TEST', 60, (390, 360), 15, 1, 0),
        ('dim', 'LAB', 50, (120, 390), 0, .5, 0),
        ('blurred', 'EXAMPLE', 48, (500, 240), 0, 1, 1.5),
        ('tiny', 'DEMO', 12, (800, 420), 0, 1, 0),
    ):
        font = None
        for face in ('arial.ttf', 'DejaVuSans.ttf'):
            try:
                font = ImageFont.truetype(face, font_size)
                break
            except OSError:
                pass
        if font is None:
            raise RuntimeError('Arial or DejaVu Sans required for reproducible font sizes')
        mask = Image.new('L', (700, 180))
        ImageDraw.Draw(mask).text((350, 90), word, font=font, fill=255, anchor='mm')
        mask = mask.crop(mask.getbbox())
        if angle:
            mask = mask.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
        img = Image.new('RGB', (1000, 600), '#344452')
        x, y = position
        w, h = mask.size
        ImageDraw.Draw(img).rectangle((x-12, y-12, x+w+12, y+h+12), fill='#f2eedb')
        img.paste('#101010', (x, y, x+w, y+h), mask)
        a, b, c, d = mask.getbbox()
        if light != 1:
            img = ImageEnhance.Brightness(img).enhance(light)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        yield Case(name, img, (x+a, y+b, x+c, y+d), word)
    img = Image.new('RGB', (1000, 600), '#344452')
    ImageDraw.Draw(img).rectangle((250, 200, 650, 300), fill='#f2eedb')
    yield Case('negative', img, None, None)


def regions(parsed, size):
    """Reject malformed output; convert valid quads to clipped axis-aligned boxes."""
    if not isinstance(parsed, dict):
        raise ValueError('Expected parsed OCR-region dictionary')
    quads, labels = parsed.get('quad_boxes'), parsed.get('labels')
    if not isinstance(quads, list) or not isinstance(labels, list) or len(quads) != len(labels):
        raise ValueError('Invalid OCR-region output schema')
    w, h = size
    valid, rejected = [], 0
    for q, label in zip(quads, labels):
        if (not isinstance(q, (list, tuple)) or len(q) != 8 or
            not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and isfinite(v) for v in q) or
            not isinstance(label, str) or not label.strip()):
            rejected += 1
            continue
        xs, ys = q[::2], q[1::2]
        box = (max(0., min(w, min(xs))), max(0., min(h, min(ys))),
               max(0., min(w, max(xs))), max(0., min(h, max(ys))))
        if box[2] <= box[0] or box[3] <= box[1]:
            rejected += 1
            continue
        valid.append((box, label))
    return valid, rejected


def iou(a, b):
    inter = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    area = (a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter
    return inter/area if area > 0 else 0.


def score(box, expected, predictions, rejected=0):
    # Geometry alone selects the match; text is evaluated separately.
    matches = [(iou(box, b), label) for b, label in predictions] if box is not None else []
    best, label = max(matches, key=lambda item: item[0], default=(0., ''))
    tp = int(box is not None and best >= .5)
    exact = int(bool(tp) and ' '.join(label.upper().split()) == expected)
    return tp, len(predictions)-tp+rejected, int(box is not None)-tp, best, exact


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu', action='store_true', help='Explicit CPU evaluation')
    args = parser.parse_args()
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    if not args.cpu and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; select --cpu explicitly.')
    device = torch.device('cpu' if args.cpu else 'cuda:0')
    dtype = torch.bfloat16 if device.type == 'cuda' and torch.cuda.is_bf16_supported() else torch.float32
    kw = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
    start = time.perf_counter()
    processor = AutoProcessor.from_pretrained(MODEL_ID, **kw)
    model = Florence2ForConditionalGeneration.from_pretrained(
        MODEL_ID, use_safetensors=True, dtype=dtype, **kw).to(device).eval()

    def sync():
        if device.type == 'cuda':
            torch.cuda.synchronize(device)

    def infer(image):
        inputs = processor(text=TASK, images=image, return_tensors='pt')
        inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point()
                  else v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            ids = model.generate(**inputs, max_new_tokens=128, num_beams=1, do_sample=False)
        raw = processor.batch_decode(ids, skip_special_tokens=False)[0]
        parsed = processor.post_process_generation(raw, task=TASK, image_size=image.size)
        return regions(parsed.get(TASK), image.size)

    cases = list(fixtures())
    infer(cases[0].image)
    sync()
    print(f'{MODEL_ID} {REVISION} | {device} {dtype}', flush=True)
    print(f'Initialization and warm-up: {time.perf_counter()-start:.2f}s', flush=True)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    print('Generated fictional signs only; text-region boxes, not plate boundaries.')
    rows, times = [], []
    for case in cases:
        sync()
        start = time.perf_counter()
        predictions, rejected = infer(case.image)
        sync()
        ms = (time.perf_counter()-start)*1000
        row = score(case.box, case.text, predictions, rejected)
        rows.append(row)
        times.append(ms)
        print(f'{case.name:10} regions={len(predictions)} invalid={rejected} '
              f'IoU={row[3]:.3f} TP={row[0]} FP={row[1]} FN={row[2]} '
              f'exact_localized={row[4]} {ms:.1f} ms', flush=True)
    tp, fp, fn, _, exact = map(sum, zip(*rows))
    precision = f'{tp/(tp+fp):.1%}' if tp+fp else 'n/a'
    recall = f'{tp/(tp+fn):.1%}' if tp+fn else 'n/a'
    print(f'Synthetic summary: TP={tp} FP={fp} FN={fn} precision={precision} '
          f'recall={recall} exact_localized={exact}/{tp+fn} median={median(times):.1f} ms')
    if device.type == 'cuda':
        print(f'PyTorch peak allocated={torch.cuda.max_memory_allocated(device)/1024**2:.1f} MiB '
              f'reserved={torch.cuda.max_memory_reserved(device)/1024**2:.1f} MiB')
    print('No plate-boundary or field accuracy claims.')


if __name__ == '__main__':
    main()
