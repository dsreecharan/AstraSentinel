"""Offline benchmark on generated fictional scenes only; no camera or input files."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from statistics import median
import math
import time

SIZE = (1000, 600)
TASK = '<OPEN_VOCABULARY_DETECTION>'
QUERY = 'vehicle registration plate'
OUT = Path(__file__).resolve().parent / 'florence_fixture_results'


def canvas():
    return Image.new('RGB', SIZE, '#323940')


def font(size):
    for name in ('arial.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def plate(image, center, width=640, height=160, angle=0, blur=0):
    p = Image.new('RGBA', (width, height), 'white')
    d = ImageDraw.Draw(p)
    d.rectangle((3, 3, width-4, height-4), outline='black', width=max(1, height//40))
    d.text((width//2, height//2), 'DEMO 1234', font=font(max(10, int(height*.48))),
           fill='black', anchor='mm')
    if blur:
        p = p.filter(ImageFilter.GaussianBlur(blur))
    if angle:
        p = p.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    x, y = center[0]-p.width//2, center[1]-p.height//2
    alpha = p.getchannel('A')
    b = alpha.getbbox()
    image.paste(p, (x, y), alpha)
    return (x+b[0], y+b[1], x+b[2], y+b[3])


def fixtures():
    for name, width, height, angle, blur in [
        ('01_large', 640, 160, 0, 0),
        ('02_medium', 320, 80, 0, 0),
        ('03_small', 160, 40, 0, 0),
        ('04_rotated', 420, 105, 15, 0),
        ('05_blurred', 420, 105, 0, 3),
    ]:
        im = canvas()
        yield name, im, [plate(im, (500, 300), width, height, angle, blur)]
    im = canvas()
    boxes = [plate(im, (270, 180), 320, 80), plate(im, (710, 420), 280, 70)]
    yield '06_two_plates', im, boxes
    yield '07_blank', canvas(), []
    im = canvas(); d = ImageDraw.Draw(im)
    d.rectangle((180, 220, 820, 380), fill='white', outline='black', width=4)
    yield '08_blank_rectangle', im, []
    im = canvas(); d = ImageDraw.Draw(im)
    d.rectangle((180, 220, 820, 380), fill='#ffff99', outline='black', width=4)
    d.text((500, 300), 'EXIT TEST', font=font(76), fill='black', anchor='mm')
    yield '09_fictional_sign', im, []
    im = canvas(); d = ImageDraw.Draw(im)
    d.ellipse((90, 120, 310, 340), fill='#b64c4c')
    d.rectangle((620, 180, 850, 400), fill='#4778a6')
    yield '10_shapes', im, []
    im = canvas(); d = ImageDraw.Draw(im)
    d.rectangle((0, 300, 999, 599), fill='#65834d')
    d.polygon([(300, 599), (480, 300), (520, 300), (700, 599)], fill='#8e8e8e')
    d.rectangle((100, 200, 130, 350), fill='#70462a')
    d.ellipse((30, 70, 220, 260), fill='#398343')
    yield '11_illustrated_landscape', im, []


def iou(a, b):
    overlap = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - overlap
    return overlap/union if union else 0.0


def match(pred, truth, threshold=.5):
    pairs = sorted(((iou(p, t), i, j) for i, p in enumerate(pred) for j, t in enumerate(truth)), reverse=True)
    used_p, used_t, scores = set(), set(), []
    for score, i, j in pairs:
        if score >= threshold and i not in used_p and j not in used_t:
            used_p.add(i); used_t.add(j); scores.append(score)
    return len(scores), len(pred)-len(scores), len(truth)-len(scores), scores


def valid(box):
    return (isinstance(box, (list, tuple)) and len(box)==4 and
            all(type(v) in (int, float) and math.isfinite(v) for v in box) and
            0 <= box[0] < box[2] <= SIZE[0] and 0 <= box[1] < box[3] <= SIZE[1])


def main():
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    from florence_lab import MODEL_ID, REVISION
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable in .venv-vlm')
    device = torch.device('cuda:0')
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
    kw = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
    processor = AutoProcessor.from_pretrained(MODEL_ID, **kw)
    model = Florence2ForConditionalGeneration.from_pretrained(
        MODEL_ID, use_safetensors=True, dtype=dtype, **kw).to(device).eval()
    print('GPU:', torch.cuda.get_device_name(0), '| Model:', MODEL_ID, '| Revision:', REVISION)
    def detect(im):
        inputs = processor(text=TASK+QUERY, images=im, return_tensors='pt')
        inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point() else v.to(device)
                  for k, v in inputs.items()}
        with torch.inference_mode():
            ids = model.generate(**inputs, max_new_tokens=128, num_beams=1, do_sample=False)
        raw = processor.batch_decode(ids, skip_special_tokens=False)[0]
        result = processor.post_process_generation(raw, task=TASK, image_size=im.size)[TASK]
        return result.get('bboxes', [])
    OUT.mkdir(exist_ok=True)
    cases = list(fixtures())
    detect(cases[0][1]); torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    tp=fp=fn=neg_total=neg_failed=invalid_total=0
    timings=[]; all_scores=[]
    for name, im, truth in cases:
        torch.cuda.synchronize(); start=time.perf_counter()
        raw_boxes=detect(im); torch.cuda.synchronize()
        ms=(time.perf_counter()-start)*1000; timings.append(ms)
        pred=[box for box in raw_boxes if valid(box)]
        invalid=len(raw_boxes)-len(pred); invalid_total+=invalid
        a,b,c,scores=match(pred,truth)
        tp+=a; fp+=b; fn+=c; all_scores.extend(scores)
        if not truth:
            neg_total+=1; neg_failed+=bool(raw_boxes)
        print(f'{name:27s} | expected={len(truth)} raw={len(raw_boxes)} TP={a} FP={b} FN={c} invalid={invalid} | {ms:.1f} ms | IoU={[round(s,3) for s in scores]}')
        annotated=im.copy(); d=ImageDraw.Draw(annotated)
        for box in truth: d.rectangle(box, outline='#32e078', width=5)
        for box in pred: d.rectangle(box, outline='#c084fc', width=3)
        annotated.save(OUT / (name+'.png'))
    print('\n=== FICTIONAL FIXTURE SUMMARY (IoU >= 0.50) ===')
    print('Scenes:',len(cases),'| TP:',tp,'| FP:',fp,'| FN:',fn,'| Invalid boxes:',invalid_total)
    print('Negative scenes with any raw candidate:',f'{neg_failed}/{neg_total}')
    print('Fixture precision:',f'{tp/(tp+fp):.1%}' if tp+fp else 'N/A')
    print('Fixture recall:',f'{tp/(tp+fn):.1%}' if tp+fn else 'N/A')
    print('Median matched IoU:',f'{median(all_scores):.3f}' if all_scores else 'N/A')
    print('Median latency:',f'{median(timings):.1f} ms')
    print('Peak allocated VRAM:',f'{torch.cuda.max_memory_allocated()/1024**2:.2f} MiB')
    print('Results:',OUT)
    print('Generated fixtures only. No real-world accuracy claim, OCR, or live input.')


if __name__ == '__main__':
    main()
