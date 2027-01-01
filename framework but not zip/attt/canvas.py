"""Clipped world map viewport. Coordinates are transformed only for display."""
import io
import tkinter as tk
from . import maps, borders
from .ui import TEXT, GOLD, BG, GREEN
from PIL import Image, ImageTk


class World(tk.Canvas):
    def __init__(self, parent, app):
        super().__init__(parent, bg="#0b1720", highlightthickness=0, cursor="crosshair", width=300)
        self.app, self.task, self.z = app, None, 0
        self.x = self.y = 0
        self.image = None
        self.points = []
        self.bind("<Destroy>",self.cancel_draw)
        self.bind("<Configure>", lambda e: self.draw() if self.z else self.fit())
        self.bind("<MouseWheel>", lambda e: self.zoom(1.25 if e.delta > 0 else .8, e.x, e.y))
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Motion>", self.hover)
        self.bind("<Button-3>", lambda e: self.app.trim_boundary() if self.app.draft is not None
                  else self.app.place(*self.world(e.x, e.y), force_new=True))

    def background(self):
        p = self.app.doc.p
        if p.get("background"):
            source = io.BytesIO(maps.binary(p["background"]))
        else:
            source = maps.DEFAULT_MAP
        with Image.open(source) as im:
            self.image = im.convert("RGB")
        s = p["map_settings"]
        self.bw = (s.get("map_width") or self.image.width)*s.get("background_scale_x", 1)
        self.bh = (s.get("map_height") or self.image.height)*s.get("background_scale_y", 1)
        self.bx, self.by = s.get("background_offset_x", 0), s.get("background_offset_y", 0)
        self.fit()

    def fit(self):
        w,h = self.winfo_width(), self.winfo_height()
        if self.image is None or min(w,h) < 10:
            return
        self.z = min(w/self.bw, h/self.bh)
        self.x, self.y = (w-self.bw*self.z)/2-self.bx*self.z, (h-self.bh*self.z)/2-self.by*self.z
        self.draw()

    def zoom(self, ratio, x=None, y=None):
        if not self.z:
            return
        if x is None:
            x,y = self.winfo_width()/2,self.winfo_height()/2
        scale = max(.015,min(20,self.z*ratio))
        self.x, self.y = x+(self.x-x)*scale/self.z, y+(self.y-y)*scale/self.z
        self.z = scale
        self.draw()

    def world(self,x,y):
        return maps.project_xy(self.app.doc.p,(x-self.x)/self.z,(y-self.y)/self.z,True)

    def center(self, city):
        x,y = maps.project_xy(self.app.doc.p,city["x"],city["y"])
        self.z = max(.68,self.z)
        self.x,self.y = self.winfo_width()/2-x*self.z,self.winfo_height()/2-y*self.z
        self.draw()

    def press(self,e):
        self.start = e.x,e.y,self.x,self.y

    def drag(self,e):
        x,y,u,v = self.start
        self.x,self.y = u+e.x-x,v+e.y-y
        self.draw()

    def closest_city(self,e):
        d,key = min((((x-e.x)**2+(y-e.y)**2,k) for x,y,k in self.points),default=(100,None))
        return key if d < 85 else None

    def release(self,e):
        if abs(e.x-self.start[0])+abs(e.y-self.start[1]) > 4:
            return
        if self.app.draft is not None:
            self.app.vertex(*self.world(e.x,e.y))
            return
        key = self.closest_city(e)
        if not key and self.app.boundaries.get():
            key = next((k for k,c in self.app.cities.items() if c.get("boundary") and
                        self.app.layer_visible(c) and borders.contains(c["boundary"],*self.world(e.x,e.y))), None)
        if self.app.placing:
            self.app.place(*self.world(e.x,e.y))
        elif key:
            city = self.app.cities[key]
            if e.state & 1:
                self.app.select("countries", self.app.owner(city))
            else:
                self.app.select("cities", key)
        else:
            self.app.place(*self.world(e.x,e.y), force_new=True)

    def hover(self,e):
        if not self.z:
            return
        x,y = self.world(e.x,e.y)
        city = self.app.cities.get(self.closest_city(e))
        text = f"{x:.3f}   /   {y:.3f}"
        if city:
            nation = self.app.countries.get(self.app.owner(city), {})
            text = city["name"] + " · "+nation.get("name","?")+"    "+text
        self.app.coords.config(text=text)

    def draw(self):
        if self.task is None:
            self.task = self.after(16,self.scheduled_paint)

    def cancel_draw(self,event=None):
        if self.task is not None:
            self.after_cancel(self.task)
            self.task = None

    def scheduled_paint(self):
        self.task = None
        self.paint()

    def paint(self):
        self.cancel_draw()
        if not self.z or self.image is None:
            return
        self.delete("all")
        app, p = self.app,self.app.doc.p
        w,h = self.winfo_width(),self.winfo_height()
        z = self.z
        if app.visible["background"].get():
            ox,oy = self.x+self.bx*z,self.y+self.by*z
            x0,y0 = max(0,round(ox)),max(0,round(oy))
            x1,y1 = min(w,round(ox+self.bw*z)),min(h,round(oy+self.bh*z))
            if x1>x0 and y1>y0:
                u,v = self.image.width/(self.bw*z),self.image.height/(self.bh*z)
                box = (max(0,(x0-ox)*u),max(0,(y0-oy)*v),min(self.image.width,(x1-ox)*u),
                       min(self.image.height,(y1-oy)*v))
                frame = self.image.resize((x1-x0,y1-y0),Image.Resampling.BILINEAR,box=box,reducing_gap=2)
                self.photo = ImageTk.PhotoImage(frame)
                self.create_image(x0,y0,anchor="nw",image=self.photo)
        def screen(x,y):
            u,v = maps.project_xy(p,x,y)
            return self.x+u*z,self.y+v*z
        if app.boundaries.get():
            for key,city in app.cities.items():
                if city.get("boundary") and app.layer_visible(city):
                    pts = [screen(*point) for point in city["boundary"]]
                    tint = app.colors.get(app.owner(city), "#aaa")
                    self.create_polygon(pts,outline=GREEN if key==app.key else tint,fill=tint,
                                        stipple="gray25",width=3 if key==app.key else 2)
        if app.kind=="cities" and app.key in app.cities and app.links.get():
            source = app.cities[app.key]
            start = screen(source["x"],source["y"])
            for neighbour in app.atlas.get("neighbours",{}).get(app.key,[]):
                other = app.cities.get(neighbour)
                if other and app.layer_visible(other):
                    self.create_line(*start,*screen(other["x"],other["y"]),fill=GREEN,
                                     width=2,arrow="last",arrowshape=(12,15,4))
        if app.draft:
            pts = [screen(*point) for point in app.draft]
            if len(pts)>=2:
                self.create_line(pts,fill=GOLD,width=2)
                self.create_line(*pts[0],*pts[-1],fill=GOLD,dash=(4,4))
            for x,y in pts:
                self.create_oval(x-4,y-4,x+4,y+4,fill=GOLD,outline=BG)
        self.points = []
        labels = []
        for key,c in app.cities.items():
            if not app.layer_visible(c):
                continue
            x,y = maps.project_xy(p,c["x"],c["y"])
            x,y = self.x+x*z,self.y+y*z
            if not (-8<x<w+8 and -8<y<h+8):
                continue
            self.points.append((x,y,key))
            owner = app.owner(c)
            country = app.countries.get(owner, {})
            selected = app.key == (owner if app.kind=="countries" else key)
            cap = app.view["capitals"].get(owner)==key if app.view else country.get("capital_city_id")==key
            radius = 5 if selected or cap else 2 if z<.25 else 3.5
            if selected:
                self.create_oval(x-8,y-8,x+8,y+8,outline=GREEN,width=2)
            fn = self.create_rectangle if cap else self.create_oval
            fn(x-radius,y-radius,x+radius,y+radius,fill=app.colors.get(owner,"#aaa"),
               outline=GOLD if cap else BG,width=1.5 if cap else 1)
            if selected or (app.visible["labels"].get() and (z>=1 or (cap and z>.19))):
                labels.append((x+8,y,c["name"],selected))
        for x,y,name,selected in sorted(labels,key=lambda a:a[-1]):
            for offset,fill in ((1,BG),(0,GREEN if selected else TEXT)):
                self.create_text(x+offset,y+offset,text=name,anchor="w",fill=fill,font=("Segoe UI",9,"bold"))
