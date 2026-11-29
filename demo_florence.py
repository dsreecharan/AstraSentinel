"""Full-resolution inference on internally generated fictional scenes only.

The IPC request is a sequence number, never a frame, path, or URL.
The live worker remains in florence_overlay.py with its fixed 64x36 input.
"""
import json
from pathlib import Path
import struct
import sys
from contextlib import redirect_stdout

from integrated_feed import WIDTH, HEIGHT, read_exact
from florence_overlay import ContextWorker, plate_masks
from demo_scene import scene

DEMO_SIZE = (WIDTH, HEIGHT)
REQUEST = struct.Struct('>Q')


class SyntheticContextWorker(ContextWorker):
    input_size = DEMO_SIZE

    def worker_command(self, exe):
        return [str(exe), '-u', str(Path(__file__).resolve()), '--synthetic-worker']

    def request_payload(self, primary):
        # The child regenerates the exact synthetic scene. Do not send pixels.
        return REQUEST.pack(primary.sequence)


def worker():
    protocol = sys.stdout

    def emit(value):
        protocol.write(json.dumps(value, allow_nan=False)+'\n')
        protocol.flush()

    with redirect_stdout(sys.stderr):
        import torch
        from transformers import AutoProcessor, Florence2ForConditionalGeneration
        from florence_lab import MODEL_ID, REVISION

        if not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable')
        device = torch.device('cuda:0')
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
        kw = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
        processor = AutoProcessor.from_pretrained(MODEL_ID, **kw)
        model = Florence2ForConditionalGeneration.from_pretrained(
            MODEL_ID, use_safetensors=True, dtype=dtype, **kw).to(device).eval()
        emit({'ready': True})

        while True:
            request = read_exact(sys.stdin.buffer, REQUEST.size)
            if request is None:
                return
            sequence, = REQUEST.unpack(request)
            image = scene(sequence)
            task = '<OPEN_VOCABULARY_DETECTION>'
            inputs = processor(text=task+'vehicle registration plate',
                               images=image, return_tensors='pt')
            inputs = {k: v.to(device=device, dtype=dtype) if v.is_floating_point()
                      else v.to(device) for k, v in inputs.items()}
            with torch.inference_mode():
                ids = model.generate(**inputs, max_new_tokens=128,
                                     num_beams=1, do_sample=False)
            raw = processor.batch_decode(ids, skip_special_tokens=False)[0]
            parsed = processor.post_process_generation(raw, task=task, image_size=image.size)
            emit({'boxes': plate_masks(parsed.get(task), DEMO_SIZE)})


if __name__ == '__main__':
    if sys.argv[1:] != ['--synthetic-worker']:
        raise SystemExit('Launch from the synthetic demonstration console.')
    worker()
