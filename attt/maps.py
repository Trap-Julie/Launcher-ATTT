"""Lossless v1 import, editable local projects, portable map API snapshots."""
import base64
import copy
import io
import math
from pathlib import Path
import re
import tempfile
import uuid
import zipfile
from . import public as api
from .workspace import DEFAULT_MAP, HISTORY, LOCAL, PROJECTS, PACKAGES, save, inside
from .unity import require
from PIL import Image, ImageColor


def color(value):
    rgb = ImageColor.getrgb(value)
    require(len(rgb) == 3, "Une couleur opaque est requise")
    return "#%02x%02x%02x" % rgb

DEFAULT = PROJECTS / "Extended Nations.json"
DATA = "planner/ATTT-Map-Editor/ATTTMapEditor_Data/"
FORMAT = "attt.map/0.1"
KEY = r"[A-Za-z0-9][A-Za-z0-9_.-]*"


def png(raw):
    with Image.open(io.BytesIO(raw)) as im:
        require(im.format == "PNG" and im.width*im.height <= 16777216, "PNG invalide ou trop grand")
        im.verify()
    with Image.open(io.BytesIO(raw)) as im:
        im.load()


def b64(raw):
    return base64.b64encode(raw).decode("ascii")


def binary(value):
    return base64.b64decode(value, validate=True)


def imported(raw):
    p = copy.deepcopy(raw)
    require(p.get("schema_version", 1) == 1 and p.get("format", FORMAT) == FORMAT,
            "Format de projet inconnu")
    p.setdefault("format", FORMAT)
    p.setdefault("scenario_name", "Nouvelle carte")
    p.setdefault("namespace", "local.map-" + api.digest(api.encode(raw))[:16])
    p.setdefault("era", "unspecified")
    p.setdefault("images", {})
    p.setdefault("layers", {"applied_mods": []})
    p.setdefault("suppressed_city_ids", [])
    p.setdefault("layer_overrides", [])
    p.setdefault("layer_conflicts", [])
    settings = p.setdefault("map_settings", {})
    origin = settings.setdefault("coordinate_origin", "attt_world_y_up" if
                                 p.get("coordinate_system") == "ATTT_WORLD" else "pixels")
    p.setdefault("coordinate_system", "ATTT_WORLD" if origin == "attt_world_y_up" else "PIXELS")
    for kind in ("cities", "countries"):
        require(isinstance(p[kind], list), f"Liste requise {kind}")
        ids = set()
        for row in p[kind]:
            key = row["id"]
            require(re.fullmatch(KEY, key) and key.lower() not in ids, f"ID non valide ou répété {key}")
            ids.add(key.lower())
            row.setdefault("source", "project")
    return p


def project_xy(p, x, y, inverse=False):
    s = p["map_settings"]
    if s.get("coordinate_origin") == "attt_world_y_up":
        return x + (1 if inverse else -1)*s.get("world_min_x", 0), s.get("world_max_y", 0)-y
    return x, y


def bootstrap():
    for path in (PROJECTS, PACKAGES, LOCAL):
        path.mkdir(exist_ok=True)
    if DEFAULT.is_file() and DEFAULT_MAP.is_file():
        return DEFAULT
    with zipfile.ZipFile(HISTORY) as archive:
        if not DEFAULT_MAP.exists():
            save(DEFAULT_MAP, archive.read(DATA+"vanilla_cache/world_map_preview.png"), LOCAL)
        if not DEFAULT.exists():
            p = imported(api.decode(archive.read(DATA+"projects/Extended_nation_mod.json")))
            p["namespace"] = "sab.extended-nations"
            for c in p["countries"]:
                key = c["id"]
                if c.get("flag_path"):
                    p["images"][key] = b64(archive.read(DATA+"exports/Export_For_Codex/assets/flags/"+key+".png"))
                if key in ("IRAN_1914", "MONTENEGRO_1914"):
                    tag = "IRN" if key == "IRAN_1914" else "MNE"
                    p["images"][key] = b64(archive.read("nations/extended nations/assets/flags/"+tag+".png"))
            validate(p)
            save(DEFAULT, p, PROJECTS)
    return DEFAULT


def blank():
    base = load(bootstrap())
    return imported(dict(cities=[], countries=[], namespace="local.map-"+uuid.uuid4().hex[:12],
                         coordinate_system=base["coordinate_system"], map_settings=base["map_settings"]))


def legacy_export(root):
    def read(name):
        return api.decode((root/(name+".json")).read_bytes())
    info = read("scenario_info")
    layers = read("layers") if (root/"layers.json").exists() else {}
    p = dict(scenario_name=info["name"], layers=layers,
             layer_overrides=layers.get("overrides", []), layer_conflicts=layers.get("conflicts", []),
             suppressed_city_ids=layers.get("suppressed_city_ids", []),
             map_settings=read("map_settings") if (root/"map_settings.json").exists() else info.get("map_settings", {}),
             base_map_image=info.get("base_map_image", ""))
    combined = (root/"combined_countries.json").exists()
    for kind in ("countries", "cities"):
        p[kind] = read(("combined_" if combined else "")+kind)
    return p


