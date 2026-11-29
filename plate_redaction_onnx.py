"""Best-effort preview redaction for the known upstream YOLOv9-S plate export.

Only the masked image leaves this backend; no plate geometry, text, tracking,
or detection records are exposed. The original source feed is not anonymized.
"""
import math
import time
from PIL import Image, ImageDraw

INPUT_SIZE=608
EXPECTED_BYTES=28612350


def redact_image(image, rows, ratio, padding):
    import numpy as np
    rows=np.asarray(rows)
    if rows.ndim!=2 or rows.shape[1]!=7 or not np.isfinite(rows).all():
        raise RuntimeError('Unexpected redaction output format.')
    out=image.copy()
    draw=ImageDraw.Draw(out)
    w,h=out.size
    for batch,x1,y1,x2,y2,category,score in rows:
        if batch!=0 or category!=0 or not 0<=score<=1:
            raise RuntimeError('Unexpected output class, batch or score.')
        if score<.25:
            continue
        if x2<=x1 or y2<=y1:
            raise RuntimeError('Invalid redaction geometry.')
        a=(float(x1)-padding[0])/ratio; b=(float(y1)-padding[1])/ratio
        c=(float(x2)-padding[0])/ratio; d=(float(y2)-padding[1])/ratio
        margin=max(4.,.15*max(c-a,d-b))
        left=max(0,math.floor(a-margin)); top=max(0,math.floor(b-margin))
        right=min(w-1,math.ceil(c+margin)); bottom=min(h-1,math.ceil(d+margin))
        if right>=left and bottom>=top:
            draw.rectangle((left,top,right,bottom),fill='black')
    draw.rectangle((0,0,min(w-1,360),24),fill='black')
    draw.text((5,5),'BEST-EFFORT REDACTION - MISSES POSSIBLE',fill='white')
    return out


class RedactionBackend:
    def __init__(self,path,config):
        if config.device=='CUDA GPU' or config.half:
            raise ValueError('Redaction preview uses CPU FP32 only.')
        if not path.is_file() or path.stat().st_size!=EXPECTED_BYTES:
            raise ValueError('Expected the identified 28,612,350-byte YOLOv9-S redaction export.')
        import onnxruntime as ort
        self.session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
        inputs=self.session.get_inputs(); outputs=self.session.get_outputs()
        if (len(inputs)!=1 or inputs[0].name!='images' or inputs[0].shape!=[1,3,608,608]
            or inputs[0].type!='tensor(float)' or len(outputs)!=1 or outputs[0].name!='output0'
            or len(outputs[0].shape)!=2 or outputs[0].shape[1]!=7):
            raise ValueError('ONNX export shape does not match the known redaction model.')
        self.description='CPU | FP32 | 608 x 608 redaction preview'
        self.model_times=()
        self.secondary_state='Experimental redaction; not guaranteed anonymization.'

    def render(self,frame,width,height):
        import cv2
        import numpy as np
        start=time.perf_counter()
        image=Image.frombytes('RGB',(width,height),frame.data)
        ratio=min(INPUT_SIZE/width,INPUT_SIZE/height)
        rw,rh=round(width*ratio),round(height*ratio)
        left=(INPUT_SIZE-rw)//2; top=(INPUT_SIZE-rh)//2
        canvas=np.full((INPUT_SIZE,INPUT_SIZE,3),114,dtype=np.uint8)
        canvas[top:top+rh,left:left+rw]=cv2.resize(np.asarray(image),(rw,rh),interpolation=cv2.INTER_LINEAR)
        tensor=np.ascontiguousarray(canvas.transpose(2,0,1)[None],dtype=np.float32)/255.
        rows=self.session.run(['output0'],{'images':tensor})[0]
        out=redact_image(image,rows,ratio,(left,top))
        self.model_times=(('Redaction preview',(time.perf_counter()-start)*1000),)
        return out
