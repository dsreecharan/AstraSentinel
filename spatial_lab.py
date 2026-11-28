"""Synthetic local-coordinate camera calibration; no live data or target locations."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Camera:
    height: float=30.0
    heading: float=0.0       # clockwise from synthetic north
    depression: float=90.0   # down from horizon
    hfov: float=70.0
    aspect: float=16/9

    def __post_init__(self):
        if not all(math.isfinite(x) for x in (self.height,self.heading,self.depression,self.hfov,self.aspect)):
            raise ValueError('Finite calibration parameters required.')
        if not (0<self.height<=200 and 0<=self.depression<=90 and 1<=self.hfov<170 and .2<=self.aspect<=5):
            raise ValueError('Calibration outside synthetic lab range.')

    @property
    def vfov(self):
        return math.degrees(2*math.atan(math.tan(math.radians(self.hfov/2))/self.aspect))


def footprint(camera):
    """Corner intersections with a fictional flat plane, metres east/north.

    Pinhole camera, zero roll, camera at origin horizontally. Return None if
    any corner points at or above the horizon. No geographic transformations.
    """
    h=math.radians(camera.heading)
    d=math.radians(camera.depression)
    right=(math.cos(h),-math.sin(h),0.)
    forward=(math.sin(h)*math.cos(d),math.cos(h)*math.cos(d),-math.sin(d))
    up=(math.sin(h)*math.sin(d),math.cos(h)*math.sin(d),math.cos(d))
    tx=math.tan(math.radians(camera.hfov/2))
    ty=tx/camera.aspect
    corners=[]
    for x,y in ((-1,1),(1,1),(1,-1),(-1,-1)):
        ray=tuple(forward[i]+x*tx*right[i]+y*ty*up[i] for i in range(3))
        if ray[2]>=-1e-9:
            return None
        t=-camera.height/ray[2]
        corners.append((t*ray[0],t*ray[1]))
    return tuple(corners)


def polygon_area(corners):
    if corners is None:
        return None
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(corners,corners[1:]+corners[:1])))/2


@dataclass(frozen=True)
class SimulatedPoseSample:
    clock_seconds: float
    camera: Camera


def nearest_simulated_pose(frame_seconds,samples,max_skew=.10):
    """Timing exercise only: assumes timestamps share one synthetic clock."""
    if not math.isfinite(frame_seconds) or not math.isfinite(max_skew) or max_skew<0:
        raise ValueError('Invalid synthetic timing.')
    valid=[s for s in samples if math.isfinite(s.clock_seconds)]
    if not valid:
        return None
    candidate=min(valid,key=lambda s:(abs(s.clock_seconds-frame_seconds),s.clock_seconds))
    if abs(candidate.clock_seconds-frame_seconds)>max_skew+1e-12:
        return None
    return candidate


def demo():
    cam=Camera()
    print('Synthetic camera calibration. No drone or map connected.')
    print(f'Height: {cam.height:.1f} m | HFOV: {cam.hfov:.1f} deg | VFOV: {cam.vfov:.2f} deg')
    points=footprint(cam)
    print('Flat-plane footprint (fictional east/north metres):',tuple(tuple(round(v,2) for v in p) for p in points))
    print(f'Footprint area: {polygon_area(points):.2f} square metres')
    samples=[SimulatedPoseSample(t,cam) for t in (0.,.1,.2)]
    for frame in (.14,.5):
        match=nearest_simulated_pose(frame,samples)
        print(f'Frame {frame:.2f}s: '+(f'pose {match.clock_seconds:.2f}s' if match else 'no synchronized pose'))


if __name__=='__main__':
    demo()
