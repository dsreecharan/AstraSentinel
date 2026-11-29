"""Offline synthetic sign stress test. No external image, video or stream input."""
import argparse
from dataclasses import dataclass
import random
from statistics import median
import time

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from florence_lab import MODEL_ID, REVISION
from text_region_lab import TASK, regions, iou


@dataclass(frozen=True)
class Case:
    name: str
    image: Image.Image
    targets: tuple


def font_for(style, size):
    names = {
        'sans': ('arial.ttf', 'DejaVuSans.ttf'),
        'serif': ('times.ttf', 'DejaVuSerif.ttf'),
        'mono': ('consola.ttf', 'DejaVuSansMono.ttf'),
    }
    for name in names[style]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise RuntimeError('Required font unavailable: ' + style)


def make_mask(word, size, style='sans', angle=0, perspective=False):
    mask = Image.new('L', (520, 200))
    ImageDraw.Draw(mask).text((260, 100), word, font=font_for(style, size),
                              anchor='mm', fill=255)
    if perspective:
        mask = mask.transform(mask.size, Image.Transform.PERSPECTIVE,
                              (1, .23, -12, .04, 1, -7, .00055, .00025),
                              resample=Image.Resampling.BICUBIC)
    if angle:
        mask = mask.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    bounds = mask.getbbox()
    if not bounds:
        raise ValueError('Empty rendered mask')
    return mask.crop(bounds)


def make_case(name, specs, seed, clutter=False, light=1., blur=0.,
              motion=False, low_contrast=False):
    rng = random.Random(seed)
    image = Image.new('RGB', (1000, 600), '#344452')
    draw = ImageDraw.Draw(image)
    if clutter:
        for _ in range(45):
            x, y = rng.randrange(950), rng.randrange(550)
            w, h = rng.randrange(8, 50), rng.randrange(8, 50)
            color = tuple(rng.randrange(35, 135) for _ in range(3))
            draw.rectangle((x, y, x+w, y+h), fill=color)
    targets = []
    for word, size, x, y, style, angle, perspective in specs:
        mask = make_mask(word, size, style, angle, perspective)
        w, h = mask.size
        if not (12 <= x and 12 <= y and x+w+12 <= image.width and y+h+12 <= image.height):
            raise ValueError('Fixture out of bounds: ' + name)
        bg, fg = ('#888888', '#555555') if low_contrast else ('#f2eedb', '#151515')
        draw.rectangle((x-10, y-10, x+w+10, y+h+10), fill=bg)
        image.paste(fg, (x, y, x+w, y+h), mask)
        targets.append(((x, y, x+w, y+h), word))
    if light != 1:
        image = ImageEnhance.Brightness(image).enhance(light)
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur))
    if motion:
        # Horizontal 5-pixel averaging kernel; reference stays pre-blur.
        image = image.filter(ImageFilter.Kernel((5, 5),
            [0]*10 + [1]*5 + [0]*10, scale=5))
    return Case(name, image, tuple(targets))


def fixtures():
    def s(word, size=55, x=160, y=210, style='sans', angle=0, perspective=False):
        return word, size, x, y, style, angle, perspective
    configs = [
        ('clean', [s('EXIT', 80)], {}),
        ('small', [s('LAB', 24, 740, 110)], {}),
        ('tiny', [s('TEST', 12, 800, 430)], {}),
        ('rotated', [s('DEMO', angle=25)], {}),
        ('perspective', [s('SAMPLE', perspective=True)], {}),
        ('dim', [s('NOTICE')], {'light': .35}),
        ('low_contrast', [s('OPEN')], {'low_contrast': True}),
        ('defocus', [s('ENTRY')], {'blur': 2.5}),
        ('motion', [s('EXAMPLE')], {'motion': True}),
        ('serif', [s('STUDIO', style='serif')], {}),
        ('mono', [s('BENCH', style='mono')], {}),
        ('clutter', [s('GALLERY')], {'clutter': True}),
        ('two_words', [s('EXIT', 65, 100, 110), s('LAB', 55, 650, 400)], {}),
        ('three_words', [s('OPEN', 55, 110, 90), s('TEST', 42, 640, 220),
                         s('ENTRY', 48, 250, 420)], {'clutter': True}),
        ('repeated', [s('DEMO', 48, 140, 100), s('DEMO', 48, 600, 410)], {}),
        ('mixed', [s('NOTICE', 40, 100, 90, 'serif'), s('LAB', 28, 720, 260, 'mono'),
                   s('EXIT', 50, 260, 420, angle=-12)], {'light': .7}),
    ]
    for index, (name, specs, options) in enumerate(configs):
        yield make_case(name, specs, 1700+index, **options)
    for index in range(8):
        image = Image.new('RGB', (1000, 600), ('#344452' if index % 2 else '#eeeeee'))
        draw = ImageDraw.Draw(image)
        rng = random.Random(1800+index)
        if index in (1, 2):
            draw.rectangle((180, 150, 800, 350), fill='#ccccbb', outline='#111111', width=4)
        elif index in (3, 4):
            for _ in range(32):
                x, y = rng.randrange(900), rng.randrange(500)
                draw.ellipse((x, y, x+45, y+45), fill='#8899aa')
        elif index in (5, 6):
            for x in range(100, 900, 45):
                draw.line((x, 100, x+30, 500), fill='#777777', width=5)
        elif index == 7:
            for _ in range(80):
                x, y = rng.randrange(940), rng.randrange(540)
                color = tuple(rng.randrange(256) for _ in range(3))
                draw.rectangle((x, y, x+40, y+40), fill=color)
        yield Case(f'negative_{index+1}', image, ())


