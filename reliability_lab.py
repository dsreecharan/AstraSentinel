"""Diagnostic-only reliability test on generated ordinary fictional signs.

No external inputs, vehicle scenes, camera, streams, output filtering or exports.
"""
import argparse
from dataclasses import dataclass
from statistics import median
import time

from PIL import Image, ImageDraw
from florence_lab import MODEL_ID, REVISION
from text_region_lab import TASK, regions
from sign_stress_lab import fixtures, score


@dataclass(frozen=True)
class Trial:
    name: str
    image: Image.Image
    targets: tuple
    group: str


def trials():
    for case in fixtures():
        group = 'positive' if case.targets else 'original_negative'
        yield Trial(case.name, case.image, case.targets, group)
    # Paired controls: identical generated layout before adding a single word.
    # Independent of the previous benchmark; no model-guided choice of scenes.
    from sign_stress_lab import make_mask
    for i, (word, bg, fg, x, y) in enumerate((
        ('WELCOME', '#e8e4d8', '#222222', 100, 100),
        ('GARDEN', '#c7d7c0', '#334433', 530, 350),
        ('MUSEUM', '#a9b7c4', '#25354a', 160, 370),
        ('LIBRARY', '#dddddd', '#444444', 600, 130),
    )):
        mask = make_mask(word, 42, 'sans')
        w, h = mask.size
        blank = Image.new('RGB', (1000, 600), '#344452')
        draw = ImageDraw.Draw(blank)
        draw.rectangle((x-15, y-15, x+w+15, y+h+15), fill=bg)
        for j in range(5):
            draw.ellipse((40+j*120, 40, 65+j*120, 65), fill='#778899')
        positive = blank.copy()
        positive.paste(fg, (x, y, x+w, y+h), mask)
        yield Trial(f'pair_{i+1}_text', positive, (((x,y,x+w,y+h), word),), 'paired_positive')
        yield Trial(f'pair_{i+1}_blank', blank, (), 'paired_negative')


def signature(predictions, rejected):
    # Compare actual parsed output, not just whether a region appeared.
    return tuple((tuple(box), label) for box, label in predictions), rejected


def record(targets, predictions, rejected):
    tp, fp, fn, exact, _ = score(targets, predictions, rejected)
    return dict(tp=tp, fp=fp, fn=fn, exact=exact, valid=len(predictions),
                invalid=rejected, any_output=bool(predictions or rejected),
                empty=not bool(predictions or rejected))


def summarize(records):
    return {key: sum(r[key] for r in records) for key in
            ('tp','fp','fn','exact','valid','invalid','any_output','empty')}


def ratio(a, b):
    return f'{a/b:.1%}' if b else 'n/a'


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
        inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point()
                  else v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            ids = model.generate(**inputs, max_new_tokens=256, num_beams=1, do_sample=False)
        raw = processor.batch_decode(ids, skip_special_tokens=False)[0]
        parsed = processor.post_process_generation(raw, task=TASK, image_size=image.size)
        return regions(parsed.get(TASK), image.size)

    cases = list(trials())
    infer(cases[0].image)
    sync()
    print(f'{MODEL_ID} {REVISION} | {device} {dtype}', flush=True)
    print(f'Initialization + warm-up: {time.perf_counter()-start:.2f}s', flush=True)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    print('Diagnostic-only generated signs; three identical-input runs per scene.')
    groups = {}
    times = []
    stable = 0
    for case in cases:
        first = None
        same = True
        for repeat in range(3):
            sync()
            start = time.perf_counter()
            preds, invalid = infer(case.image)
            sync()
            times.append((time.perf_counter()-start)*1000)
            sig = signature(preds, invalid)
            if repeat == 0:
                first = sig
            else:
                same = same and sig == first
            row = record(case.targets, preds, invalid)
            groups.setdefault(case.group, []).append(row)
            print(f'{case.name:18} run={repeat+1} refs={len(case.targets)} '
                  f'valid={row["valid"]} invalid={invalid} TP={row["tp"]} '
                  f'FP={row["fp"]} FN={row["fn"]} exact={row["exact"]} '
                  f'{times[-1]:.1f} ms', flush=True)
        stable += int(same)
    for group, rows in groups.items():
        s = summarize(rows)
        print(f'{group}: runs={len(rows)} TP={s["tp"]} FP={s["fp"]} FN={s["fn"]} '
              f'exact={s["exact"]} valid={s["valid"]} invalid={s["invalid"]} '
              f'nonempty={s["any_output"]}/{len(rows)} '
              f'empty={s["empty"]}/{len(rows)} '
              f'precision={ratio(s["tp"],s["tp"]+s["fp"])} '
              f'recall={ratio(s["tp"],s["tp"]+s["fn"])}')
    print(f'Exact parsed output repeatability: {stable}/{len(cases)} scenes')
    print(f'Runs={len(times)} median={median(times):.1f} ms max={max(times):.1f} ms')
    if device.type == 'cuda':
        print(f'PyTorch peak allocated={torch.cuda.max_memory_allocated(device)/1024**2:.1f} MiB '
              f'reserved={torch.cuda.max_memory_reserved(device)/1024**2:.1f} MiB')
    print('Repeated deterministic predictions are not independent evidence or verification.')


if __name__ == '__main__':
    main()