def load(path):
    path = Path(path)
    if path.name == "attt.json":
        _, files = api.read(path.parent)
        return from_public(files)
    root = path.parent
    data = legacy_export(root) if path.name == "scenario_info.json" else api.decode(path.read_bytes())
    p = imported(data)
    if "format" in data:
        return p
    # Ignore machine-specific absolute flag paths. Prefer the adjacent portable export.
    for country in p["countries"]:
        key, flag = country["id"], country.get("flag_path")
        if flag:
            candidates = [(root, "assets/flags/"+key+".png"),
                          (root.parent/"exports/Export_For_Codex", "assets/flags/"+key+".png")]
            if not Path(flag).is_absolute():
                candidates.append((root, flag.replace("\\", "/")))
            for folder, name in candidates:
                try:
                    p["images"][key] = b64(api.asset(folder, name))
                    break
                except api.ERRORS:
                    continue
    bg = p.get("base_map_image")
    if bg and not Path(bg).is_absolute() and (root/bg).is_file():
        p["background"] = b64(api.asset(root, bg.replace("\\", "/")))
    return p


def validate(p):
    from . import borders
    require(re.fullmatch(api.ID, p["namespace"]), "Identifiant du mod invalide")
    require(p["era"] in ("unspecified", "Era1", "Era2", "Era3"), "Ère invalide")
    require(p["countries"], "Ajoutez au moins une nation")
    countries = {c["id"]: c for c in p["countries"]}
    cities = {c["id"]: c for c in p["cities"]}
    for kind in (p["countries"], p["cities"]):
        keys = set()
        for row in kind:
            key = row["id"]
            require(re.fullmatch(KEY, key) and key.lower() not in keys, f"ID invalide ou répété {key}")
            keys.add(key.lower())
            require(row["name"].strip(), f"Nom manquant pour {key}")
    suppressed = set(p["suppressed_city_ids"])
    require(not suppressed.intersection(cities), "Ville supprimée encore présente")
    for action in p["layer_overrides"]:
        if action.get("replacement_city_id"):
            require(action["replacement_city_id"] in cities, "Remplacement absent "+action["replacement_city_id"])
    for key, city in cities.items():
        require(city["country_id"] in countries, "Propriétaire absent "+key)
        require(all(type(city[k]) in (int, float) and math.isfinite(city[k]) for k in ("x", "y")),
                "Coordonnées invalides "+key)
        if "boundary" in city:
            borders.validate(city["boundary"])
            require(borders.contains(city["boundary"],city["x"],city["y"]),
                    "Marqueur hors du contour • "+city["name"])
    for key, country in countries.items():
        capital = country.get("capital_city_id")
        require(capital in cities and cities[capital]["country_id"] == key, "Capitale manquante ou étrangère • "+country["name"])
        color(country["display_color"])
        require(not country.get("flag_path") or key in p["images"], "Drapeau à réimporter • "+key)
    for key, image in p["images"].items():
        require(key in countries, "Drapeau sans nation "+key)
        png(binary(image))
    if p.get("background"):
        png(binary(p["background"]))
    return True


def logical(p):
    def ref(kind, key):
        return p["namespace"] + "/" + kind + "/" + key.lower()
    return dict(countries=[dict(id=ref("country", c["id"]), capital=ref("city", c["capital_city_id"]))
                           for c in p["countries"]],
                cities=[dict(id=ref("city", r["id"]), owner=ref("country", r["country_id"]))
                        for r in p["cities"]])


def portable(value):
    if isinstance(value, dict):
        return {k: portable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [portable(v) for v in value]
    if isinstance(value, str) and (re.search(r"[a-zA-Z]:[\\/]", value) or value.startswith(("\\\\", "/"))):
        return ""
    return value


def package_files(p):
    validate(p)
    model = portable(copy.deepcopy(p))
    files = {}
    for key, image in model.pop("images").items():
        files["flags/"+key+".png"] = binary(image)
    for row in model["countries"]:
        row["flag_path"] = "flags/"+row["id"]+".png" if row["id"] in p["images"] else ""
    if model.get("background"):
        files["background.png"] = binary(model.pop("background"))
    model["references"] = logical(model)
    files["map.json"] = api.encode(model)
    return files


def from_public(files):
    data = api.decode(files["map.json"])
    require(data["format"] == FORMAT and "images" not in data and "background" not in data,
            "Format de carte non portable")
    p = imported(data)
    require(p.pop("references") == logical(p), "Références logiques incohérentes")
    for row in p["countries"]:
        flag = row.get("flag_path")
        if flag:
            require(flag == "flags/"+row["id"]+".png", "Chemin de drapeau invalide")
            p["images"][row["id"]] = b64(files[flag])
    if "background.png" in files:
        p["background"] = b64(files["background.png"])
    validate(p)
    return p


def export(p, version="0.1.0", author="SAB", root=PACKAGES):
    api.version(version)
    files = package_files(p)
    manifest = dict(id=p["namespace"], name=p["scenario_name"], version=version,
                    api=">=0.1.0 <0.2.0", author=author, description="Carte • "+p["era"],
                    priority=0, requires={}, capabilities=["map.project", "map.flags"],
                    resources={k: api.digest(v) for k,v in files.items()})
    dest = inside(root/(p["namespace"]+"-"+version), root)
    require(not dest.exists(), "Cette version existe déjà. Choisis une autre version.")
    root.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=root,prefix=".staging-") as tmp:
        folder = Path(tmp)/"package"
        for name, raw in {**files, "attt.json": api.encode(manifest)}.items():
            f = folder/name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(raw)
        api.read(folder)
        folder.rename(dest)
    return dest
