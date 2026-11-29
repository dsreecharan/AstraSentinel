"""Select only general road-object classes from Open Images V7 metadata."""
from perception_profiles import ROAD_CLASSES

OIV7_MODEL = 'yolov8x-oiv7.pt'


def oiv7_names(names):
    if isinstance(names,(tuple,list)):
        names=dict(enumerate(names))
    if not isinstance(names,dict) or not names:
        raise ValueError('Open Images V7 requires explicit class metadata.')
    selected={}
    for i,label in names.items():
        if type(i) is not int or i<0 or not isinstance(label,str):
            raise ValueError('Invalid Open Images V7 metadata.')
        normalized=label.strip().casefold()
        if normalized in ROAD_CLASSES:
            selected[i]=normalized
    if len(set(selected.values()))!=len(selected):
        raise ValueError('Duplicate road-object class names.')
    if not {'person','car','bus','truck','motorcycle','bicycle'} <= set(selected.values()):
        raise ValueError('Checkpoint lacks expected Open Images V7 road-object classes.')
    return selected
