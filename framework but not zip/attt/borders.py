"""Author-drawn territory contours. Never infer political borders from markers."""
import math
from .unity import require


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def on_line(a,b,p):
    return abs(cross(a,b,p))<=1e-8 and all(min(a[i],b[i])<=p[i]<=max(a[i],b[i]) for i in (0,1))


def intersects(a,b,c,d):
    if any((on_line(a,b,c),on_line(a,b,d),on_line(c,d,a),on_line(c,d,b))):
        return True
    return cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0


def contains(points,x,y):
    inside = False
    for a,b in zip(points,points[1:]+points[:1]):
        if on_line(a,b,(x,y)):
            return True
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside = not inside
    return inside


def validate(points):
    require(isinstance(points,list) and 3<=len(points)<=512,"Choisir entre 3 et 512 sommets")
    for pt in points:
        require(isinstance(pt,(list,tuple)) and len(pt)==2 and
                all(type(n) in (float,int) and math.isfinite(n) and abs(n)<1e8 for n in pt),
                "Coordonnées de frontière invalides")
    require(len(set(map(tuple,points)))==len(points),"Sommet répété • le contour se ferme automatiquement")
    sides = list(zip(points,points[1:]+points[:1]))
    for i,(a,b) in enumerate(sides):
        for j in range(i+2,len(sides)):
            if not (i==0 and j==len(sides)-1):
                require(not intersects(a,b,*sides[j]),"Le contour se croise")
    require(abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in sides))>1e-8,"Surface du territoire nulle")


def set_boundary(p,key,points):
    city = next(c for c in p["cities"] if c["id"]==key)
    if points is None:
        city.pop("boundary",None)
        return
    validate(points)
    require(contains(points,city["x"],city["y"]),"Le contour doit entourer le marqueur sélectionné")
    city["boundary"] = [list(pt) for pt in points]
