"""Resolve model choices without a user-facing class-profile selector."""
from perception_profiles import ALL_COCO, WORLD_MODEL, WORLD_PROFILE, FUSION_PROFILE
from custom_pt import CUSTOM_PT, CUSTOM_PROFILE
from open_images_pt import OIV7_MODEL

STANDARD_MODELS=('yolo11n.pt','yolo11s.pt','yolo11m.pt','yolo11l.pt','yolo11x.pt','yolov8n.pt')
MODEL_OPTIONS=STANDARD_MODELS+(CUSTOM_PT,OIV7_MODEL,WORLD_MODEL,FUSION_PROFILE)


def model_selection(selection):
    if selection in STANDARD_MODELS:
        return selection,ALL_COCO
    if selection in (CUSTOM_PT,OIV7_MODEL):
        return selection,CUSTOM_PROFILE
    if selection==WORLD_MODEL:
        return WORLD_MODEL,WORLD_PROFILE
    if selection==FUSION_PROFILE:
        return 'yolo11s.pt',FUSION_PROFILE
    raise ValueError('Unknown model selection.')
