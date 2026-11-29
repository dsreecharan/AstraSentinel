"""Prepare an annotated local still-image dataset for offline YOLO evaluation.
Original files are never modified. No camera, OCR or application integration.
"""
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import math
import random
import re
import shutil
import xml.etree.ElementTree as ET
from PIL import Image

EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
SPLITS = ('train', 'val', 'test')
RATIOS = (.70, .20, .10)


def group_key(p, root):
    rel = p.relative_to(root)
    # Consecutive frames of a named source video belong to one split.
    video = re.match(r'(?i)^(video[_-]?\d+)[_-]', p.stem)
    if video:
        return ('video', str(rel.parent).lower(), video.group(1).lower())
    # Keep copies and versions with the same leading collection identifier together.
    prefix = p.stem.split('___', 1)[0].lower()
    return ('photo', prefix)


def inspect(root):
    images = defaultdict(list)
    for p in sorted(root.rglob('*')):
        if p.is_file() and p.suffix.lower() in EXTENSIONS:
            images[(p.parent, p.stem.casefold())].append(p)
    records, skipped, duplicates = [], [], 0
    seen = set()
    matched = set()
    for xml in sorted(root.rglob('*.xml')):
        try:
            anno = ET.parse(xml).getroot()
            if anno.tag != 'annotation':
                raise ValueError('unexpected annotation root')
            candidates = images.get((xml.parent, xml.stem.casefold()), [])
            if len(candidates) != 1:
                raise ValueError(f'expected one matching image, found {len(candidates)}')
            p = candidates[0]
            matched.add(p)
            with Image.open(p) as im:
                w, h = im.size
                if im.getexif().get(274, 1) != 1:
                    raise ValueError('nonstandard EXIF orientation needs review')
                im.load()
                # Exact decoded-pixel duplicate detection (not perceptual matching).
                rgb = im.convert('RGB')
                digest = hashlib.sha256(str((w,h)).encode()+rgb.tobytes()).hexdigest()
            aw, ah = int(anno.findtext('size/width')), int(anno.findtext('size/height'))
            if (aw, ah) != (w, h):
                raise ValueError(f'annotation size {(aw,ah)} differs from image {(w,h)}')
            labels = []
            for obj in anno.findall('object'):
                label = (obj.findtext('name') or '').strip()
                if not label:
                    raise ValueError('missing class name')
                box = obj.find('bndbox')
                if box is None:
                    raise ValueError('missing bounding box')
                x1,y1,x2,y2 = (float(box.findtext(k)) for k in ('xmin','ymin','xmax','ymax'))
                if not all(math.isfinite(v) for v in (x1,y1,x2,y2)) or not (0<=x1<x2<=w and 0<=y1<y2<=h):
                    raise ValueError('bounding box outside image or empty')
                # Treat coordinates as image-edge coordinates; review a sample visually.
                labels.append((label,(x1+x2)/(2*w),(y1+y2)/(2*h),(x2-x1)/w,(y2-y1)/h))
            if not labels:
                raise ValueError('no annotated objects')
            if digest in seen:
                duplicates += 1
                continue
            seen.add(digest)
            records.append((p,labels,group_key(p,root),digest))
        except (OSError, ValueError, TypeError, ET.ParseError, Image.DecompressionBombError) as exc:
            skipped.append({'annotation':str(xml.relative_to(root)), 'reason':str(exc)})
    orphan = sum(p not in matched for items in images.values() for p in items)
    return records, skipped, duplicates, orphan


def prepare(root, out):
    if not root.is_dir():
        raise SystemExit(f'Dataset folder missing: {root}')
    if out.exists():
        raise SystemExit(f'Output already exists: {out}. Choose another --out folder.')
    if root == out or root in out.parents or out in root.parents:
        raise SystemExit('Input and output must be separate directories.')
    records, skipped, duplicates, orphan = inspect(root)
    counts = Counter(label[0] for _, labels, _, _ in records for label in labels)
    print('Usable images:',len(records),'| exact duplicates removed:',duplicates,'| unmatched images:',orphan)
    print('Classes:',dict(counts),'| skipped annotations:',len(skipped))
    for issue in skipped[:10]:
        print('Skipped:',issue)
    groups = defaultdict(list)
    for row in records:
        groups[row[2]].append(row)
    if len(groups)<3:
        raise SystemExit('Need at least three independent groups for train/val/test.')
    buckets = {k:[] for k in SPLITS}
    items = list(groups.values())
    random.Random(42).shuffle(items)
    items.sort(key=len,reverse=True)
    targets = dict(zip(SPLITS,[len(records)*r for r in RATIOS]))
    for rows in items:
        split = max(SPLITS,key=lambda k:(targets[k]-len(buckets[k]))/max(1,targets[k]))
        buckets[split].extend(rows)
    if any(not rows for rows in buckets.values()):
        raise SystemExit('Group sizes prevent a three-way split; inspect the source groups.')
    names = sorted(counts)
    for split, rows in buckets.items():
        present = {label[0] for _, labels, _, _ in rows for label in labels}
        if present != set(names):
            raise SystemExit(f'{split} lacks classes {set(names)-present}; inspect group split.')
    for split, rows in buckets.items():
        imdir, lbdir = out/'images'/split, out/'labels'/split
        imdir.mkdir(parents=True)
        lbdir.mkdir(parents=True)
        for p, labels, _, digest in rows:
            shutil.copy2(p,imdir/(digest+p.suffix.lower()))
            (lbdir/(digest+'.txt')).write_text(''.join(f'{names.index(c)} '+ ' '.join(f'{v:.8f}' for v in box)+'\n' for c,*box in labels),encoding='utf-8')
    # JSON is also valid YAML. Forward slashes avoid Windows path escapes.
    (out/'data.yaml').write_text(json.dumps({'path':out.as_posix(),'train':'images/train','val':'images/val','test':'images/test','names':names},indent=2),encoding='utf-8')
    report={'classes':dict(counts),'splits':{k:len(v) for k,v in buckets.items()},'exact_duplicates_removed':duplicates,'unmatched_images':orphan,'skipped':skipped,'split_seed':42,'limitation':'Exact duplicates and named video groups only; review for near-duplicate or related images crossing splits.'}
    (out/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Split counts:',report['splits'])
    print('Dataset:',out/'data.yaml')
    print('Audit:',out/'audit.json')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path('archive'))
    parser.add_argument('--out',type=Path,default=Path('datasets/offline_voc'))
    args=parser.parse_args()
    prepare(args.source.resolve(),args.out.resolve())
