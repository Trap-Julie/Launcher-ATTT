"""Immutable releases. A rollback is a new release of an earlier snapshot."""
import re
from . import maps, public, preview
from .workspace import PACKAGES, LOCAL, inside
from .unity import require

EXTENDED = "sab.extended-nations"


def signature(root=PACKAGES):
    return tuple(sorted((p.parent.name,p.stat().st_mtime_ns) for p in root.glob("*/attt.json")
                        if not p.parent.name.startswith(".")))


def history(namespace, root=PACKAGES):
    require(re.fullmatch(public.ID,namespace),"Identifiant auteur.mod attendu")
    rows = []
    for path in root.glob("*/attt.json"):
        if path.parent.name.startswith(".") or path.parent.resolve()!=path.parent:
            continue
        try:
            meta = public.decode(path.read_bytes())
            if meta["id"]==namespace and "map.project" in meta["capabilities"]:
                rows.append((public.version(meta["version"]),path.parent))
        except public.ERRORS:
            continue
    return sorted(rows,reverse=True)


def next_version(namespace,root=PACKAGES):
    known = history(namespace,root)
    for folder in (root,LOCAL/"lab-exports"):
        for p in folder.glob(namespace+"-*"):
            try:
                known.append((public.version(p.name[len(namespace)+1:]),p))
            except public.ERRORS:
                continue
    major,minor,patch = max((v for v,_ in known),default=(0,1,-1))
    return f"{major}.{minor}.{patch+1}"


def publish(p,root=PACKAGES):
    # maps.export verifies all files in a temporary directory, then renames it.
    maps.validate(p)
    for attempt in range(3):
        v = next_version(p["namespace"],root)
        try:
            return maps.export(p,v,root=root)
        except (FileExistsError,ValueError):
            if attempt==2 or not (root/(p["namespace"]+"-"+v)).exists():
                raise


def snapshot(folder,namespace,root=PACKAGES):
    path = inside(folder,root)
    require(path.parent==root and path.resolve()==path,"Version hors du dossier des mods")
    p = maps.load(path/"attt.json")
    require(p["namespace"]==namespace,"Espace d’identifiants différent")
    return p


def check_game(folder):
    """Explain incompatibility before the user clicks Play. Never skip a field silently."""
    try:
        manifest,files = public.read(folder)
        if manifest["id"]!=EXTENDED:
            return "Aucun adaptateur de jeu pour ce mod."
        if manifest.get("requires") or set(manifest["capabilities"])!={"map.project","map.flags"}:
            return "Seul le paquet autonome Extended Nations est accepté"
        errors = public.resolve([manifest])["errors"]
        if errors:
            return errors[0]
        p = maps.from_public(files)
        ops,blocked = preview.diff(maps.load(preview.SEED),p)
        if p["era"]=="Era1" and ops and any(x["field"] in ("capital_city_id","country_id") for x in ops):
            blocked.append("Era1 / country_id")
        if blocked:
            return "Champs non pris en charge en jeu • "+", ".join(blocked)
        return ""
    except public.ERRORS as exc:
        return str(exc) or "Paquet non analysé"
