"""Compare OCR engines only on the fixed fictional fixtures. No external inputs."""
import argparse
from dataclasses import dataclass
from statistics import median
import time
import shutil

from florence_lab import MODEL_ID, REVISION
from plate_demo import ocr
from plate_model_lab import fixtures
from plate_inspection import assess

EXPECTED = 'DEMO 1234'


def normalized(text):
    return ' '.join(text.upper().split()) if isinstance(text,str) else ''


def edit_distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        new=[i]
        for j,y in enumerate(b,1):
            new.append(min(row[j]+1,new[-1]+1,row[j-1]+int(x!=y)))
        row=new
    return row[-1]


@dataclass(frozen=True)
class Reading:
    text: str | None
    ms: float
    word_score: float | None = None

    @property
    def candidate(self):
        return normalized(self.text)


def outcome(a,b):
    if not a.candidate or not b.candidate:
        return 'abstain: missing reading'
    if a.candidate!=b.candidate:
        return 'abstain: disagreement'
    return 'agreement (not verification)'


def metrics(readings,expected=EXPECTED):
    target=normalized(expected)
    if not target:
        raise ValueError('Nonempty reference required')
    if not readings:
        return dict(total=0,exact=0,returned=0,cer=None,median_ms=None)
    return dict(total=len(readings),
                exact=sum(r.candidate==target for r in readings),
                returned=sum(bool(r.candidate) for r in readings),
                cer=sum(edit_distance(target,r.candidate) for r in readings)/(len(target)*len(readings)),
                median_ms=median(r.ms for r in readings))


def make_florence(cpu):
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    if not cpu and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; select --cpu explicitly.')
    device=torch.device('cpu' if cpu else 'cuda:0')
    dtype=torch.bfloat16 if device.type=='cuda' and torch.cuda.is_bf16_supported() else torch.float32
    kw=dict(revision=REVISION,local_files_only=True,trust_remote_code=False)
    processor=AutoProcessor.from_pretrained(MODEL_ID,**kw)
    model=Florence2ForConditionalGeneration.from_pretrained(MODEL_ID,use_safetensors=True,dtype=dtype,**kw).to(device).eval()
    def sync():
        if device.type=='cuda': torch.cuda.synchronize(device)
    def recognize(image):
        sync()
        start=time.perf_counter()
        inputs=processor(text='<OCR>',images=image,return_tensors='pt')
        inputs={k:v.to(device=device,dtype=dtype) if v.is_floating_point() else v.to(device) for k,v in inputs.items()}
        with torch.inference_mode():
            ids=model.generate(**inputs,max_new_tokens=128,num_beams=1,do_sample=False)
        raw=processor.batch_decode(ids,skip_special_tokens=False)[0]
        result=processor.post_process_generation(raw,task='<OCR>',image_size=image.size).get('<OCR>')
        sync()
        return Reading(result if isinstance(result,str) else None,(time.perf_counter()-start)*1000)
    print('Florence:',MODEL_ID,REVISION,'|',device,dtype,flush=True)
    return recognize


def tesseract(image):
    start=time.perf_counter()
    text,score=ocr(image)
    return Reading(text,(time.perf_counter()-start)*1000,score)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu',action='store_true',help='Run Florence on CPU instead of CUDA')
    args=parser.parse_args()
    if not shutil.which('tesseract'):
        parser.error('Tesseract is not on PATH.')
    cases=list(fixtures())
    start=time.perf_counter()
    florence=make_florence(args.cpu)
    clean=cases[0].image.crop(cases[0].box)
    florence(clean)
    tesseract(clean)
    print(f'Initialization and warm-up: {time.perf_counter()-start:.2f}s')
    print('Fixed fictional crops only. No localization or real-world accuracy evaluation.')
    results={'Tesseract':[],'Florence-2':[]}
    agreement=agreement_correct=0
    rejected=0
    for case in cases:
        if case.box is None:
            print(f'{case.name}: excluded (no ground-truth text crop)')
            continue
        q=assess(case.image,case.box)
        if not q.eligible:
            rejected+=1
            print(f'{case.name}: both skipped by quality screen: {"; ".join(q.issues)}')
            continue
        image=case.image.crop(case.box)
        a=tesseract(image)
        b=florence(image)
        results['Tesseract'].append(a)
        results['Florence-2'].append(b)
        state=outcome(a,b)
        if state.startswith('agreement'):
            agreement+=1
            agreement_correct+=int(a.candidate==normalized(EXPECTED))
        print(f'{case.name}: {q.width}x{q.height} | {state}')
        for name,r in [('Tesseract',a),('Florence-2',b)]:
            print(f'  {name}: {r.text!r} | exact={r.candidate==normalized(EXPECTED)} | edits={edit_distance(normalized(EXPECTED),r.candidate)} | {r.ms:.1f} ms | word score={r.word_score}')
    for name,rows in results.items():
        m=metrics(rows)
        cer='n/a' if m['cer'] is None else f"{m['cer']:.1%}"
        latency='n/a' if m['median_ms'] is None else f"{m['median_ms']:.1f} ms"
        print(f"{name}: exact={m['exact']}/{m['total']} returned={m['returned']}/{m['total']} CER={cer} median={latency}")
    print(f'Quality-rejected positives: {rejected}; agreements={agreement}; correct agreements={agreement_correct}')
    print('CER counts missing readings as deletions. Agreement is not verification. No comparable Florence word confidence is available.')


if __name__=='__main__':
    main()
