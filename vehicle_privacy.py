"""Display-only masking of whole detected vehicles; not a guaranteed anonymizer."""
import math
from PIL import ImageDraw
from perception_profiles import ROAD_CLASSES, BASE_ROAD, PROFILES, WORLD_PROFILE, FUSION_PROFILE

MASK_VIEW = 'Vehicle masks'
VEHICLES = ROAD_CLASSES - {'person'}
MAX_COMBINED_DISPLAY_AGE = 1.0


def sample_is_current(received, now):
    return 0 <= now-received <= MAX_COMBINED_DISPLAY_AGE


def supports_vehicle_masks(profile):
    if profile in (WORLD_PROFILE,FUSION_PROFILE):
        return True
    if profile not in PROFILES:
        return False
    classes=PROFILES[profile]
    return classes is None or BASE_ROAD.issubset(classes)


def mask_vehicles(image, detections):
    """Mask full detected boxes on the associated image, never locate plate text."""
    output=image.copy()
    draw=ImageDraw.Draw(output)
    w,h=output.size
    for detection in detections:
        if detection.label not in VEHICLES:
            continue
        box=detection.box
        if len(box)!=4 or not all(type(v) in (float,int) and math.isfinite(v) for v in box):
            continue
        x1,y1,x2,y2=box
        if x1>=x2 or y1>=y2:
            continue
        left=max(0,math.floor(x1)); top=max(0,math.floor(y1))
        right=min(w-1,math.ceil(x2)); bottom=min(h-1,math.ceil(y2))
        if left<=right and top<=bottom:
            draw.rectangle((left,top,right,bottom),fill='black')
    return output
