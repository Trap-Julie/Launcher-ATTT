"""Modloader 2.0 desktop. The only launch target is the verified private stage."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tkinter import filedialog
from .ui import (root, panel, label, btn, tree, messagebox, details, tk, BG, PANEL,
                 CARD, DIM, GOLD, GREEN, TEXT, RED)
from . import launcher, public
from .workspace import ROOT, PACKAGES, LOGS, LOCAL, save

REASONS = {
    "SIZE_MISMATCH":"Taille différente du catalogue",
    "MOD_TARGET_OBSOLETE":"Ancienne cible absente du catalogue",
    "MOD_TARGET_CONFLICT":"Deux contenus visent le même fichier",
    "MOD_SCHEMA_DRIFT":"Ancienne structure de données • Decal et DecalSlots à préserver",
    "MISSING_COUNTRIES":"Pays absents des définitions",
    "MISSING_TERRITORIES":"Territoires absents des définitions",
    "IDENTITY_CHANGES":"Identifiants réaffectés",
    "HISTORICAL_CRC_MISMATCH":"CRC de la copie historique différent",
    "BUNDLE_OUTSIDE_CATALOG":"Fichier ignoré par le catalogue",
    "CRC_DEFERRED":"Gros CRC différé en analyse rapide",
    "UNKNOWN_PROFILE":"Version du jeu non qualifiée"
}


def explain(f):
    return " • ".join(str(x) for x in (REASONS.get(f["code"],f["code"]),f.get("scenario"),
                     f.get("count"),f.get("file"),f.get("reason"),f.get("names")) if x)


class Loader:
    def __init__(self,w):
        self.w = w
        self.game = launcher.discover()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.process = self.report = self.future = None
        self.rows = {}
        top = panel(w,BG)
        top.pack(fill="x",padx=22,pady=16)
        label(top,"ATTT",GREEN,20,True).pack(side="left")
        label(top,"   MODLOADER   /   2.0",TEXT,14,True).pack(side="left")
        for t,fn in [("Map Planner",self.planner),("Journaux",lambda:os.startfile(LOGS)),
                     ("Dossier des mods",lambda:os.startfile(PACKAGES))]:
            btn(top,t,fn,t=="Map Planner").pack(side="right",padx=4)
        head = panel(w)
        head.pack(fill="x",padx=20)
        self.pick = btn(head,"Choisir le jeu…",self.choose)
        self.pick.pack(side="right",padx=12)
        self.build = label(head,"Arms Trade Tycoon: Tanks",TEXT,13,True)
        self.build.pack(anchor="w",padx=14,pady=(8,1))
        self.path = label(head,"",DIM)
        self.path.pack(anchor="w",padx=14,pady=(0,8))
        bottom = panel(w)
        bottom.pack(side="bottom",fill="x",padx=20,pady=(5,16))
        self.launch_btn = btn(bottom,"Lancer la copie sans mods ATTT",self.launch,True)
        self.launch_btn.pack(side="right",padx=12,pady=14)
        self.state = label(bottom,"",GOLD,11,True,wraplength=730)
        self.state.pack(anchor="w",padx=14,pady=(10,1))
        label(bottom,"La copie locale partage le profil Windows. Le Workshop reste géré par Steam.",DIM,9).pack(anchor="w",padx=14,pady=(0,10))
        bar = panel(w,BG)
        bar.pack(fill="x",padx=20,pady=10)
        self.summary = label(bar,"BIBLIOTHÈQUE",DIM,10,True)
        self.summary.pack(side="left")
        self.full = btn(bar,"Analyse complète",lambda:self.scan(True))
        self.full.pack(side="right",padx=3)
        self.quick = btn(bar,"Actualiser",self.scan)
        self.quick.pack(side="right",padx=3)
        btn(bar,"Voir les anomalies",self.diagnostics).pack(side="right",padx=3)
        if (LOGS/"projection-80.json").is_file():
            btn(bar,"Projection",self.projection).pack(side="right",padx=3)
        body = panel(w,BG)
        body.pack(fill="both",expand=True,padx=20,pady=(0,10))
        right = panel(body,width=380)
        right.pack(side="right",fill="y",padx=(10,0))
        right.pack_propagate(False)
        self.name = label(right,"Sélectionne un mod",TEXT,14,True,wraplength=350)
        self.name.pack(anchor="w",padx=14,pady=(14,3))
        self.meta = label(right,"",GREEN,10,True)
        self.meta.pack(anchor="w",padx=14)
        self.openmap = btn(right,"Ouvrir cette carte dans le Planner",self.open_map)
        self.openmap.pack(side="bottom",fill="x",padx=14,pady=10)
        self.simulate_btn = btn(right,"Simuler cet export hors jeu",self.simulate,state="disabled")
        self.simulate_btn.pack(side="bottom",fill="x",padx=14)
        self.text = tk.Text(right,wrap="word",background=PANEL,fg=TEXT,relief="flat",padx=14,
                            pady=12,font=("Segoe UI",10),spacing3=5,cursor="arrow")
        self.text.pack(fill="both",expand=True)
        left = panel(body)
        left.pack(fill="both",expand=True)
        self.table = tree(left,[("name","Mod",170),("ver","Version",72),
                                ("type","Origine",95),("status","État",155)])
        self.table.tag_configure("blocked",foreground=RED)
        self.table.tag_configure("api",foreground=GREEN)
        self.table.tag_configure("warning",foreground=GOLD)
        self.table.bind("<<TreeviewSelect>>",self.select)
        self.scan()

    def busy(self,yes):
        for b in (self.pick,self.quick,self.full):
            b.config(state="disabled" if yes else "normal")
        ready = (not yes and self.game and self.report and self.report["profile"]=="steam-23853469"
                 and (ROOT/"s/diagnostic.json").exists() and self.process is None)
        self.launch_btn.config(state="normal" if ready else "disabled")
        self.enable_simulation()

    def enable_simulation(self):
        chosen = self.table.selection()
        item = self.rows.get(chosen[0]) if chosen else None
        ok = (item and item[2] and item[0]["id"]=="sab.extended-nations" and
              not self.future and (LOGS/"projection-80.json").is_file())
        self.simulate_btn.config(state="normal" if ok else "disabled")

    def work(self,fn,done,msg):
        if self.future:
            return
        self.busy(True)
        self.state.config(text=msg,fg=GOLD)
        self.future = self.pool.submit(fn)
        def poll():
            if not self.future.done():
                self.w.after(100,poll)
                return
            future,self.future = self.future,None
            try:
                done(future.result())
            except Exception as exc:
                self.state.config(text="Opération interrompue • "+str(exc),fg=RED)
                save(LOGS/"erreur.txt",str(exc).encode(),LOGS)
            self.busy(False)
        poll()

    def choose(self):
        path = filedialog.askdirectory(title="Dossier contenant "+launcher.EXE)
        if path:
            if not (Path(path)/launcher.EXE).is_file():
                return messagebox.showerror("Dossier","Exécutable du jeu introuvable")
            self.game = Path(path)
            save(launcher.CHOICE,dict(path=path),LOCAL)
            self.scan()

    def scan(self,full=False):
        self.path.config(text=str(self.game or "Installation non détectée • sélection manuelle disponible"))
        self.work(lambda:launcher.inspect(self.game,full), self.show,
                  "Contrôle intégral des CRC • plusieurs minutes" if full else "Lecture des manifestes et des scénarios…")

    def show(self,data):
        r,packages,failed,plan = data
        self.report = r
        self.rows.clear()
        self.table.delete(*self.table.get_children())
        def add(m,origin,status,tag,comments,path=None):
            key = self.table.insert("","end",values=(m["name"],m["version"],origin,status),tags=(tag,))
            self.rows[key] = (m,comments,path)
        for folder,m in packages:
            issues = [e for e in plan["errors"] if m["id"] in e]
            text = "\n".join(issues) or "Paquet validé pour le travail hors jeu."
            text += "\n\nAucune activation en jeu disponible pour cette API.\n\n"+str(folder)
            archived = plan["selected_versions"][m["id"]] != m["version"]
            if archived:
                text = "Version archivée. Le plan examine la version la plus récente.\n\n"+str(folder)
            add(m,"API 0.1","Archivée" if archived else "Conflit de plan" if issues else "Hors jeu", "warning" if issues else "api",
                text,folder if "map.project" in m["capabilities"] else None)
        for folder,error in failed:
            add(dict(name=folder.name,version="?",author="?",description="Manifeste ou ressource invalide"),
                "API","Invalide","blocked",error)
        if r:
            version = "1.1.11.1 (audit)" if r["profile"]!="unknown" else "non qualifiée"
            self.build.config(text=f"Arms Trade Tycoon: Tanks   •   {version}   /   Build {r['steam'].get('buildid','?')}")
            by_key = {m["key"]:m for m in r["mods"]}
            for folder in sorted((self.game/"Mods").glob("*/mod.json")):
                key = folder.parent.name
                try:
                    meta = public.decode(folder.read_bytes())
                    m = {k:str(meta.get(k,"?")) for k in ("name","version","author","description")}
                except public.ERRORS:
                    m = dict(name=key,version="?",author="?",description="Manifeste illisible")
                errors = [explain(f) for f in r["findings"] if
                          f.get("mod")==key or key in f.get("mods",[])]
                if key not in by_key:
                    errors.append("Paquet non analysé")
                add(m,"Historique","Incompatible" if errors else "Non qualifié",
                    "blocked" if errors else "warning","\n\n".join(errors) or "Activation non validée.")
            inv = r["inventory"]
            self.summary.config(text=f"{len(self.rows)} MODS   /   {inv.get('physical','?')} BUNDLES   /   CRC {inv.get('crc_checked','?')} sur {inv.get('crc_declared','?')}")
            blocked = any(f["scope"]=="installation" and f["level"]=="error" for f in r["findings"])
            self.state.config(text=("Steam incohérent • lancement direct bloqué" if blocked else "Installation analysée")
                              +"   /   Activation API indisponible",fg=GOLD if blocked else GREEN)
        else:
            self.state.config(text="Sélectionne le répertoire Steam.",fg=GOLD)
        self.plan = plan
        save(LOGS/"modloader-ouverture.json",dict(window=self.w.title(),game=str(self.game),
             packages=len(self.rows),profile=r["profile"] if r else None),LOGS)
        self.openmap.config(state="disabled")
        if self.rows:
            self.table.selection_set(next(iter(self.rows)))

    def select(self,event=None):
        keys = self.table.selection()
        self.enable_simulation()
        if keys:
            m,comments,path = self.rows[keys[0]]
            self.name.config(text=m["name"])
            self.meta.config(text=f"{m['author']}   /   {m['version']}")
            self.text.config(state="normal")
            self.text.delete("1.0","end")
            self.text.insert("1.0",m["description"]+"\n\n"+comments)
            self.text.config(state="disabled")
            self.openmap.config(state="normal" if path else "disabled")

    def open_map(self):
        path = self.rows[self.table.selection()[0]][2]
        if path:
            self.planner(path/"attt.json")

    def simulate(self):
        from .preview import simulate
        path = self.rows[self.table.selection()[0]][2]
        def display(report):
            self.state.config(text="Simulation hors jeu terminée • aucun mod activé",fg=GREEN)
            lines = [report["package"],"Lancement de jeu désactivé pour ces données.",
                     f"Modifications géographiques proposées • {len(report['operations'])}",
                     "Champs réservés au Planner • "+(", ".join(report["planner_only"]) or "aucun"),
                     "Les identifiants 65 à 80 et l’affichage des drapeaux restent expérimentaux."]
            if report["operations"]:
                lines.append("Deux bundles de laboratoire reconstruits et relus. Huit scénarios contrôlés.")
            else:
                lines.append("Aucune différence convertible avec la carte de départ.")
            details(self.w,"Simulation de carte", "\n".join(lines)+"\n\n"+public.encode(report).decode())
        self.work(lambda:simulate(path),display,"Validation des modifications sur la projection hors jeu…")

    def planner(self,path=None):
        from .planner_ui import Planner
        top = tk.Toplevel(self.w,bg=BG)
        top.title("ATTT Map Planner • 2.0")
        top.geometry(f"{min(top.winfo_screenwidth()-32,1520)}x{min(top.winfo_screenheight()-90,940)}")
        top.minsize(1040,680)
        top.app = Planner(top)
        if path:
            from .maps import load
            top.app.replace(load(path))

    def diagnostics(self):
        if hasattr(self,"plan"):
            lines = ["Ordre du plan API",*self.plan["order"],*self.plan["errors"],""]
            if self.report:
                lines += [f"{f['scope']}   /   {explain(f)}" for f in self.report["findings"]]
            details(self.w,"Diagnostic de compatibilité","\n".join(lines))

    def projection(self):
        data = public.decode((LOGS/"projection-80.json").read_bytes())
        lines = ["EXTENDED NATIONS   /   PROJECTION HORS JEU",
                 "Export initial 0.1.0 • validation du rendu en attente.",
                 "16 identités historiques conservées. Les nouveaux numéros 65 à 80 restent expérimentaux.",
                 "Porto Rico suit le projet et le territoire 189 est attribué au Monténégro.",
                 "", "Scénarios • pays / territoires attribués / liens diplomatiques vérifiés"]
        for name,row in data["scenarios"].items():
            lines.append(f"{name}   {row['countries']} / {row['assigned']} / {row['diplomacy_checked']}")
        lines.extend(["","Détails techniques",public.encode(data).decode()])
        details(self.w,"Projection d’Extended Nations", "\n".join(lines))

    def launch(self):
        if messagebox.askokcancel("Copie de test • sans mods ATTT",
            "Vérifier puis lancer la copie locale ?\n\nDeux fichiers proviennent des témoins historiques. "
            "La copie partage le profil Windows et Steam. Ne charge aucune partie personnelle pendant les essais."):
            self.begin_launch()

    def begin_launch(self):
        if self.future or self.process is not None or not self.report or self.report["profile"]!="steam-23853469":
            raise ValueError("Le profil de jeu doit être validé avant le lancement")
        self.work(lambda:launcher.start(self.game),self.monitor,"Vérification des 116 fichiers de la copie…")

    def monitor(self,started):
        self.process,self.log = started
        self.state.config(text="Processus de test démarré • menu à vérifier en jeu",fg=GREEN)
        def poll():
            code = self.process.poll()
            status = launcher.launch_observation(self.log,code)
            if getattr(self,"observation",None)!=status:
                self.observation = status
                save(LOGS/(self.log.stem+"-suivi.json"),status,LOGS)
            if code is None:
                if status["graphics"]:
                    self.state.config(text="Direct3D initialisé • menu à vérifier en jeu",fg=GREEN)
                self.w.after(1200,poll)
            else:
                self.process = None
                self.state.config(text=f"Fin du processus • code {code} • {status['network_errors']} erreur(s) réseau",fg=GOLD)
                self.busy(bool(self.future))
        poll()


def run():
    window = root("ATTT Modloader • 2.0",1270,810)
    Loader(window)
    window.mainloop()
