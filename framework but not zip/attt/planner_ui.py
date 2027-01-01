"""Windows Map Planner client. All edits go through Document transactions."""
import io
import math
import uuid
from pathlib import Path
from tkinter import filedialog, colorchooser, simpledialog
from .ui import (tk, ttk, root, panel, label, btn, entry, checkbox, tree, details,
                 messagebox, BG, PANEL, CARD, TEXT, DIM, GOLD, GREEN, RED)
from . import maps, editor, public, borders
from .canvas import World
from .workspace import PROJECTS, LOCAL, PACKAGES, LOGS, save
from .unity import require
from PIL import Image, ImageTk

TYPES = {"capital":"Capitale","major_city":"Grande ville","normal_city":"Ville",
         "port":"Port","industrial_city":"Ville industrielle"}
FIELDS = {"name":"Nom","economy":"Économie","population":"Population","industry":"Industrie",
          "infrastructure":"Infrastructure","development":"Développement","x":"X","y":"Y",
          "display_color":"Couleur","capital_city_id":"Capitale","country_id":"Nation","type":"Type"}


class Planner:
    def __init__(self,w):
        self.w = w
        self.kind, self.key, self.placing = "countries", None, False
        self.doc = editor.Document(maps.load(maps.bootstrap()), maps.DEFAULT)
        self.pending = None
        self.view,self.atlas,self.draft = None,{},None
        self.boundaries = tk.BooleanVar(value=True)
        self.links = tk.BooleanVar(value=False)
        self.scenario = tk.StringVar(value="Projet")
        self.form_dirty = self.setting = False
        head = panel(w, BG)
        head.pack(fill="x",padx=14,pady=10)
        label(head,"ATTT   /   MAP PLANNER",GREEN,13,True).pack(side="left",padx=(0,16))
        self.title = label(head,"",DIM)
        self.title.pack(side="left")
        for text,cmd in [("Exporter",self.export),("Enregistrer",self.write),
                         ("Sous…",self.write_as),("Ouvrir",self.open),("Nouveau",self.new)]:
            btn(head,"Enregistrer sous…" if text=="Sous…" else text,cmd,text=="Exporter").pack(side="right",padx=3)
        bar = panel(w)
        bar.pack(fill="x",padx=12)
        for text,cmd in [("Annuler",lambda:self.step(False)),("Rétablir",lambda:self.step(True)),
                         ("Valider",self.check),("Récupérer",self.recover),("Calques",self.layers),("+ Calque",self.overlay),
                         ("Fond…",self.change_background),("Projet…",self.settings)]:
            btn(bar,text,cmd).pack(side="left",padx=3,pady=5)
        self.count = label(bar,"",GOLD,10,True)
        self.count.pack(side="right",padx=10)
        foot = panel(w,BG)
        foot.pack(side="bottom",fill="x",padx=12,pady=6)
        self.coords = label(foot,"",DIM)
        self.coords.pack(side="right")
        self.status = label(foot,"Molette pour zoomer   •   Glisser pour déplacer   •   Maj + clic pour la nation",DIM)
        self.status.pack(side="left")
        body = panel(w,BG)
        body.pack(fill="both",expand=True,padx=12,pady=(8,0))
        left = panel(body,width=238)
        left.pack(side="left",fill="y")
        left.pack_propagate(False)
        tabs = panel(left)
        tabs.pack(fill="x",padx=7,pady=8)
        self.tabs = {}
        for k,t in (("countries","Nations"),("cities","Villes")):
            b = btn(tabs,t,lambda k=k:self.switch(k))
            b.pack(side="left",fill="x",expand=True,padx=2)
            self.tabs[k] = b
        self.search = tk.StringVar()
        label(left,"RECHERCHE",DIM,9,True).pack(anchor="w",padx=10)
        entry(left,self.search).pack(fill="x",padx=10,pady=(4,9),ipady=4)
        self.search.trace_add("write",lambda *_:self.populate())
        btn(left,"+  Ajouter",self.add,True).pack(side="bottom",fill="x",padx=8,pady=8)
        self.list = tree(left,[("name","Nom",140),("count","Villes",62)])
        self.list.bind("<<TreeviewSelect>>",self.pick)
        self.list.bind("<Double-1>",lambda e:self.focus())
        self.right = panel(body,width=292)
        self.right.pack(side="right",fill="y")
        self.right.pack_propagate(False)
        mid = panel(body)
        mid.pack(fill="both",expand=True,padx=8)
        modes = panel(mid)
        modes.pack(fill="x",pady=3)
        label(modes," Vue",DIM,9).pack(side="left")
        self.chooser = ttk.Combobox(modes,width=11,textvariable=self.scenario,state="readonly")
        self.chooser.pack(side="left",padx=4)
        self.chooser.bind("<<ComboboxSelected>>",lambda e:self.switch_view())
        checkbox(modes,"Contours",self.boundaries,lambda:self.canvas.draw()).pack(side="left")
        checkbox(modes,"Voisins",self.links,lambda:self.canvas.draw()).pack(side="left")
        self.mode_info = label(modes,"",GOLD,9)
        self.mode_info.pack(side="left",padx=3)
        self.drawing = panel(mid)
        for caption,action in (("Fermer le contour",self.finish_boundary),
                               ("Retirer le point",self.trim_boundary),("Abandonner",self.cancel_boundary)):
            btn(self.drawing,caption,action,caption=="Fermer le contour").pack(side="left",padx=3)
        controls = panel(mid)
        controls.pack(side="bottom",fill="x")
        for text,cmd in [("−",lambda:self.canvas.zoom(.8)),("+",lambda:self.canvas.zoom(1.25)),
                         ("Ajuster",lambda:self.canvas.fit())]:
            btn(controls,text,cmd).pack(side="left",padx=2,pady=4)
        self.visible = {}
        for k,t in (("background","Fond"),("vanilla","Jeu"),("mod","Mods"),("project","Projet"),("labels","Noms")):
            self.visible[k] = tk.BooleanVar(value=True)
            checkbox(controls,t,self.visible[k],lambda:self.canvas.draw()).pack(side="left")
        self.canvas = World(mid,self)
        self.canvas.pack(fill="both",expand=True)
        self.load_views()
        self.refresh("countries","CUB" if editor.find(self.doc.p,"countries","CUB") else None)
        self.canvas.background()
        w.bind("<Control-s>",lambda e:self.write())
        w.bind("<Control-z>",lambda e:self.step(False))
        w.bind("<Control-y>",lambda e:self.step(True))
        w.bind("<Escape>",lambda e:self.cancel_boundary())
        w.protocol("WM_DELETE_WINDOW",self.close)

    def announce(self,text,color=GREEN):
        self.status.config(text=text,fg=color)

    def load_views(self):
        src = LOCAL/"scenarios.json"
        self.atlas = public.decode(src.read_bytes()) if src.is_file() else {}
        if self.atlas.get("namespace")!=self.doc.p["namespace"]:
            self.atlas = {}
        self.scenario.set("Projet")
        self.view = None
        self.chooser.config(values=["Projet"]+[name.removeprefix("CountriesState_")
                           for name in self.atlas.get("views",{})])
        self.mode_info.config(text="")

    def switch_view(self):
        self.view = self.atlas.get("views",{}).get("CountriesState_"+self.scenario.get())
        if self.view:
            shifts = sum(self.owner(c)!=c["country_id"] for c in self.cities.values())
            self.mode_info.config(text=f"{shifts} écarts • aperçu")
            self.announce("Aperçu historique   •   La fiche et les modifications restent celles du projet.",GOLD)
        else:
            self.mode_info.config(text="")
            self.announce("Carte du projet")
        self.canvas.draw()

    def owner(self,city):
        if self.view:
            key = self.view["owners"].get(city["id"])
            if key in self.countries:
                return key
        return city["country_id"]

    def layer_visible(self,city):
        return self.visible.get(city.get("source","project"),self.visible["project"]).get()

    def begin_boundary(self):
        if self.form_dirty:
            self.commit()
        require(self.kind=="cities" and self.key in self.cities,"Choisis d’abord une ville")
        if self.view:
            self.scenario.set("Projet")
            self.switch_view()
        self.draft = []
        self.placing = False
        self.chooser.config(state="disabled")
        self.drawing.pack(before=self.canvas,fill="x",pady=2)
        self.announce("Entoure la ville avec au moins 3 points. Clic droit pour retirer le dernier.",GOLD)

    def vertex(self,x,y):
        require(len(self.draft)<512,"512 sommets maximum")
        self.draft.append([round(x,7),round(y,7)])
        self.canvas.draw()

    def trim_boundary(self):
        if self.draft:
            self.draft.pop()
            self.canvas.draw()

    def cancel_boundary(self):
        if self.draft is not None:
            self.draft = None
            self.chooser.config(state="readonly")
            self.drawing.pack_forget()
            self.canvas.draw()
            self.announce("Mode de sélection")

    def finish_boundary(self):
        self.doc.apply(lambda p:borders.set_boundary(p,self.key,self.draft))
        self.cancel_boundary()
        self.boundaries.set(True)
        self.after_edit()

    def erase_boundary(self):
        if self.discard_form():
            self.doc.apply(lambda p:borders.set_boundary(p,self.key,None))
            self.after_edit()

    def refresh(self,kind,key):
        self.cancel_boundary()
        p = self.doc.p
        if self.atlas and self.atlas["namespace"]!=p["namespace"]:
            self.load_views()
        self.countries = {r["id"]:r for r in p["countries"]}
        self.cities = {r["id"]:r for r in p["cities"]}
        self.colors = {k:maps.color(c["display_color"]) for k,c in self.countries.items()}
        self.count.config(text=f"{len(self.countries)} nations  /  {len(self.cities)} villes")
        title = self.doc.path.stem if self.doc.path else p["scenario_name"]
        self.title.config(text=title[:30]+("  •" if self.doc.dirty else ""))
        self.switch(kind,key,True)
        if self.view:
            self.switch_view()

    def discard_form(self):
        if self.draft is not None:
            self.announce("Ferme ou abandonne le contour avant de changer de fiche.",GOLD)
            return False
        return not self.form_dirty or messagebox.askyesno("Fiche modifiée",
            "Abandonner les champs non appliqués ?",parent=self.w)

    def switch(self,kind,key=None,force=False):
        if not force and not self.discard_form():
            return
        self.kind = kind
        self.key = key or next((x["id"] for x in self.doc.p[kind]),None)
        for k,b in self.tabs.items():
            b.config(bg=GREEN if k==kind else CARD,fg=BG if k==kind else TEXT)
        self.search.set("")
        self.form()
        self.canvas.draw()

    def populate(self):
        self.list.delete(*self.list.get_children())
        q = self.search.get().strip().casefold()
        countries = self.kind=="countries"
        self.list.heading("count",text="Villes" if countries else "Nation")
        counts = {}
        for c in self.cities.values():
            k = c["country_id"]
            counts[k] = counts.get(k,0)+1
        for row in sorted(self.doc.p[self.kind],key=lambda r:r["name"].casefold()):
            key = row["id"]
            extra = counts.get(key,0) if countries else self.countries.get(row["country_id"],{}).get("name","?")
            if q and q not in f"{row['name']} {key} {extra}".casefold():
                continue
            self.list.insert("","end",iid=key,values=(row["name"],extra))
        if self.key and self.list.exists(self.key):
            self.list.selection_set(self.key)
            self.list.see(self.key)

    def select(self,kind,key):
        if kind != self.kind or not self.list.exists(key):
            self.switch(kind,key)
        elif key!=self.key and self.discard_form():
            self.key = key
            self.list.selection_set(key)
            self.list.see(key)
            self.form()
            self.canvas.draw()

    def pick(self,event):
        chosen = self.list.selection()
        if chosen and chosen[0]!=self.key:
            self.select(self.kind,chosen[0])
            if self.key and self.list.exists(self.key):
                self.list.selection_set(self.key)

    def focus(self):
        key = self.key if self.kind=="cities" else self.countries.get(self.key,{}).get("capital_city_id")
        if key in self.cities:
            self.canvas.center(self.cities[key])

    def form(self,seed=None):
        self.setting = True
        if seed:
            self.list.selection_remove(*self.list.selection())
        self.fields, self.lookup, self.image, self.placing = {}, {}, None, False
        for child in self.right.winfo_children():
            child.destroy()
        host = panel(self.right)
        host.pack(fill="both",expand=True,padx=12,pady=8)
        is_country = self.kind=="countries"
        row = seed or editor.find(self.doc.p,self.kind,self.key)
        if row is None:
            label(host,"Ajoute une nation ou une ville.",DIM).pack()
            self.setting = self.form_dirty = False
            return
        label(host,"NATION" if is_country else "VILLE  /  TERRITOIRE",GREEN,10,True).pack(anchor="w")
        label(host,self.key,DIM,9,wraplength=260).pack(anchor="w",pady=(0,6))
        if is_country:
            self.flag = label(host,"Aucun drapeau",DIM)
            self.flag.pack(anchor="w")
            self.preview(self.doc.p["images"].get(self.key))
            fields = ("name","display_color","capital_city_id","economy","population","infrastructure","development")
            self.lookup["capital_city_id"] = {k:c["name"] for k,c in self.cities.items() if c["country_id"]==self.key}
        else:
            fields = ("name","country_id","type","x","y","industry","population")
            self.lookup["country_id"] = {k:c["name"] for k,c in self.countries.items()}
            self.lookup["type"] = TYPES
        for name in fields:
            line = panel(host)
            line.pack(fill="x",pady=3)
            label(line,FIELDS[name],DIM,9,width=13).pack(side="left")
            value = row.get(name,0 if name in ("population","industry","economy","infrastructure","development") else "")
            if name in self.lookup:
                lookup = self.lookup[name]
                self.lookup[name] = {k:f"{v}  ·  {k}" for k,v in lookup.items()}
                var = tk.StringVar(value=self.lookup[name].get(value,""))
                widget = ttk.Combobox(line,textvariable=var,state="readonly",width=14,
                                      values=sorted(self.lookup[name].values()))
            else:
                var = tk.StringVar(value=value)
                widget = entry(line,var,width=14)
            widget.pack(side="left",fill="x",expand=True,ipady=2)
            self.fields[name] = var
            var.trace_add("write",self.changed)
        tools = panel(host)
        tools.pack(fill="x",pady=4)
        actions = [("Drapeau…",self.flag_import),("Couleur…",self.pick_color)] if is_country else [
                   ("Placer sur la carte",self.move),("Capitale",lambda:self.fields["type"].set(self.lookup["type"]["capital"]))]
        for t,cmd in actions:
            btn(tools,t,cmd).pack(side="left",expand=True,fill="x",padx=1)
        self.apply_btn = btn(host,"Appliquer la fiche",self.commit,True)
        self.apply_btn.pack(fill="x",pady=5)
        line = panel(host)
        line.pack(fill="x")
        btn(line,"Centrer",self.focus).pack(side="left")
        btn(line,"Détails",lambda:details(self.w,self.key,public.encode(row).decode())).pack(side="left",padx=3)
        btn(line,"Supprimer",self.remove).pack(side="right")
        if is_country:
            btn(host,"+  Ville de cette nation",lambda:self.new_city(self.key)).pack(fill="x",pady=6)
        else:
            btn(host,"Voir la nation",lambda:self.select("countries",self.value("country_id"))).pack(fill="x",pady=6)
            if not seed:
                line = panel(host)
                line.pack(fill="x",pady=2)
                btn(line,"Redessiner" if row.get("boundary") else "Tracer le contour",self.begin_boundary).pack(side="left")
                if row.get("boundary"):
                    btn(line,"Effacer le tracé",self.erase_boundary).pack(side="right")
                neighbours = self.atlas.get("neighbours",{}).get(self.key,[])
                tid = self.atlas.get("territory_ids",{}).get(self.key,row.get("attt_territory_id"))
                if tid:
                    label(host,f"Territoire {tid}   •   {len(neighbours)} liens sortants",DIM,9).pack(anchor="w")
        label(host,"Calque • "+str(row.get("source_layer",row.get("source","projet"))),DIM,9,wraplength=255).pack(anchor="w")
        self.setting = False
        self.form_dirty = seed is not None

    def preview(self,data):
        if data:
            with Image.open(io.BytesIO(maps.binary(data))) as im:
                im.thumbnail((130,62))
                self.flag.photo = ImageTk.PhotoImage(im)
            self.flag.config(image=self.flag.photo,text="")

    def changed(self,*_):
        if not self.setting:
            self.form_dirty = True
            self.announce("Fiche modifiée   •   Appliquer ou Ctrl + S pour conserver",GOLD)

    def value(self,name):
        text = self.fields[name].get().strip()
        if name in self.lookup:
            return next((k for k,v in self.lookup[name].items() if v==text),"")
        if name in ("x","y","industry","population","economy","infrastructure","development"):
            try:
                n = float(text.replace(",","."))
                require(math.isfinite(n), "Nombre non fini")
                return int(n) if n.is_integer() else n
            except ValueError:
                raise ValueError("Nombre invalide • "+FIELDS[name]) from None
        return text

    def commit(self):
        require(self.draft is None,"Termine le contour en cours")
        if not self.fields:
            return
        values = {k:self.value(k) for k in self.fields}
        self.doc.apply(lambda p:editor.edit(p,self.kind,self.key,values,self.image))
        self.after_edit()

    def after_edit(self):
        self.refresh(self.kind,self.key if editor.find(self.doc.p,self.kind,self.key) else None)
        if self.pending:
            self.w.after_cancel(self.pending)
        self.pending = self.w.after(900,self.autosave)
        self.announce("Modification appliquée")

    def autosave(self):
        self.pending = None
        self.doc.autosave()
        self.announce("Copie de récupération actualisée   •   Ctrl + S pour enregistrer le projet",DIM)

    def step(self,forward):
        if not self.discard_form():
            return
        bg = self.doc.p.get("background"),self.doc.p["map_settings"]
        self.doc.step(forward)
        self.after_edit()
        if bg != (self.doc.p.get("background"),self.doc.p["map_settings"]):
            self.canvas.background()

    def add(self):
        if self.kind=="cities":
            return self.new_city(None)
        if not self.discard_form():
            return
        self.key = "N_"+uuid.uuid4().hex[:12]
        self.form(dict(name="Nouvelle nation",display_color="#30B9A5",capital_city_id=""))
        self.announce("Applique la nation puis ajoute sa première ville pour créer la capitale.",GOLD)

    def new_city(self,owner,x=0,y=0):
        if not self.discard_form():
            return
        require(self.countries,"Crée d’abord une nation")
        if not owner:
            owner = self.cities.get(self.key,{}).get("country_id",next(iter(self.countries)))
        require(owner in self.countries, "Applique d’abord la nation")
        self.switch("cities",force=True)
        self.key = "V_"+uuid.uuid4().hex[:12]
        self.form(dict(name="Nouvelle ville",country_id=owner,type="normal_city",x=x,y=y))
        self.announce("Choisis un nom et une nation, puis applique la fiche.",GOLD)

    def move(self):
        require(self.draft is None,"Termine le tracé du contour")
        self.placing = True
        self.announce("Clique sur la nouvelle position, puis applique la fiche.",GOLD)

    def place(self,x,y,force_new=False):
        if force_new:
            self.new_city(self.key if self.kind=="countries" else None,round(x,7),round(y,7))
        else:
            self.fields["x"].set(round(x,7))
            self.fields["y"].set(round(y,7))
            self.placing = False

    def remove(self):
        if messagebox.askyesno("Suppression","Supprimer cette fiche du projet ?"):
            self.doc.apply(lambda p:editor.delete(p,self.kind,self.key))
            self.after_edit()

    def pick_color(self):
        c = colorchooser.askcolor(maps.color(self.fields["display_color"].get()),parent=self.w)[1]
        if c:
            self.fields["display_color"].set(c)

    def import_image(self):
        path = filedialog.askopenfilename(filetypes=[("Images","*.png *.jpg *.jpeg *.webp *.bmp")])
        if path:
            with Image.open(path) as im:
                require(im.width*im.height<=16777216, "Image trop grande • 16 mégapixels maximum")
                raw = io.BytesIO()
                im.convert("RGBA").save(raw,"PNG")
                return maps.b64(raw.getvalue()),im.size

    def flag_import(self):
        result = self.import_image()
        if result:
            self.image = result[0]
            self.preview(self.image)
            self.changed()

    def change_background(self):
        if not self.discard_form():
            return
        result = self.import_image()
        if result:
            def update(p):
                p["background"] = result[0]
                if p["coordinate_system"]=="PIXELS":
                    p["map_settings"].update(map_width=result[1][0],map_height=result[1][1])
            self.doc.apply(update)
            self.after_edit()
            self.canvas.background()

    def layers(self):
        p = self.doc.p
        data = {k:p[k] for k in ("layers","layer_overrides","layer_conflicts","suppressed_city_ids","map_settings")}
        details(self.w,"Calques • provenance et remplacements",public.encode(data).decode())

    def overlay(self):
        if self.form_dirty:
            self.commit()
        path = filedialog.askopenfilename(initialdir=PACKAGES,
            title="Ajouter les fiches du projet • attt.json, scenario_info.json ou projet",filetypes=[("Carte ou manifeste","*.json")])
        if path:
            layer = maps.load(Path(path))
            before = self.doc.p
            self.doc.apply(lambda p:editor.overlay(p,layer))
            if before is self.doc.p:
                self.announce("Aucun ajout • les fiches sont déjà présentes",GOLD)
            else:
                self.after_edit()

    def settings(self):
        if self.form_dirty:
            self.commit()
        top = tk.Toplevel(self.w,bg=PANEL)
        top.title("Projet et alignement")
        p = self.doc.p
        form = {}
        for k,t in [("scenario_name","Nom"),("namespace","Identifiant permanent"),("era","Ère"),
                    ("background_offset_x","Décalage X"),("background_offset_y","Décalage Y"),
                    ("background_scale_x","Échelle X"),("background_scale_y","Échelle Y")]:
            label(top,t,DIM).pack(anchor="w",padx=18,pady=(6,0))
            var = tk.StringVar(value=p.get(k,p["map_settings"].get(k,1 if "scale" in k else 0)))
            form[k] = var
            widget = ttk.Combobox(top,textvariable=var,values=("unspecified","Era1","Era2","Era3"),state="readonly") if k=="era" else entry(top,var,40)
            widget.pack(padx=18,fill="x",ipady=3)
        def apply(p):
            for k,v in form.items():
                if k.startswith("background"):
                    n = float(v.get().replace(",","."))
                    require(math.isfinite(n) and ("scale" not in k or .01<=n<=100),"Échelle ou décalage invalide")
                    p["map_settings"][k] = n
                else:
                    p[k] = v.get().strip()
            require(maps.re.fullmatch(public.ID,p["namespace"]) and p["scenario_name"],"Nom ou identifiant invalide")
        def done():
            self.doc.apply(apply)
            self.after_edit()
            self.canvas.background()
            top.destroy()
        btn(top,"Appliquer",done,True).pack(pady=12)
        top.transient(self.w)
        top.grab_set()

    def check(self):
        require(self.draft is None,"Termine le contour en cours")
        if self.form_dirty:
            self.commit()
        maps.validate(self.doc.p)
        self.announce("Carte valide   •   Références, capitales, coordonnées et PNG contrôlés")

    def write(self):
        require(self.draft is None,"Termine le contour en cours")
        if self.form_dirty:
            self.commit()
        if not self.doc.path:
            return self.write_as()
        self.doc.write(self.doc.path)
        self.refresh(self.kind,self.key)
        self.announce("Projet enregistré   •   "+self.doc.path.name)
        return True

    def write_as(self):
        require(self.draft is None,"Termine le contour en cours")
        if self.form_dirty:
            self.commit()
        path = filedialog.asksaveasfilename(initialdir=PROJECTS,defaultextension=".json",
                title="Enregistrer dans Cartes",filetypes=[("Projet ATTT","*.json")])
        if path:
            self.doc.write(Path(path))
            self.refresh(self.kind,self.key)
            self.announce("Projet enregistré   •   "+self.doc.path.name)
            return True
        return False

    def export(self):
        self.check()
        v = 0
        while (PACKAGES/(self.doc.p["namespace"]+f"-0.1.{v}")).exists():
            v += 1
        version = simpledialog.askstring("Nouvelle version","Version du paquet • dossier Mods",
                                         initialvalue=f"0.1.{v}",parent=self.w)
        if version:
            result = maps.export(self.doc.p,version)
            messagebox.showinfo("Paquet validé",f"{result}\n\nCompatible avec le Planner. Activation en jeu indisponible.")

    def leave(self):
        if self.draft is not None:
            if not messagebox.askyesno("Contour","Abandonner le tracé en cours ?"):
                return False
            self.cancel_boundary()
        if self.doc.dirty or self.form_dirty:
            choice = messagebox.askyesnocancel("Projet","Enregistrer les modifications ?")
            if choice is None or (choice and not self.write()):
                return False
        if self.pending:
            self.w.after_cancel(self.pending)
            self.pending = None
        return True

    def replace(self,p,path=None):
        self.doc = editor.Document(p,path)
        self.load_views()
        self.refresh("countries",None)
        self.canvas.background()

    def open(self):
        path = filedialog.askopenfilename(initialdir=PROJECTS,title="Projet, attt.json ou scenario_info.json",
                                          filetypes=[("Carte ou manifeste","*.json")])
        if path and self.leave():
            file = Path(path)
            self.replace(maps.load(file),file if file.parent.resolve()==PROJECTS.resolve() else None)

    def new(self):
        if self.leave():
            self.replace(maps.blank())

    def recover(self):
        path = LOCAL/"recovery.json"
        require(path.exists(),"Aucune sauvegarde automatique disponible")
        if self.leave():
            self.replace(maps.load(path))

    def close(self):
        if self.leave():
            self.w.destroy()


def run():
    window = root("ATTT Map Planner • 2.0",1520,940)
    app = Planner(window)
    def ready():
        save(LOGS/"planner-ouverture.json",dict(window=window.title(),cities=len(app.cities),
             countries=len(app.countries),visible=len(app.canvas.points),flags=len(app.doc.p["images"])),LOGS)
    window.after(900,ready)
    window.mainloop()