def normalized(label):
    return ' '.join(label.upper().split())


def score(targets, predictions, rejected=0):
    # Maximum-cardinality geometry matching; stable tie order by IoU/index.
    edges = []
    for box, _ in targets:
        edges.append(sorted(((iou(box, pred), j) for j, (pred, _) in enumerate(predictions)
                             if iou(box, pred) >= .5), key=lambda item: (-item[0], item[1])))
    owners = {}
    def augment(i, seen):
        for _, j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owners or augment(owners[j], seen):
                owners[j] = i
                return True
        return False
    for i in range(len(targets)):
        augment(i, set())
    tp = len(owners)
    exact = sum(normalized(targets[i][1]) == normalized(predictions[j][1])
                for j, i in owners.items())
    overlaps = tuple(iou(targets[i][0], predictions[j][0]) for j, i in sorted(owners.items()))
    return tp, len(predictions)-tp+rejected, len(targets)-tp, exact, overlaps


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
    cases = list(fixtures())
    infer(cases[0].image)
    sync()
    print(f'{MODEL_ID} {REVISION} | {device} {dtype}', flush=True)
    print(f'Initialization + warm-up: {time.perf_counter()-start:.2f}s', flush=True)
    print('Synthetic signs only; no vehicle or plate-boundary evaluation.')
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    rows, times, overlaps = [], [], []
    negative_emitted = negative_invalid = 0
    for case in cases:
        sync()
        start = time.perf_counter()
        preds, rejected = infer(case.image)
        sync()
        ms = (time.perf_counter()-start)*1000
        tp, fp, fn, exact, match_iou = score(case.targets, preds, rejected)
        rows.append((tp, fp, fn, exact))
        times.append(ms)
        overlaps.extend(match_iou)
        if not case.targets:
            negative_emitted += len(preds)
            negative_invalid += rejected
        print(f'{case.name:15} refs={len(case.targets)} valid={len(preds)} invalid={rejected} '
              f'TP={tp} FP={fp} FN={fn} exact={exact} {ms:.1f} ms', flush=True)
    tp, fp, fn, exact = map(sum, zip(*rows))
    precision = f'{tp/(tp+fp):.1%}' if tp+fp else 'n/a'
    recall = f'{tp/(tp+fn):.1%}' if tp+fn else 'n/a'
    mean = f'{sum(overlaps)/len(overlaps):.3f}' if overlaps else 'n/a'
    print(f'Scenes={len(cases)} refs={tp+fn} TP={tp} FP={fp} FN={fn} '
          f'precision={precision} recall={recall} exact={exact}/{tp+fn} mean_matched_IoU={mean}')
    print(f'Negative scenes: valid_regions={negative_emitted} rejected_regions={negative_invalid}')
    print(f'Median={median(times):.1f} ms max={max(times):.1f} ms')
    if device.type == 'cuda':
        print(f'PyTorch peak allocated={torch.cuda.max_memory_allocated(device)/1024**2:.1f} MiB '
              f'reserved={torch.cuda.max_memory_reserved(device)/1024**2:.1f} MiB')
    print('Synthetic stress test only; no field accuracy claims.')


if __name__ == '__main__':
    main()
