"""Manual, individually consented single-crop inspection. No live or batch input."""
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
MAX_BYTES=16*1024*1024
MAX_PIXELS=4_000_000


def selection_box(start,end,bounds,size):
    x,y,w,h=bounds
    sw,sh=size
    if min(w,h,sw,sh)<=0:
        return None
    if not (x<=start[0]<x+w and y<=start[1]<y+h):
        return None
    ex=min(x+w,max(x,end[0]))
    ey=min(y+h,max(y,end[1]))
    if abs(ex-start[0])<3 or abs(ey-start[1])<3:
        return None
    left,right=sorted((start[0],ex))
    top,bottom=sorted((start[1],ey))
    return (max(0,math.floor((left-x)*sw/w)),max(0,math.floor((top-y)*sh/h)),
            min(sw,math.ceil((right-x)*sw/w)),min(sh,math.ceil((bottom-y)*sh/h)))


def format_comparison(payload):
    if not isinstance(payload,dict) or set(payload)!={'tesseract','florence'}:
        raise ValueError('Unexpected comparison response.')
    lines=['Manually selected crop — unverified readings']
    readings=[]
    for key,name in (('tesseract','Tesseract'),('florence','Florence-2')):
        row=payload[key]
        if not isinstance(row,dict) or set(row)!={'text','ms'}:
            raise ValueError('Unexpected reading schema.')
        text,ms=row['text'],row['ms']
        if ((text is not None and (not isinstance(text,str) or len(text)>256))
                or type(ms) not in (int,float) or not math.isfinite(ms) or ms<0):
            raise ValueError('Invalid reading.')
        normalized=' '.join(text.upper().split()) if text else ''
        readings.append(normalized)
        lines.append(f'{name}: {normalized or "No reading"} | {ms:.1f} ms')
    if not all(readings):
        lines.append('Abstain: missing reading')
    elif readings[0]!=readings[1]:
        lines.append('Abstain: disagreement')
    else:
        lines.append('Engines agree (not verification)')
    return '\n'.join(lines)


def format_florence(payload):
    if not isinstance(payload,dict) or set(payload)!={'text','ms'}:
        raise ValueError('Unexpected Florence response.')
    text,ms=payload['text'],payload['ms']
    if ((text is not None and (not isinstance(text,str) or len(text)>256))
            or type(ms) not in (int,float) or not math.isfinite(ms) or ms<0):
        raise ValueError('Invalid reading.')
    value=' '.join(text.split()) if text else ''
    return (f'Florence-2: {value or "No reading"} | {ms:.1f} ms\n'
            'Unverified single-engine output. Manual review required.')


def read_selected(crop,cpu=False):
    if crop.width*crop.height>MAX_PIXELS:
        raise ValueError('Select a smaller region (maximum 4 megapixels).')
    buffer=io.BytesIO()
    crop.convert('RGB').save(buffer,format='PNG')
    data=buffer.getvalue()
    if len(data)>MAX_BYTES:
        raise ValueError('Selected region exceeds the input size limit.')
    exe=ROOT/'.venv-vlm'/'Scripts'/'python.exe'
    if not exe.is_file():
        raise RuntimeError('Existing .venv-vlm environment is missing.')
    cmd=[str(exe),str(Path(__file__).resolve()),'--single-crop']
    if cpu:
        cmd.append('--cpu')
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    proc=subprocess.run(cmd,input=data,cwd=ROOT,env=env,capture_output=True,timeout=180,
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if proc.returncode:
        raise RuntimeError('Florence OCR failed. Check cached model and selected device.')
    return format_florence(json.loads(proc.stdout))


def worker(cpu):
    from contextlib import redirect_stdout
    from PIL import Image
    from plate_inspection import assess
    from recognition_lab import make_florence
    data=sys.stdin.buffer.read(MAX_BYTES+1)
    if not data or len(data)>MAX_BYTES:
        raise ValueError('Invalid single crop input.')
    with Image.open(io.BytesIO(data)) as image:
        if image.format!='PNG' or getattr(image,'n_frames',1)!=1 or image.width*image.height>MAX_PIXELS:
            raise ValueError('Invalid crop format or size.')
        crop=image.convert('RGB')
    if not assess(crop,(0,0,*crop.size)).eligible:
        raise ValueError('Crop did not pass quality screening.')
    with redirect_stdout(sys.stderr):
        recognize=make_florence(cpu)
        b=recognize(crop)
    print(json.dumps({'text':b.text,'ms':b.ms},allow_nan=False))


if __name__=='__main__':
    if sys.argv[1:] not in (['--single-crop'],['--single-crop','--cpu']):
        raise SystemExit('Use the single-region Florence OCR button in the Plate Inspector.')
    worker('--cpu' in sys.argv[1:])
