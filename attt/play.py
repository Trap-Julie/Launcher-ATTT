"""Private Extended Nations runtime for Steam build 23853469. No deployment to Steam."""
import base64
import json
import shutil
import struct
import subprocess
from datetime import datetime
from . import catalog, launcher, maps, preview, profile, public, rebase, unity
from .workspace import ROOT, LOGS, LOCAL, save, inside
from .unity import require

PLAY = ROOT/"v/c/g"
DATA = catalog.AA.parents[1]
COMPANY = "ATTTL"
PRODUCT = "ATTT Extended Nations 3"
SEED_HASH = "c6f553e037ba4450ae0d9d09346f1560617a3cf433f9c08886b090324f8a5606"
ATLAS_HASH = "76c3bcf840844ae33f5ab27970b261ece6432e5cc2ac2a5e4dbbbb01754cc4b1"
ALIAS = {"IRAN_1914":"IRN","MONTENEGRO_1914":"MNE"}
SCRATCH = LOCAL/"play"


def product_for(manifest):
    # Restoring identical resources must also restore access to that campaign.
    initial = public.decode(preview.SEED.read_bytes())["resources"]
    if manifest["resources"]==initial:
        return PRODUCT
    return "ATTT EN "+public.digest(public.encode(manifest["resources"]))[:15]


def isolated_settings(raw,product=PRODUCT):
    """Same-length PlayerSettings strings. No change to binary code or Steam AppID."""
    old = launcher.TITLE.encode()
    new = product.encode()
    data = bytearray(raw)
    positions = [start for _,_,typ,start,n in unity.object_table(raw) if typ==129]
    require(len(positions)==1 and len(old)==len(new),"PlayerSettings inconnu")
    offset = positions[0]+40
    require(raw[offset:offset+5]==b"FunGI" and raw[offset+12:offset+35]==old,"Profil Unity différent")
    data[offset:offset+5] = COMPANY.encode()
    data[offset+12:offset+35] = new
    return bytes(data)


def recatalog(raw,changes):
    """Rebuild variable-length options and relocate every affected extra-data offset."""
    cat = json.loads(raw)
    files = catalog.decode(cat)["files"]
    table = bytearray(base64.b64decode(cat["m_EntryDataString"]))
    extra = base64.b64decode(cat["m_ExtraDataString"])
    edits = []
    for name,item in changes.items():
        p = struct.unpack_from("<i",table,20+28*files[name]["entry"])[0]
        require(catalog.options(extra,p)==(files[name]["size"],files[name]["crc"]),"Bundle de référence inattendu")
        p += 1
        p += 1+extra[p]
        p += 1+extra[p]
        size, = struct.unpack_from("<I",extra,p)
        end = p+4+size
        opts = json.loads(extra[p+4:end].decode("utf-16le"))
        require(not opts["m_UseUWRForLocalBundles"],"Fichier distant refusé")
        opts.update(m_BundleSize=item["size"],m_Crc=item["crc"],m_Hash=item["sha256"][:32])
        encoded = json.dumps(opts,separators=(",",":")).encode("utf-16le")
        edits.append((p,end,struct.pack("<I",len(encoded))+encoded))
    for p,end,replacement in sorted(edits,reverse=True):
        extra = extra[:p]+replacement+extra[end:]
        for off in range(20,len(table),28):
            ref, = struct.unpack_from("<i",table,off)
            if ref>=end:
                struct.pack_into("<i",table,off,ref+len(replacement)-(end-p))
    cat["m_EntryDataString"] = base64.b64encode(table).decode()
    cat["m_ExtraDataString"] = base64.b64encode(extra).decode()
    result = catalog.decode(cat)
    for name,row in files.items():
        if name in changes:
            row.update(size=changes[name]["size"],crc=changes[name]["crc"])
    require(result["files"]==files,"Catalogue incohérent")
    return json.dumps(cat,separators=(",",":"),ensure_ascii=False).encode()


