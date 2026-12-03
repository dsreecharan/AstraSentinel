"""Single-image, consent-based plate demo. No live source, batch, history or recording."""
import argparse
import csv
import io
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def synthetic_plate():
    """Fictional fixture; deliberately not a real registration."""
    image = Image.new('RGB', (640, 160), 'white')
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype('arial.ttf', 80)
    except OSError:
        try:
            font = ImageFont.truetype('DejaVuSans.ttf', 80)
        except OSError:
            font = ImageFont.load_default()
    draw.rectangle((5, 5, 634, 154), outline='black', width=3)
    draw.text((320, 80), 'DEMO 1234', anchor='mm', fill='black', font=font)
    return image


def clip_box(box, size):
    w, h = size
    x1, y1, x2, y2 = [round(v) for v in box]
    return (max(0, min(w, x1)), max(0, min(h, y1)),
            max(0, min(w, x2)), max(0, min(h, y2)))


def readable_size(box):
    return box[2]-box[0] >= 100 and box[3]-box[1] >= 24


def parse_ocr(tsv, threshold=60):
    words, scores = [], []
    for row in csv.DictReader(io.StringIO(tsv), delimiter='\t'):
        text = (row.get('text') or '').strip()
        if not text:
            continue
        try:
            confidence = float(row['conf'])
        except (KeyError, ValueError, TypeError):
            continue
        if 0 <= confidence <= 100:
            words.append(text)
            scores.append(confidence)
    if not scores or min(scores) < threshold:
        return None, min(scores) if scores else None
    return ' '.join(words), min(scores)


def ocr(crop):
    exe = shutil.which('tesseract')
    if not exe:
        raise RuntimeError('Tesseract not on PATH; see PHASE2.md. OCR is optional.')
    buffer = io.BytesIO()
    ImageOps.grayscale(crop).save(buffer, format='PNG')
    completed = subprocess.run([exe, 'stdin', 'stdout', '-l', 'eng', '--psm', '7', 'tsv'],
                               input=buffer.getvalue(), capture_output=True, timeout=15, check=True)
    return parse_ocr(completed.stdout.decode('utf-8', errors='replace'))


def locate(image, device):
    import torch
    from ultralytics import YOLOWorld
    if device == '0' and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; use --device cpu explicitly.')
    model = YOLOWorld('yolov8s-worldv2.pt')
    model.set_classes(['license plate'])
    result = model.predict(image, device=0 if device == '0' else 'cpu', imgsz=960,
                           conf=0.35, max_det=5, verbose=False, save=False)[0]
    if device == '0' and not str(model.predictor.device).startswith('cuda'):
        raise RuntimeError('CUDA predictor not active')
    if result.boxes is None:
        return []
    return [(clip_box(b, image.size), float(s)) for b, s in
            zip(result.boxes.xyxy.cpu().tolist(), result.boxes.conf.cpu().tolist())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--synthetic', action='store_true')
    source.add_argument('--image', type=Path, help='One authorized local still image')
    parser.add_argument('--authorized', action='store_true', help='Confirm consent for this test image')
    parser.add_argument('--ocr', action='store_true', help='Optional OCR; outputs unverified candidate to terminal')
    parser.add_argument('--device', choices=('0', 'cpu'), default='0')
    args = parser.parse_args()
    if args.synthetic:
        image = synthetic_plate()
        candidates = [((0, 0, *image.size), None)]
        print('Synthetic cropped fixture: localization is not tested.')
    else:
        if not args.authorized:
            parser.error('--image requires --authorized (controlled, consented test only)')
        if not args.image.is_file() or args.image.suffix.lower() not in ('.jpg','.jpeg','.png'):
            parser.error('Provide one local JPG or PNG image, not a video, URL or directory.')
        with Image.open(args.image) as opened:
            if opened.width * opened.height > 25_000_000:
                parser.error('Image exceeds 25 megapixels.')
            image = ImageOps.exif_transpose(opened).convert('RGB')
        candidates = locate(image, args.device)
    if not candidates:
        print('No plate candidate detected. Localization is experimental.')
    for box, confidence in candidates:
        score = 'not applicable' if confidence is None else f'{confidence:.1%}'
        print(f'Plate candidate: {box} | detection score: {score}')
        if not readable_size(box):
            print('Text unreadable: insufficient original pixels.')
        elif args.ocr:
            text, conf = ocr(image.crop(box))
            print('Text unreadable / low confidence' if text is None else
                  f'Unverified OCR candidate: {text} | minimum word score: {conf:.1f}/100')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f'Plate demo: {exc}', file=sys.stderr)
        raise SystemExit(1)
