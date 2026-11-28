"""Fixed, generated test fixtures only. No image paths, videos, camera or live sources."""
import argparse
from dataclasses import dataclass
from pathlib import Path
from statistics import median
import time

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from plate_demo import synthetic_plate, ocr
from perception_fusion import box_iou
from plate_inspection import assess, normalize_candidates


@dataclass(frozen=True)
class Fixture:
    name: str
    image: Image.Image
    box: tuple | None


def fixtures():
    # Deliberately artificial, not a realistic road or vehicle dataset.
    for name, size, angle, light, blur in (
        ('clean',(640,160),0,1,0),
        ('smaller',(320,80),0,1,0),
        ('tilted',(320,80),-18,1,0),
        ('dim',(320,80),0,.45,0),
        ('blurred',(320,80),0,1,2),
        ('tiny',(64,16),0,1,0),
    ):
        img=Image.new('RGB',(1000,600),'#343b42')
        draw=ImageDraw.Draw(img)
        draw.rounded_rectangle((100,100,900,500),radius=55,fill='#647482')
        draw.rectangle((210,155,790,205),fill='#26313a')
        plate=synthetic_plate().resize(size,Image.Resampling.LANCZOS).convert('RGBA')
        if angle:
            plate=plate.rotate(angle,expand=True,resample=Image.Resampling.BICUBIC)
        x=(img.width-plate.width)//2
        y=320-plate.height//2
        alpha_box=plate.getchannel('A').getbbox()
        img.paste(plate,(x,y),plate)
        a,b,c,d=alpha_box
        if light!=1: img=ImageEnhance.Brightness(img).enhance(light)
        if blur: img=img.filter(ImageFilter.GaussianBlur(blur))
        yield Fixture(name,img,(x+a,y+b,x+c,y+d))
    blank=Image.new('RGB',(1000,600),'#343b42')
    ImageDraw.Draw(blank).rectangle((200,240,800,360),fill='#758493')
    yield Fixture('negative',blank,None)


def score(box, candidates, threshold=.5):
    """One target per generated positive; extra boxes count as false positives."""
    best=max((box_iou(box,b) for b,_ in candidates),default=0.) if box is not None else 0.
    tp=int(box is not None and best>=threshold)
    return tp,len(candidates)-tp,int(box is not None)-tp,best


def summarize(rows):
    tp=sum(r[0] for r in rows)
    fp=sum(r[1] for r in rows)
    fn=sum(r[2] for r in rows)
    return tp,fp,fn,tp/(tp+fp) if tp+fp else None,tp/(tp+fn) if tp+fn else None


def percent(x):
    return 'n/a' if x is None else f'{x:.1%}'


def make_predictor(kind, weights, device):
    # Only invoked by this fixed synthetic benchmark, never by the live console.
    import torch
    from ultralytics import YOLO, YOLOWorld
    if device==0 and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; select --cpu explicitly.')
    if kind=='world':
        model=YOLOWorld('yolov8s-worldv2.pt')
        model.set_classes(['license plate'])
    else:
        model=YOLO(str(weights),task='detect')
        names=model.names
        if len(names)!=1 or str(next(iter(names.values())) if isinstance(names,dict) else names[0]).lower().replace('_',' ').replace('-',' ') not in ('plate','license plate','number plate','licence plate'):
            raise ValueError('Expected a trusted, single-class plate detection checkpoint; verify its model card.')
    def predict(image):
        r=model.predict(image,device=device,imgsz=960,conf=.35,max_det=5,verbose=False,save=False)[0]
        if device==0 and not str(model.predictor.device).startswith('cuda'):
            raise RuntimeError('CUDA predictor not active')
        if r.boxes is None: return []
        return normalize_candidates(image,zip(r.boxes.xyxy.cpu().tolist(),r.boxes.conf.cpu().tolist()))
    return predict


def run_detector(kind,weights,device,cases):
    started=time.perf_counter()
    predict=make_predictor(kind,weights,device)
    predict(cases[0].image) # warm-up excluded from timed cases
    print(f'\n{kind}: initialization + warm-up {(time.perf_counter()-started):.2f}s')
    rows=[]; timings=[]
    for case in cases:
        start=time.perf_counter()
        candidates=predict(case.image)
        ms=(time.perf_counter()-start)*1000
        row=score(case.box,candidates)
        rows.append(row); timings.append(ms)
        print(f'{case.name:10} candidates={len(candidates)} best IoU={row[3]:.3f} TP={row[0]} FP={row[1]} FN={row[2]} {ms:.1f} ms')
    tp,fp,fn,precision,recall=summarize(rows)
    print(f'Synthetic-only summary: TP={tp} FP={fp} FN={fn} precision={percent(precision)} recall={percent(recall)} median={median(timings):.1f} ms')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--world',action='store_true',help='Run existing World baseline on generated fixtures')
    parser.add_argument('--weights',type=Path,help='Optional trusted local Ultralytics single-class .pt for synthetic comparison')
    parser.add_argument('--trust-weights',action='store_true',help='Confirm checkpoint provenance and permission; PyTorch checkpoints may execute code')
    parser.add_argument('--cpu',action='store_true')
    parser.add_argument('--ocr',action='store_true',help='Test OCR on known fictional ground-truth crops only')
    args=parser.parse_args()
    if args.weights is not None and (not args.trust_weights or args.weights.suffix.lower()!='.pt' or not args.weights.is_file()):
        parser.error('Use only a verified local .pt checkpoint with --trust-weights.')
    cases=list(fixtures())
    print('Generated fictional fixtures only. Not a real-image accuracy benchmark.')
    for case in cases:
        if case.box is None:
            print(f'{case.name:10} no target')
            continue
        q=assess(case.image,case.box)
        print(f'{case.name:10} {q.width}x{q.height} quality={"pass" if q.eligible else "; ".join(q.issues)}')
        if args.ocr and q.eligible:
            text,conf=ocr(case.image.crop(case.box))
            print(f'  Known crop OCR: exact match={text=="DEMO 1234"} minimum word score={conf}')
    device='cpu' if args.cpu else 0
    if args.world: run_detector('world',None,device,cases)
    if args.weights: run_detector('custom',args.weights,device,cases)
    if not args.world and not args.weights:
        print('No detector executed. Add --world for baseline.')


if __name__=='__main__':
    main()
