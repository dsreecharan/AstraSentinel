"""One-click fixed fictional OCR comparison for the existing inspector.

No image paths, camera inputs, external images, or registration history.
The child regenerates the built-in fictional crop independently.
"""
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
REFERENCE='DEMO 1234'


def format_result(payload):
    if not isinstance(payload,dict) or set(payload)!={'tesseract','florence'}:
        raise ValueError('Unexpected comparison response.')
    lines=['Known fictional crop | reference: '+REFERENCE]
    readings=[]
    for key,name in (('tesseract','Tesseract'),('florence','Florence-2')):
        row=payload[key]
        if not isinstance(row,dict) or set(row)!={'text','ms'}:
            raise ValueError('Unexpected reading schema.')
        text=row['text']
        ms=row['ms']
        if (text is not None and (not isinstance(text,str) or len(text)>256)
                or type(ms) not in (float,int) or not math.isfinite(ms) or ms<0):
            raise ValueError('Invalid reading.')
        normalized=' '.join(text.upper().split()) if text else ''
        readings.append(normalized)
        lines.append(f'{name}: {normalized or "No reading"} | {ms:.1f} ms')
        lines.append('Reference match' if normalized==REFERENCE else 'Reference mismatch')
    if not all(readings):
        lines.append('Abstain: missing reading')
    elif readings[0]!=readings[1]:
        lines.append('Abstain: disagreement')
    else:
        lines.append('Engines agree (not verification)')
    return '\n'.join(lines)


def compare_fixture(cpu=False):
    exe=ROOT/'.venv-vlm'/'Scripts'/'python.exe'
    if not exe.is_file():
        raise RuntimeError('Existing .venv-vlm environment is missing.')
    command=[str(exe),str(Path(__file__).resolve()),'--fixed-worker']
    if cpu:
        command.append('--cpu')
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    tess=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Tesseract-OCR'
    if tess.is_dir():
        env['PATH']=str(tess)+os.pathsep+env.get('PATH','')
    proc=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,
                        text=True,encoding='utf-8',errors='replace',timeout=180,
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if proc.returncode:
        raise RuntimeError('Fictional OCR worker failed. Check cached model, CUDA and Tesseract.')
    return format_result(json.loads(proc.stdout))


def worker(cpu):
    from contextlib import redirect_stdout
    from plate_inspection import synthetic_scene, assess
    from recognition_lab import make_florence, tesseract
    with redirect_stdout(sys.stderr):
        image,box=synthetic_scene()
        if not assess(image,box).eligible:
            raise RuntimeError('Built-in fixture did not pass quality screening.')
        crop=image.crop(box)
        model=make_florence(cpu)
        a=tesseract(crop)
        b=model(crop)
    print(json.dumps({'tesseract':{'text':a.text,'ms':a.ms},
                      'florence':{'text':b.text,'ms':b.ms}},allow_nan=False))


if __name__=='__main__':
    if sys.argv[1:] not in (['--fixed-worker'],['--fixed-worker','--cpu']):
        raise SystemExit('Use Compare fictional OCR in the Plate Inspector.')
    worker('--cpu' in sys.argv[1:])
