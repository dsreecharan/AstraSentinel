"""Offline-capable Florence-2 smoke test on generated, non-identifying scenes only."""
import argparse
from dataclasses import dataclass
import time
from PIL import Image, ImageDraw, ImageFont

MODEL_ID = 'florence-community/Florence-2-base'
REVISION = '00921df'


@dataclass(frozen=True)
class Example:
    name: str
    image: Image.Image
    task: str
    expected: str | None = None


def examples():
    for label, background in [('DEMO 1234','white'),('EXIT TEST','#ffff99')]:
        image=Image.new('RGB',(640,220),background)
        draw=ImageDraw.Draw(image)
        try:
            font=ImageFont.truetype('arial.ttf',72)
        except OSError:
            try: font=ImageFont.truetype('DejaVuSans.ttf',72)
            except OSError: font=ImageFont.load_default()
        draw.text((320,110),label,font=font,fill='black',anchor='mm')
        yield Example('fictional sign '+label,image,'<OCR>',label)
    image=Image.new('RGB',(640,420),'#b6d6ed')
    draw=ImageDraw.Draw(image)
    draw.rectangle((0,210,640,420),fill='#6d9862')
    draw.polygon([(230,420),(300,210),(340,210),(430,420)],fill='#777777')
    draw.rectangle((60,110,185,250),fill='#ddd0b6')
    draw.polygon([(45,110),(122,45),(200,110)],fill='#a25138')
    draw.ellipse((480,35,550,105),fill='#ffe182')
    yield Example('illustrated landscape',image,'<CAPTION>')
    image=Image.new('RGB',(640,420),'#eeeeee')
    draw=ImageDraw.Draw(image)
    draw.ellipse((70,100,270,300),fill='#d13a35')
    draw.rectangle((355,100,555,300),fill='#2865bd')
    yield Example('colored shapes',image,'<DETAILED_CAPTION>')


def normalize(text):
    return ' '.join(str(text).upper().split())


def evaluate_text(result, expected):
    return normalize(result)==normalize(expected)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu',action='store_true')
    parser.add_argument('--offline',action='store_true',help='Use only previously cached model files')
    args=parser.parse_args()
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    if not args.cpu and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable in this environment. Use --cpu explicitly or repair the isolated environment.')
    device=torch.device('cpu' if args.cpu else 'cuda:0')
    dtype=torch.float32 if args.cpu else torch.bfloat16
    if device.type=='cuda' and not torch.cuda.is_bf16_supported():
        dtype=torch.float32
    print('Torch:',torch.__version__,'Device:',device,'Dtype:',dtype,flush=True)
    print('Model:',MODEL_ID,'Revision:',REVISION,flush=True)
    kw=dict(revision=REVISION,local_files_only=args.offline,trust_remote_code=False)
    started=time.perf_counter()
    processor=AutoProcessor.from_pretrained(MODEL_ID,**kw)
    model=Florence2ForConditionalGeneration.from_pretrained(MODEL_ID,use_safetensors=True,dtype=dtype,**kw).to(device).eval()
    def infer(example):
        inputs=processor(text=example.task,images=example.image,return_tensors='pt')
        inputs={k:v.to(device=device,dtype=dtype) if v.is_floating_point() else v.to(device) for k,v in inputs.items()}
        with torch.inference_mode():
            ids=model.generate(**inputs,max_new_tokens=128,num_beams=1,do_sample=False)
        raw=processor.batch_decode(ids,skip_special_tokens=False)[0]
        return processor.post_process_generation(raw,task=example.task,image_size=example.image.size).get(example.task)
    def sync():
        if device.type=='cuda': torch.cuda.synchronize(device)
    cases=list(examples())
    infer(cases[0]); sync()
    print(f'Initialization and warm-up: {time.perf_counter()-started:.2f}s',flush=True)
    if device.type=='cuda': torch.cuda.reset_peak_memory_stats(device)
    matches=0; total=0
    for case in cases:
        sync(); start=time.perf_counter()
        result=infer(case); sync()
        elapsed=(time.perf_counter()-start)*1000
        print(f'{case.name}: {elapsed:.1f} ms | {result!r}',flush=True)
        if case.expected is not None:
            exact=evaluate_text(result,case.expected)
            total+=1; matches+=int(exact)
            print(f'  Fictional text exact match: {exact}')
    print(f'Fictional sign exact matches: {matches}/{total}')
    if device.type=='cuda':
        print(f'PyTorch peak allocated: {torch.cuda.max_memory_allocated(device)/1024**2:.1f} MiB')
        print(f'PyTorch peak reserved: {torch.cuda.max_memory_reserved(device)/1024**2:.1f} MiB')
    print('Synthetic smoke test only; captions are unverified. No registration localization or real-world accuracy claims.')


if __name__=='__main__':
    main()
