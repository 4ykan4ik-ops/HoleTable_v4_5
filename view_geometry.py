"""View coordinates (unscaled mm) <-> sheet coordinates (paper mm)."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class ViewFrame:
    scale: float
    angle: float
    x: float
    y: float

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.scale,self.angle,self.x,self.y)) or self.scale<=0:
            raise ValueError('Некорректный масштаб, угол или начало координат вида')
        object.__setattr__(self,'angle',self.angle % 360)

    def to_sheet(self,x,y):
        a=math.radians(self.angle);c=math.cos(a);s=math.sin(a)
        return self.x+self.scale*(c*x-s*y),self.y+self.scale*(s*x+c*y)

    def from_sheet(self,x,y):
        a=math.radians(self.angle);c=math.cos(a);s=math.sin(a)
        x=(x-self.x)/self.scale;y=(y-self.y)/self.scale
        return c*x+s*y,-s*x+c*y

    def default_table(self,circles):
        bounds=[(*self.to_sheet(x,y),r*self.scale) for _,x,y,r,_ in circles]
        if not bounds:return self.from_sheet(self.x+130,self.y)
        return self.from_sheet(max(x+r for x,y,r in bounds)+15,max(y+r for x,y,r in bounds))


def arc_extrema(cx, cy, radius, x1, y1, x2, y2, xm=None, ym=None):
    """Return exact axis-aligned extrema of a circular arc when a point on arc is known.
    If the middle point is unavailable/degenerate, return a conservative full-circle envelope.
    """
    tau=2*math.pi;r=abs(float(radius));cx=float(cx);cy=float(cy)
    if r<=0:return [(cx,cy)]
    try:
        a0=math.atan2(float(y1)-cy,float(x1)-cx)
        a1=math.atan2(float(y2)-cy,float(x2)-cx)
        am=math.atan2(float(ym)-cy,float(xm)-cx)
        if math.hypot(float(xm)-cx,float(ym)-cy)<=1e-12:
            raise ValueError('middle point is degenerate')
    except (TypeError,ValueError):
        return [(cx-r,cy-r),(cx+r,cy+r)]
    ccw=(a1-a0)%tau;mid_ccw=(am-a0)%tau
    is_ccw=mid_ccw<=ccw+1e-9
    span=ccw if is_ccw else (a0-a1)%tau
    angles=[a0,a1,am]
    for cardinal in (0,math.pi/2,math.pi,3*math.pi/2):
        distance=(cardinal-a0)%tau if is_ccw else (a0-cardinal)%tau
        if distance<=span+1e-9:angles.append(cardinal)
    return [(cx+r*math.cos(a),cy+r*math.sin(a)) for a in angles]
