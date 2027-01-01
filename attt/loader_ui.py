"""Modloader 2.0 desktop. Both launch targets are independent local copies."""
from .i18n import t_, diagnostic
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tkinter import filedialog
from .ui import (root, panel, label, btn, tree, messagebox, details, tk, BG, PANEL,
                 CARD, DIM, GOLD, GREEN, TEXT, RED)
from . import launcher, public, releases
from .workspace import ROOT, PACKAGES, LOGS, LOCAL, save

REASONS = {
    "SIZE_MISMATCH":t_("Taille différente du catalogue"),
    "MOD_TARGET_OBSOLETE":t_("Ancienne cible absente du catalogue"),
    "MOD_TARGET_CONFLICT":t_("Deux contenus visent le même fichier"),
    "MOD_SCHEMA_DRIFT":t_("Ancienne structure de données • Decal et DecalSlots à préserver"),
    "MISSING_COUNTRIES":t_("Pays absents des définitions"),
    "MISSING_TERRITORIES":t_("Territoires absents des définitions"),
    "IDENTITY_CHANGES":t_("Identifiants réaffectés"),
    "HISTORICAL_CRC_MISMATCH":t_("CRC de la copie historique différent"),
    "BUNDLE_OUTSIDE_CATALOG":t_("Fichier ignoré par le catalogue"),
    "CRC_DEFERRED":t_("Gros CRC différé en analyse rapide"),
    "UNKNOWN_PROFILE":t_("Version du jeu non qualifiée")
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
        self.unavailable = {}
        top = panel(w,BG)
        top.pack(fill="x",padx=22,pady=16)
        label(top,"ATTT",GREEN,20,True).pack(side="left")
        label(top,"   MODLOADER   /   2.0",TEXT,14,True).pack(side="left")
        from .ui import preferences
        btn(top,"Paramètres / Settings",lambda:preferences(w)).pack(side="right",padx=4)
        for t,fn in [("Map Planner",self.planner),(t_("Journaux"),lambda:os.startfile(LOGS)),
                     (t_("Dossier des mods"),lambda:os.startfile(PACKAGES))]:
            btn(top,t,fn,t=="Map Planner").pack(side="right",padx=4)
        head = panel(w)
        head.pack(fill="x",padx=20)
        self.pick = btn(head,t_("Choisir le jeu…"),self.choose)
        self.pick.pack(side="right",padx=12)
        self.build = label(head,"Arms Trade Tycoon: Tanks",TEXT,13,True)
        self.build.pack(anchor="w",padx=14,pady=(8,1))
        self.path = label(head,"",DIM)
        self.path.pack(anchor="w",padx=14,pady=(0,8))
        bottom = panel(w)
        bottom.pack(side="bottom",fill="x",padx=20,pady=(5,16))
        self.launch_btn = btn(bottom,t_("Lancer la copie sans mods ATTT"),self.launch,True)
        self.launch_btn.pack(side="right",padx=12,pady=14)
        self.state = label(bottom,"",GOLD,11,True,wraplength=730)
        self.state.pack(anchor="w",padx=14,pady=(10,1))
        label(bottom,t_("Extended Nations • profil ATTTL distinct. La copie sans mods partage le profil d’origine."),DIM,9).pack(anchor="w",padx=14,pady=(0,10))
        bar = panel(w,BG)
        bar.pack(fill="x",padx=20,pady=10)
        self.summary = label(bar,t_("BIBLIOTHÈQUE"),DIM,10,True)
        self.summary.pack(side="left")
        self.full = btn(bar,t_("Analyse complète"),lambda:self.scan(True))
        self.full.pack(side="right",padx=3)
        self.quick = btn(bar,t_("Actualiser"),self.scan)
        self.quick.pack(side="right",padx=3)
        btn(bar,t_("Voir les anomalies"),self.diagnostics).pack(side="right",padx=3)
        if (LOGS/"projection-80.json").is_file():
            btn(bar,"Projection",self.projection).pack(side="right",padx=3)
        body = panel(w,BG)
        body.pack(fill="both",expand=True,padx=20,pady=(0,10))
        right = panel(body,width=380)
        right.pack(side="right",fill="y",padx=(10,0))
        right.pack_propagate(False)
        self.name = label(right,t_("Sélectionne un mod"),TEXT,14,True,wraplength=350)
        self.name.pack(anchor="w",padx=14,pady=(14,3))
        self.meta = label(right,"",GREEN,10,True)
        self.meta.pack(anchor="w",padx=14)
        self.openmap = btn(right,t_("Ouvrir cette carte dans le Planner"),self.open_map)
        self.openmap.pack(side="bottom",fill="x",padx=14,pady=10)
        self.simulate_btn = btn(right,t_("Simuler cet export hors jeu"),self.simulate,state="disabled")
        self.simulate_btn.pack(side="bottom",fill="x",padx=14)
        self.play_btn = btn(right,t_("Activer et lancer • essai privé"),self.launch_extended,True,state="disabled")
        self.play_btn.pack(side="bottom",fill="x",padx=14,pady=8)
        self.text = tk.Text(right,wrap="word",background=PANEL,fg=TEXT,relief="flat",padx=14,
                            pady=12,font=("Segoe UI",10),spacing3=5,cursor="arrow")
        self.text.pack(fill="both",expand=True)
        left = panel(body)
        left.pack(fill="both",expand=True)
        self.table = tree(left,[("name","Mod",170),("ver","Version",72),
                                ("type",t_("Origine"),95),("status",t_("État"),155)])
        self.table.tag_configure("blocked",foreground=RED)
        self.table.tag_configure("api",foreground=GREEN)
        self.table.tag_configure("warning",foreground=GOLD)
        self.table.bind("<<TreeviewSelect>>",self.select)
        self.signature = releases.signature()
        self.to_select = None
        self.scan()
        self.timer = self.w.after(1200,self.watch)
        self.w.bind("<Destroy>",self.stop_watch,add="+")

    def stop_watch(self,event):
        if event.widget==self.w:
            self.w.after_cancel(self.timer)

    def watch(self):
        try:
            if not self.future:
                changed = releases.signature()
                if self.signature!=changed:
                    updates = sorted(set(changed)-set(self.signature),key=lambda pair:pair[1])
                    self.to_select = updates[-1][0] if updates else None
                    self.signature = changed
                    self.scan()
        except OSError:
            pass
        finally:
            self.timer = self.w.after(1200,self.watch)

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
        ready = (ok and not self.unavailable.get(item[2]) and self.process is None and self.game and self.report and
                 self.report["profile"]=="steam-23853469")
        self.play_btn.config(state="normal" if ready else "disabled")

    def work(self,fn,done,msg):
        if self.future:
            return
        self.future = self.pool.submit(fn)
        self.busy(True)
        self.state.config(text=msg,fg=GOLD)
        def poll():
            if not self.future.done():
                self.w.after(100,poll)
                return
            future,self.future = self.future,None
            try:
                done(future.result())
            except Exception as exc:
                self.state.config(text=t_("Opération interrompue • ")+diagnostic(exc),fg=RED)
                save(LOGS/"erreur.txt",str(exc).encode(),LOGS)
            self.busy(False)
        poll()

    def choose(self):
        path = filedialog.askdirectory(title=t_("Dossier contenant ")+launcher.EXE)
        if path:
            if not (Path(path)/launcher.EXE).is_file():
                return messagebox.showerror(t_("Dossier"),t_("Exécutable du jeu introuvable"))
            self.game = Path(path)
            save(launcher.CHOICE,dict(path=path),LOCAL)
            self.scan()

    def scan(self,full=False):
        self.path.config(text=str(self.game or t_("Installation non détectée • sélection manuelle disponible")))
        self.work(lambda:launcher.inspect(self.game,full), self.show,
                  t_("Contrôle intégral des CRC • plusieurs minutes") if full else t_("Lecture des manifestes et des scénarios…"))

    def show(self,data):
        r,packages,failed,plan = data
        self.report = r
        self.rows.clear()
        self.unavailable.clear()
        self.table.delete(*self.table.get_children())
        def add(m,origin,status,tag,comments,path=None):
            key = self.table.insert("","end",values=(m["name"],m["version"],origin,status),tags=(tag,))
            self.rows[key] = (m,comments,path)
        for folder,m in sorted(packages,key=lambda row:public.version(row[1]["version"]),reverse=True):
            issues = [diagnostic(e) for e in plan["errors"] if m["id"] in e]
            text = "\n".join(issues) or t_("Manifeste et ressources vérifiés.")
            extended = m["id"]=="sab.extended-nations"
            if extended and m["name"]=="Untitled_ATTT_Map_Project":
                m = dict(m,name=t_("Extended Nations • carte API"))
            issue = diagnostic(releases.check_game(folder)) if extended else ""
            self.unavailable[folder] = issue
            note = (t_("Profil de sauvegarde distinct par carte. Steam doit être ouvert. "
                    "21 drapeaux et 80 définitions, dont les pays clients. Seul cet export sera utilisé.")
                    if extended else t_("Activation non disponible."))
            text += "\n\n"+note+"\n\n"+str(folder)
            archived = plan["selected_versions"][m["id"]] != m["version"]
            if archived:
                text = t_("Version précédente. Sélectionne-la pour rejouer sur cette carte.\n\n")+text
            if issue:
                text = issue+"\n\n"+str(folder)
            add(m,"API 0.1",t_("Planner uniquement") if issue else t_("Archivée") if archived else t_("Conflit de plan") if issues else t_("Essai privé") if extended else t_("Hors jeu"), "warning" if issues or issue else "api",
                text,folder if "map.project" in m["capabilities"] else None)
        for folder,error in failed:
            add(dict(name=folder.name,version="?",author="?",description=t_("Manifeste ou ressource invalide")),
                "API",t_("Invalide"),"blocked",diagnostic(error))
        if r:
            version = "1.1.11.1 (audit)" if r["profile"]!="unknown" else t_("non qualifiée")
            self.build.config(text=f"Arms Trade Tycoon: Tanks   •   {version}   /   Build {r['steam'].get('buildid','?')}")
            by_key = {m["key"]:m for m in r["mods"]}
            for folder in sorted((self.game/"Mods").glob("*/mod.json")):
                key = folder.parent.name
                try:
                    meta = public.decode(folder.read_bytes())
                    m = {k:str(meta.get(k,"?")) for k in ("name","version","author","description")}
                except public.ERRORS:
                    m = dict(name=key,version="?",author="?",description=t_("Manifeste illisible"))
                errors = [explain(f) for f in r["findings"] if
                          f.get("mod")==key or key in f.get("mods",[])]
                if key not in by_key:
                    errors.append(t_("Paquet non analysé"))
                add(m,t_("Historique du jeu"),"Incompatible" if errors else t_("Non qualifié"),
                    "blocked" if errors else "warning","\n\n".join(errors) or t_("Activation non validée."))
            inv = r["inventory"]
            self.summary.config(text=f"{len(self.rows)} MODS   /   {inv.get('physical','?')} BUNDLES   /   CRC {inv.get('crc_checked','?')}"+t_(" sur ")+f"{inv.get('crc_declared','?')}")
            blocked = any(f["scope"]=="installation" and f["level"]=="error" for f in r["findings"])
            self.state.config(text=(t_("Steam incohérent • lancement direct bloqué") if blocked else t_("Installation analysée"))
                              +t_("   /   Essais sur copies uniquement"),fg=GOLD if blocked else GREEN)
        else:
            self.state.config(text=t_("Sélectionne le répertoire Steam."),fg=GOLD)
        self.plan = plan
        save(LOGS/"modloader-ouverture.json",dict(window=self.w.title(),game=str(self.game),
             packages=len(self.rows),profile=r["profile"] if r else None),LOGS)
        self.openmap.config(state="disabled")
        if self.rows:
            chosen = next((k for k,(_,_,p) in self.rows.items() if p and p.name==self.to_select),next(iter(self.rows)))
            self.table.selection_set(chosen)
            self.table.see(chosen)
            self.to_select = None
            self.select()

    def select(self,event=None):
        keys = self.table.selection()
        self.enable_simulation()
        if keys:
            m,comments,path = self.rows[keys[0]]
            self.name.config(text=m["name"])
            self.meta.config(text=f"{m['author']}   /   {m['version']}")
            self.text.config(state="normal")
            self.text.delete("1.0","end")
            desc = m["description"]
            if path and desc=="Carte • unspecified":
                desc = t_("Carte • toutes les ères")
            elif path and desc.startswith("Carte • "):
                desc = t_("Carte • ")+desc[8:]
            self.text.insert("1.0",desc+"\n\n"+comments)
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
            self.state.config(text=t_("Simulation hors jeu terminée • aucun mod activé"),fg=GREEN)
            lines = [report["package"],self.unavailable.get(path) or t_("Simulation seule. Le lancement reste une action séparée."),
                     t_("Modifications géographiques proposées • ")+str(len(report["operations"])),
                     t_("Champs réservés au Planner • ")+(", ".join(report["planner_only"]) or t_("aucun")),
                     t_("Les identifiants 65 à 80 et l’affichage des drapeaux restent expérimentaux.")]
            if report["operations"]:
                lines.append(t_("Deux bundles de laboratoire reconstruits et relus. Huit scénarios contrôlés."))
            else:
                lines.append(t_("Aucune différence convertible avec la carte de départ."))
            details(self.w,t_("Simulation de carte"), "\n".join(lines)+"\n\n"+public.encode(report).decode())
        self.work(lambda:simulate(path),display,t_("Validation des modifications sur la projection hors jeu…"))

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
            lines = [t_("Ordre du plan API"),*self.plan["order"],*map(diagnostic,self.plan["errors"]),""]
            if self.report:
                lines += [f"{f['scope']}   /   {explain(f)}" for f in self.report["findings"]]
            details(self.w,t_("Diagnostic de compatibilité"),"\n".join(lines))

    def projection(self):
        data = public.decode((LOGS/"projection-80.json").read_bytes())
        lines = [t_("EXTENDED NATIONS   /   PROJECTION HORS JEU"),
                 t_("Export initial 0.1.0 • rapport hors jeu."),
                 t_("16 identités historiques conservées. Les nouveaux numéros 65 à 80 restent expérimentaux."),
                 t_("Porto Rico suit le projet et le territoire 189 est attribué au Monténégro."),
                 "", t_("Scénarios • pays / territoires attribués / liens diplomatiques vérifiés")]
        for name,row in data["scenarios"].items():
            lines.append(f"{name}   {row['countries']} / {row['assigned']} / {row['diplomacy_checked']}")
        lines.extend(["",t_("Détails techniques"),public.encode(data).decode()])
        details(self.w,t_("Projection d’Extended Nations"), "\n".join(lines))

    def launch(self):
        if messagebox.askokcancel(t_("Copie de test • sans mods ATTT"),
            t_("Vérifier puis lancer la copie locale ?\n\nDeux fichiers proviennent des témoins historiques. "
            "La copie partage le profil Windows et Steam. Ne charge aucune partie personnelle pendant les essais.")):
            self.begin_launch()

    def launch_extended(self):
        if self.play_btn["state"]!="normal":
            return
        folder = self.rows[self.table.selection()[0]][2]
        if messagebox.askokcancel(t_("Extended Nations • essai en jeu"),
            folder.name+t_("\n\nCopie indépendante, profil Unity ATTTL. Les identifiants 65 à 80 et les drapeaux "
            "restent expérimentaux. Steam et le Workshop peuvent rester connectés.\n\n"
            "Utilise une nouvelle partie de test. Si tes parties personnelles apparaissent, quitte le jeu. "
            "L’activation concerne uniquement ce lancement. Continuer ?")):
            self.begin_launch(folder)

    def begin_launch(self,folder=None):
        if self.future or self.process is not None or not self.report or self.report["profile"]!="steam-23853469":
            raise ValueError(t_("Le profil de jeu doit être validé avant le lancement"))
        if folder:
            from . import play
            # Only this release is activated. Other installed mods remain inactive.
            if releases.signature()!=self.signature:
                raise ValueError(t_("Contenu de la version modifié. Actualise la bibliothèque."))
            if issue:=releases.check_game(folder):
                raise ValueError(diagnostic(issue))
            self.work(lambda:play.start(self.game,folder),self.monitor,t_("Extended Nations • préparation et contrôle de la copie privée…"))
        else:
            self.work(lambda:launcher.start(self.game),self.monitor,t_("Vérification des 116 fichiers de la copie…"))

    def monitor(self,started):
        self.process,self.log = started
        self.state.config(text=t_("Processus de test démarré • menu à vérifier en jeu"),fg=GREEN)
        def poll():
            code = self.process.poll()
            status = launcher.launch_observation(self.log,code)
            if getattr(self,"observation",None)!=status:
                self.observation = status
                save(LOGS/(self.log.stem+"-suivi.json"),status,LOGS)
            if code is None:
                if status["graphics"]:
                    self.state.config(text=("Extended Nations • " if status["attt_mods"] else "")+t_("Direct3D initialisé • menu à vérifier en jeu"),fg=GREEN)
                self.w.after(1200,poll)
            else:
                self.process = None
                self.state.config(text=t_("Fin du processus • code ")+f"{code} • {status['network_errors']}"+t_(" erreur(s) réseau"),fg=GOLD)
                self.busy(bool(self.future))
        poll()


def run():
    window = root("ATTT Modloader • 2.0",1270,810)
    Loader(window)
    window.mainloop()
