"""Steam discovery and verified launch. No deploy/restore or Steam URI fallback."""
import os
from pathlib import Path
import re
import subprocess
from datetime import datetime
from . import catalog, domain, profile, unity, public
from .api import analyze
from .workspace import ROOT, LOCAL, LOGS, PACKAGES, save

TITLE = "Arms Trade Tycoon Tanks"
EXE = TITLE+".exe"
STAGE = ROOT/"s/c/g"
CHOICE = LOCAL/"game.json"


def installs():
    if CHOICE.exists():
        yield Path(public.decode(CHOICE.read_bytes())["path"])
    steam = Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Steam"
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as key:
                steam = Path(winreg.QueryValueEx(key,"SteamPath")[0])
        except OSError:
            pass
    libraries = [steam]
    vdf = steam/"steamapps/libraryfolders.vdf"
    if vdf.exists():
        libraries.extend(Path(x.replace("\\\\","\\")) for x in
                         re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8-sig")))
    libraries.append(Path(r"D:\SteamLibrary"))
    for library in libraries:
        base = library/"steamapps"
        try:
            meta = catalog.manifest((base/"appmanifest_1662210.acf").read_text(encoding="utf-8-sig"))
            folder = meta["installdir"]
            if Path(folder).name == folder:
                yield base/"common"/folder
        except public.ERRORS:
            continue


def discover():
    return next((g for g in installs() if (g/EXE).is_file() and (g/catalog.AA/"settings.json").is_file()),None)


def inspect(game,full=False):
    report = analyze(game,full=full) if game else None
    if report:
        save(LOGS/("steam-complet.json" if full else "steam-rapide.json"),report,LOGS)
    packages, failed = [], []
    for folder in sorted(PACKAGES.iterdir()):
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        try:
            meta, _ = public.read(folder)
            packages.append((folder,meta))
        except public.ERRORS as exc:
            failed.append((folder,str(exc)))
    # One candidate per ID. Keep older builds browsable as archived versions.
    latest = {}
    for _,m in packages:
        key = m["id"]
        latest[key] = max(latest.get(key, ()), public.version(m["version"]))
    result = public.resolve([m for _,m in packages if public.version(m["version"])==latest[m["id"]]])
    result["selected_versions"] = {k:".".join(map(str,v)) for k,v in latest.items()}
    save(LOGS/"plan-api.json",dict(result,invalid=[(p.name,msg) for p,msg in failed]),LOGS)
    return report,packages,failed,result


def validate_stage(game):
    """Profile-specific check for the private base copy. Never launches an unknown build."""
    check = unity.require
    current = catalog.manifest((game.parents[1]/"appmanifest_1662210.acf").read_text(encoding="utf-8-sig"))
    check(profile.known(current,catalog.read(game/catalog.AA)) and game.name==current["installdir"],
          "Le build installé a changé. Copie à requalifier.")
    check(STAGE.resolve()==STAGE and STAGE.is_dir(),"Copie de test absente ou redirigée")
    lock = public.decode((ROOT/"s/hashes.json").read_bytes())
    proof = public.decode((ROOT/"s/diagnostic.json").read_bytes())
    check(not proof["plan"]["blockers"] and proof["inventory"]["crc_checked"]==13 and
          all(r["crc_status"]=="ok" for r in proof["catalog"]["files"].values() if r["crc"]),
          "Contrôle intégral de la copie requis")
    check({f.relative_to(STAGE).as_posix() for f in STAGE.rglob("*") if f.is_file()}==set(lock),
          "Contenu de la copie de test modifié")
    for rel, expected in lock.items():
        path = STAGE/rel
        check(path.resolve()==path and path.stat().st_nlink==1 and catalog.sha(path)==expected,
              "Fichier de test différent • "+rel)
    check(lock[EXE]==catalog.sha(game/EXE) and lock["GameAssembly.dll"]==catalog.sha(game/"GameAssembly.dll"),
          "Exécutables différents du jeu installé")
    report = analyze(STAGE,full=False,mods=[])
    check(report["profile"]=="steam-23853469" and not report["plan"]["blockers"] and
          not report["inventory"]["outside"],"Références incompatibles dans la copie")
    old = game/"Backup/originals"/catalog.REL
    active = STAGE/catalog.REL
    config = next(old.glob("gameconfig_assets_*.bundle"))
    check(catalog.sha(config)=="b4ac589a8a712131f54ec1168c9b9b293c3293ccefb720b8adb6154a220ba106",
          "Témoin de définition non reconnu")
    ref,_ = profile.config(unity.payloads(config)["GameConfig"])
    definitions,_ = profile.config(unity.payloads(next(active.glob("gameconfig_assets_*.bundle")))["GameConfig"])
    check(ref==definitions,"Identités historiques divergentes")
    for prefix, checksum in (
        ("atlases","3335c191d6674db442591a4d278c2acd2159c32f541c1b43aff5b673cf990a7d"),
        ("predefinedstates","c2f3155bafa3bbbd060ebcdacd94544f03c8483794d8f0971daabad4c3994dbc")):
        check(catalog.sha(next(active.glob(prefix+"_assets_*.bundle")))==checksum,
              "Témoin historique différent • "+prefix)
    states = unity.payloads(next(active.glob("predefinedstates_assets_*.bundle")))
    check(len(states)==8,"Huit scénarios attendus")
    for name,value in states.items():
        row = domain.compare(profile.state(value),definitions,ref)
        check(not row["identity_changes"] and not any(row["origin_references"].values()),name)
    save(LOGS/"verification-copie.json",dict(files=len(lock),crc=13,scenarios=len(states),
         definitions_equal=True,steam_certified=False,mods_applied=[]),LOGS)
    return STAGE/EXE


def start(game):
    program = validate_stage(game)
    log = LOGS/("Unity-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".log")
    process = subprocess.Popen([str(program),"-logFile",str(log),"-screen-fullscreen","0",
                                "-screen-width","1280","-screen-height","720"],cwd=STAGE)
    return process,log


def launch_observation(log,code=None):
    """Only claim facts observable in this copy's Unity log."""
    data = ""
    try:
        with log.open("rb") as stream:
            data = stream.read(1024*1024).decode("utf-8",errors="replace")
    except OSError:
        pass
    return dict(log=log.name,code=code,unity="Initialize engine version:" in data,
                graphics="Direct3D:" in data and "Renderer:" in data,
                shutdown="Input System module state changed to: Shutdown." in data,
                network_errors=data.count("Curl error"),menu_confirmed=None,
                attt_mods=["sab.extended-nations"] if log.name.startswith("Extended-") and log.with_suffix(".json").exists() else [],
                critical=[line[:300] for line in data.splitlines() if re.search(
                    r"Exception|CRC Mismatch|Fatal error|Crash!!!|failed to load|unable to read|Error while",line,re.I)][:12])