def content(game,folder):
    from tools.flags_lab import read
    require(catalog.sha(preview.SEED)==SEED_HASH,"Carte de départ modifiée")
    seed = maps.load(preview.SEED)
    current = maps.load(folder/"attt.json")
    changes,skipped = preview.diff(seed,current)
    require(not skipped,"Modifications non prises en charge en jeu • "+", ".join(skipped))
    model,states,meta,info = rebase.project(game,seed)
    preview.apply(model,states,meta,changes,current["era"])
    cfg = model["Collections"]
    countries = rebase.unique(cfg["Country"])
    atlas = LOCAL/"atlas/twenty-one/B.bundle"
    require(catalog.sha(atlas)==ATLAS_HASH,"Drapeaux de référence modifiés")
    engine,nodes,data = read(atlas)
    rows = list(unity.object_table(data[:nodes[0][1]]))
    ids = [r[1] for r in rows]
    require(ids==sorted(set(ids)),"Ordre des PathID invalide")
    names = [data[s+4:s+4+struct.unpack_from("<I",data,s)[0]].decode() for _,_,t,s,n in rows if t==213]
    flags = {}
    for key,i in meta["country_ids"].items():
        if key.startswith("C0"):
            continue
        icon = "sprite_icon_ext_"+ALIAS.get(key,key).lower()
        require(names.count(icon)==1,"Sprite manquant • "+icon)
        countries[i]["IconKey"] = icon
        flags[key] = dict(id=i,icon=icon)
    require(len(flags)==21 and len(countries)==80,"Correspondance des drapeaux incomplète")
    clean = launcher.STAGE/catalog.REL
    files = {next(clean.glob("atlases_*.bundle")).name:atlas}
    from . import runtime_data
    stock = unity.payloads(next(clean.glob("gameconfig_*.bundle")))["GameConfig"]["Collections"]
    unit_keys = runtime_data.repair(cfg,stock,flags)
    for op in changes:
        if op["kind"]=="cities" and op["field"]=="name":
            tid = meta["territory_ids"][op["id"]]
            rebase.unique(cfg["Territory"])[tid]["NameLocaleId"] = "territory_attt_"+str(tid)
    labels = {o["id"]:o["new"] for o in changes if o["kind"]=="countries" and o["field"]=="name"}
    localized,key_count = runtime_data.localize(clean,SCRATCH,cfg,flags,unit_keys,labels)
    files.update(localized)
    for prefix,payload in (("gameconfig",{"GameConfig":model}),("predefinedstates",states)):
        name = rebase.bundle_preview(next(clean.glob(prefix+"_*.bundle")),payload,SCRATCH)["name"]
        files[name] = SCRATCH/name
    return files,dict(flags=flags,operations=changes,scenarios=info["scenarios"],countries=len(countries),
                      localization_keys=key_count,direct=sorted(runtime_data.DIRECT),unit_labels=len(unit_keys))


def prepare(game,folder):
    folder = inside(folder,preview.PACKAGES)
    manifest,_ = public.read(folder)
    require(manifest["id"]=="sab.extended-nations" and not manifest.get("requires") and
            set(manifest["capabilities"])=={"map.project","map.flags"},"Seul le paquet autonome Extended Nations est accepté")
    launcher.validate_stage(game)
    require(PLAY.resolve()==PLAY,"Chemin de jeu redirigé")
    if not PLAY.exists():
        shutil.copytree(launcher.STAGE,PLAY)
    lock = public.decode((ROOT/"s/hashes.json").read_bytes())
    # Steamworks development mode, local copy only. Never ship this file.
    appid = PLAY/"steam_appid.txt"
    if not appid.exists():
        save(appid,b"1662210",PLAY)
    lock[appid.name] = public.digest(b"1662210")
    require({p.relative_to(PLAY).as_posix() for p in PLAY.rglob("*") if p.is_file()}==set(lock),
            "Contenu inattendu dans la copie Extended Nations")
    for rel in lock:
        p = PLAY/rel
        require(p.resolve()==p and p.stat().st_nlink==1,"Lien interdit • "+rel)
    files,report = content(game,folder)
    changes = {name:dict(size=p.stat().st_size,sha256=catalog.sha(p),crc=unity.crc(p)) for name,p in files.items()}
    managed = {catalog.REL/name:p.read_bytes() for name,p in files.items()}
    cat = catalog.AA/"catalog.json"
    managed[cat] = recatalog((launcher.STAGE/cat).read_bytes(),changes)
    settings = DATA/"globalgamemanagers"
    product = product_for(manifest)
    managed[settings] = isolated_settings((launcher.STAGE/settings).read_bytes(),product)
    managed[DATA/"app.info"] = (COMPANY+"\n"+product).encode()
    for rel,data in managed.items():
        require(rel.as_posix() in lock,"Cible inconnue")
        save(PLAY/rel,data,PLAY)
        lock[rel.as_posix()] = public.digest(data)
    for rel,expected in lock.items():
        require(catalog.sha(PLAY/rel)==expected,"Fichier de jeu différent • "+rel)
    parsed = catalog.read(PLAY/catalog.AA)
    require(parsed["assets"]==catalog.read(launcher.STAGE/catalog.AA)["assets"],"Dépendances incorrectes")
    report.update(build=profile.BUILD,package=folder.name,manifest=catalog.sha(folder/"attt.json"),
                  profile=[COMPANY,product],bundles=changes,catalog=parsed["sha256"],verified=len(lock),
                  menu_confirmed=None,flags_visible=None,campaign=None)
    save(LOGS/"extended-play.json",report,LOGS)
    return report


def start(game,folder):
    """Keep the live copy locked across Modloader instances, even when its UI closes."""
    import msvcrt
    import threading
    guard = (LOCAL/"extended-session.lock").open("a+b")
    try:
        guard.seek(0)
        try:
            msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            raise ValueError("Extended Nations est déjà en cours de préparation ou de jeu.") from exc
        process,log = _launch(game,folder)
    except BaseException:
        guard.close()
        raise
    def release():
        try:
            process.wait()
        finally:
            guard.close()
    threading.Thread(target=release,daemon=False).start()
    return process,log


def _launch(game,folder):
    report = prepare(game,folder)
    log = LOGS/("Extended-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".log")
    save(log.with_suffix(".json"),report,LOGS)
    process = subprocess.Popen([str(PLAY/launcher.EXE),"-logFile",str(log),"-screen-fullscreen","0",
                                "-screen-width","1280","-screen-height","720"],cwd=PLAY)
    return process,log
