"""Dedicated YOLOv8 localization for one explicitly authorized local still.

Uses the existing Inspector's file selection and consent flow; no live feed,
tracking, OCR, history, video input or export is provided by this inspector.
"""
from pathlib import Path
from PIL import Image
from plate_inspection import normalize_candidates
from plate_inspector import Inspector

WEIGHTS = Path(__file__).resolve().parent / 'license_plate_detector.pt'


def locate_still(image, device, *, authorized=False):
    if not authorized:
        raise PermissionError('Use a fictional or individually consented still image.')
    if not isinstance(image, Image.Image) or image.width * image.height > 25_000_000:
        raise ValueError('Select one local still image.')
    if device not in ('0', 'cpu'):
        raise ValueError('Select CUDA GPU or CPU.')
    if not WEIGHTS.is_file():
        raise FileNotFoundError('license_plate_detector.pt is missing from the project root.')
    import torch
    from ultralytics import YOLO
    if device == '0' and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; select CPU explicitly.')
    model = YOLO(str(WEIGHTS))
    result = model.predict(image.convert('RGB'), device=0 if device=='0' else 'cpu',
                           imgsz=640, conf=0.35, max_det=5,
                           verbose=False, save=False)[0]
    if device=='0' and not str(model.predictor.device).startswith('cuda'):
        raise RuntimeError('CUDA predictor not active.')
    if result.boxes is None:
        return []
    return normalize_candidates(image, zip(result.boxes.xyxy.cpu().tolist(),
                                          result.boxes.conf.cpu().tolist()))


class DedicatedInspector(Inspector):
    """Modal still-image tool within the existing application process."""
    def __init__(self, root):
        super().__init__(root)
        root.title('AstraSentinel | Authorized still-image plate detection')
        self.ocr_btn.pack_forget()
        self.ocr_text.pack_forget()
        self.status.config(text='Dedicated YOLOv8 | Open one consented still or fictional fixture.')

    def update_controls(self):
        super().update_controls()
        self.ocr_btn.config(state='disabled')

    def recognize(self):
        # This dedicated localization tool does not perform OCR.
        return

    def locate(self):
        if self.image is None or not self.authorized or self.busy:
            return
        self.manual=False
        image=self.image
        device='0' if self.device.get()=='CUDA GPU' else 'cpu'
        self.run_job('Localization',lambda:locate_still(image,device,authorized=True))

    def close(self):
        if self.busy:
            self.status.config(text='Finish the current still-image inference before closing.')
            return
        super().close()
