"""Map Planner editing commands. One transaction per confirmed action."""
import copy
from . import maps, borders
from .unity import require
from .workspace import save, PROJECTS, LOCAL
from .public import digest, encode


class Document:
    def __init__(self, project, path=None):
        self.p = project
        self.path = path
        self.undo, self.redo = [], []
        self.saved = digest(encode(project)) if path else None

    @property
    def dirty(self):
        return self.saved != digest(encode(self.p))

    def apply(self, change):
        updated = copy.deepcopy(self.p)
        change(updated)
        if updated == self.p:
            return
        self.undo = (self.undo+[self.p])[-50:]
        self.redo.clear()
        self.p = updated

    def step(self, forward=False):
        source, target = (self.redo, self.undo) if forward else (self.undo, self.redo)
        if source:
            target.append(self.p)
            self.p = source.pop()

    def write(self, path):
        require(path.suffix.lower() == ".json", "Choisis un fichier .json")
        save(path, self.p, PROJECTS)
        self.path, self.saved = path, digest(encode(self.p))

    def autosave(self):
        save(LOCAL/"recovery.json", self.p, LOCAL)


def find(p, kind, key):
    return next((r for r in p[kind] if r["id"] == key), None)


def capital(p, country, city_id):
    city = find(p, "cities", city_id)
    require(city and city["country_id"] == country["id"], "La capitale doit appartenir à la nation")
    for r in p["cities"]:
        if r["country_id"] == country["id"] and r["type"] == "capital" and r != city:
            r["type"] = r.pop("previous_type", "major_city")
    if city["type"] != "capital":
        city["previous_type"] = city["type"]
    city["type"] = "capital"
    country["capital_city_id"] = city_id
    if "attt_capital_territory_id" in country:
        country["attt_capital_territory_id"] = city.get("attt_territory_id")


def edit(p, kind, key, values, image=None):
    row = find(p, kind, key)
    if row is None:
        row = dict(id=key, source="project", source_layer="current_project_changes")
        p[kind].append(row)
    require(values["name"].strip(), "Nom obligatoire")
    if kind == "countries":
        maps.color(values["display_color"])
        target = values.get("capital_city_id")
        if target and target != row.get("capital_city_id"):
            capital(p, row, target)
        if image is not None:
            if image:
                p["images"][key] = image
            else:
                p["images"].pop(key, None)
            row["flag_path"] = "flags/"+key+".png" if image else ""
        row.update(values)
    else:
        owner = find(p, "countries", values["country_id"])
        require(owner, "Choisis une nation")
        old = find(p, "countries", row.get("country_id"))
        if old and old.get("capital_city_id") == key:
            require(old == owner and values["type"] == "capital",
                    "Choisis d’abord une autre capitale pour "+old["name"])
        previous = row.get("type")
        if row.get("boundary"):
            require(borders.contains(row["boundary"],values["x"],values["y"]),
                    "Point en dehors du contour. Efface ou redessine le tracé avant de le déplacer.")
        row.update(values)
        if row["type"] == "capital" or not owner.get("capital_city_id"):
            if previous and previous != "capital":
                row["previous_type"] = previous
            capital(p, owner, key)


def delete(p, kind, key):
    row = find(p, kind, key)
    require(row, "Sélectionne un élément")
    if kind == "countries":
        owned = [c for c in p["cities"] if c["country_id"]==key]
        require(not owned, "Réattribue les villes ou supprime-les avant de retirer la nation")
        p["images"].pop(key, None)
    else:
        for country in p["countries"]:
            if country.get("capital_city_id")==key:
                require(not any(c["id"]!=key and c["country_id"]==country["id"] for c in p["cities"]),
                        "Déplace d’abord la capitale")
                country["capital_city_id"] = ""
                if "attt_capital_territory_id" in country:
                    country["attt_capital_territory_id"] = None
        require(not any(r.get("replacement_city_id") == key for r in p["layer_overrides"]),
                "Cette ville est un remplacement déclaré")
        if row.get("source") != "project":
            p["suppressed_city_ids"].append(key)
            p["layer_overrides"].append(dict(action="suppress_city", city_id=key, layer="project"))
    p[kind].remove(row)


def overlay(p, layer):
    """Apply user additions as a layer, never append a second combined view."""
    require(p["coordinate_system"] == layer["coordinate_system"], "Référentiels différents")
    tag = layer["namespace"]
    added = set()
    for kind in ("countries","cities"):
        existing = {r["id"]:r for r in p[kind]}
        for row in layer[kind]:
            if row["source"] != "project":
                continue
            key = row["id"]
            if key in existing:
                old = existing[key]
                fields = ("name","display_color","capital_city_id","economy","population",
                          "infrastructure","development") if kind=="countries" else (
                          "name","x","y","type","country_id","population","industry","replaces_city_id","boundary")
                require(all(old.get(f)==row.get(f) for f in fields if f in row), "Conflit de calque • "+key)
                if kind=="countries" and key in layer["images"]:
                    require(layer["images"][key]==p["images"].get(key),"Conflit de drapeau • "+key)
                continue
            item = copy.deepcopy(row)
            item.update(source="mod",source_layer=tag)
            p[kind].append(item)
            added.add(key)
            if kind=="countries" and key in layer["images"]:
                p["images"][key] = layer["images"][key]
    if added:
        for item in layer.get("layer_overrides",[]):
            if item.get("action")!="suppress_city" or item.get("replacement_city_id") not in added:
                continue
            key = item["city_id"]
            p["cities"] = [c for c in p["cities"] if c["id"]!=key]
            if key not in p["suppressed_city_ids"]:
                p["suppressed_city_ids"].append(key)
                p["layer_overrides"].append(copy.deepcopy(item))
        p["layers"].setdefault("applied_mods",[]).append(dict(id=tag,name=layer["scenario_name"]))
    maps.validate(p)
