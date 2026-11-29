"""Diagnostic comparison of word regions and complete fictional sign objects.

Generated ordinary signs only. No external inputs, vehicle imagery, object
detector training, corrections, camera, stream, or persistent exports.
"""
import argparse
from dataclasses import dataclass
from statistics import median
import time

from PIL import Image, ImageDraw
from florence_lab import MODEL_ID, REVISION
from text_region_lab import TASK, regions, iou
from sign_stress_lab import make_mask


@dataclass(frozen=True)
class Case:
    name: str
    image: Image.Image
    object_box: tuple | None
    text_box: tuple | None
    word: str | None


def fixtures():
    # Canvas geometry deliberately differs from text geometry.
    for name, shape, box, word, size, offset in (
        ('square', 'rect', (100, 80, 380, 360), 'ART', 65, (0, 0)),
        ('circle', 'ellipse', (530, 100, 850, 420), 'PARK', 52, (0, 0)),
        ('tall', 'rect', (100, 70, 350, 490), 'CAFE', 55, (0, -100)),
        ('wide', 'rect', (420, 200, 900, 410), 'LIBRARY', 50, (0, 0)),
        ('offset', 'rect', (100, 100, 480, 430), 'GARDEN', 42, (0, 90)),
        ('large_margin', 'rect', (400, 70, 920, 530), 'HALL', 32, (0, 0)),
        ('small_sign', 'rect', (710, 380, 890, 530), 'LAB', 34, (0, 0)),
        ('rounded', 'rounded', (140, 150, 540, 440), 'STUDIO', 48, (0, 0)),
        ('blank_square', 'rect', (90, 100, 400, 410), None, 0, (0, 0)),
        ('blank_circle', 'ellipse', (510, 120, 850, 460), None, 0, (0, 0)),
        ('empty_canvas', None, None, None, 0, (0, 0)),
        ('no_sign_shapes', None, None, None, 0, (0, 0)),
    ):
        image = Image.new('RGB', (1000, 600), '#344452')
        draw = ImageDraw.Draw(image)
        if name == 'no_sign_shapes':
            for x in range(100, 850, 120):
                draw.line((x, 100, x+30, 500), fill='#8799a5', width=8)
        text_box = None
        if box is not None:
            x1, y1, x2, y2 = box
            # Pillow drawing uses inclusive endpoints; reference uses half-open bounds.
            bounds = (x1, y1, x2-1, y2-1)
            if shape == 'ellipse':
                draw.ellipse(bounds, fill='#e9e5d8')
            elif shape == 'rounded':
                draw.rounded_rectangle(bounds, radius=38, fill='#e9e5d8')
            else:
                draw.rectangle(bounds, fill='#e9e5d8')
            if word:
                mask = make_mask(word, size)
                w, h = mask.size
                x = (x1+x2-w)//2 + offset[0]
                y = (y1+y2-h)//2 + offset[1]
                if not (x1 <= x < x+w <= x2 and y1 <= y < y+h <= y2):
                    raise ValueError('Text outside object bounds: ' + name)
                image.paste('#151515', (x,y,x+w,y+h), mask)
                text_box = (x,y,x+w,y+h)
        yield Case(name,image,box,text_box,word)


def audit(case, predictions, rejected):
    # Match to word geometry only; evaluate that same prediction against object.
    matched = max(predictions, key=lambda p: iou(case.text_box,p[0]), default=None) if case.text_box else None
    text_iou = iou(case.text_box, matched[0]) if matched else None
    object_iou = iou(case.object_box, matched[0]) if matched else None
    text_hit = int(text_iou is not None and text_iou >= .5)
    exact = int(bool(text_hit) and ' '.join(matched[1].upper().split()) == case.word)
    boundary_hit = int(bool(text_hit) and object_iou >= .5)
    return dict(text_iou=text_iou, object_iou=object_iou,
                text_hit=text_hit, exact=exact, boundary_hit=boundary_hit,
                valid=len(predictions), invalid=rejected,
                fp=len(predictions)-text_hit+rejected,
                fn=int(case.text_box is not None)-text_hit)


def mean_or_na(values):
    values = [v for v in values if v is not None]
    return f'{sum(values)/len(values):.3f}' if values else 'n/a'


def fmt(value):
    return 'n/a' if value is None else f'{value:.3f}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu', action='store_true')
    args = parser.parse_args()
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    if not args.cpu and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; select --cpu explicitly')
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
        inputs = {k:v.to(device=device,dtype=dtype) if v.is_floating_point()
                  else v.to(device) for k,v in inputs.items()}
        with torch.inference_mode():
            ids = model.generate(**inputs,max_new_tokens=256,num_beams=1,do_sample=False)
        raw = processor.batch_decode(ids,skip_special_tokens=False)[0]
        parsed = processor.post_process_generation(raw,task=TASK,image_size=image.size)
        return regions(parsed.get(TASK),image.size)
    cases = list(fixtures())
    infer(cases[0].image)
    sync()
    print(f'{MODEL_ID} {REVISION} | {device} {dtype}',flush=True)
    print(f'Initialization + warm-up: {time.perf_counter()-start:.2f}s',flush=True)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    print('Diagnostic only: same predicted word box compared with two different references.')
    rows,times = [],[]
    for case in cases:
        sync()
        start = time.perf_counter()
        preds,invalid = infer(case.image)
        sync()
        ms = (time.perf_counter()-start)*1000
        row = audit(case,preds,invalid)
        rows.append(row)
        times.append(ms)
        print(f'{case.name:18} object={int(case.object_box is not None)} '
              f'text={int(case.text_box is not None)} valid={row["valid"]} invalid={invalid} '
              f'text_IoU={fmt(row["text_iou"])} object_IoU={fmt(row["object_iou"])} '
              f'text_hit={row["text_hit"]} exact={row["exact"]} '
              f'boundary_hit={row["boundary_hit"]} FP={row["fp"]} FN={row["fn"]} {ms:.1f} ms',
              flush=True)
    positives = [r for c,r in zip(cases,rows) if c.text_box is not None]
    negatives = [r for c,r in zip(cases,rows) if c.text_box is None]
    hits = [r for r in positives if r['text_hit']]
    print(f'Text scenes={len(positives)} text_hits={len(hits)} '
          f'exact={sum(r["exact"] for r in positives)}/{len(positives)} '
          f'boundary_hits_on_text_scenes={sum(r["boundary_hit"] for r in positives)}/{len(positives)}')
    print(f'Among matched words: mean_text_IoU={mean_or_na([r["text_iou"] for r in hits])} '
          f'mean_same_box_object_IoU={mean_or_na([r["object_iou"] for r in hits])}')
    print(f'Text-free scenes={len(negatives)} valid={sum(r["valid"] for r in negatives)} '
          f'invalid={sum(r["invalid"] for r in negatives)}')
    print(f'All scenes: FP={sum(r["fp"] for r in rows)} FN={sum(r["fn"] for r in rows)} '
          f'median={median(times):.1f} ms max={max(times):.1f} ms')
    if device.type == 'cuda':
        print(f'PyTorch peak allocated={torch.cuda.max_memory_allocated(device)/1024**2:.1f} MiB '
              f'reserved={torch.cuda.max_memory_reserved(device)/1024**2:.1f} MiB')
    print('Word-region output is not an object detector. No vehicle or field accuracy claims.')


if __name__ == '__main__':
    main()
