"""Dry run of a selected export. No changes to the game, stage or initial experiment."""
from . import maps, rebase, public, catalog, unity, profile
from .workspace import PACKAGES, LOGS, LOCAL, save, inside
from .unity import require

SEED = PACKAGES/"sab.extended-nations-0.1.0/attt.json"
LIMIT = "Nouvelles entités ou suppressions • une correspondance native est nécessaire"
CUSTOM = frozenset("IRAN_1914 MONTENEGRO_1914 GUA ELS HON COS NIC PAN CUB HAI DOM VEN COL PAR URU CHL BOL PER EQU".split())


def diff(seed,p):
    require(p["namespace"]==seed["namespace"],"Espace d’identifiants différent")
    require((p["coordinate_system"],p["map_settings"]["coordinate_origin"])==
            (seed["coordinate_system"],seed["map_settings"]["coordinate_origin"]),
            "Le référentiel a changé")
    supported = {"cities":{"x","y","country_id","name"}, "countries":{"capital_city_id"}}
    modifications = []
    skipped = set()
    # The editor updates city marker metadata when a capital moves. The engine
    # derives the marker from CapitalTerritory, so emit only the capital change.
    old_caps = {x["capital_city_id"] for x in seed["countries"]}
    new_caps = {x["capital_city_id"] for x in p["countries"]}
    moved = old_caps ^ new_caps
    for kind in supported:
        before = rebase.unique(seed[kind],"id")
        after = rebase.unique(p[kind],"id")
        require(before.keys()==after.keys(),LIMIT)
        for key,row in after.items():
            previous = before[key]
            for field in sorted(row.keys()|previous.keys()):
                if row.get(field)==previous.get(field):
                    continue
                if kind=="cities" and key in moved and field in ("previous_type","type"):
                    if (row["type"]=="capital")==(key in new_caps):
                        continue
                if kind=="countries" and field=="attt_capital_territory_id" and (
                        row["capital_city_id"]!=previous["capital_city_id"]):
                    continue
                if field in supported[kind] or (kind=="countries" and key in CUSTOM and field=="name"):
                    modifications.append(dict(kind=kind,id=key,field=field,old=previous.get(field),new=row[field]))
                else:
                    skipped.add(kind+"."+field)
    if p["images"]!=seed["images"]:
        skipped.add("images")
    for field in ("layers","layer_overrides","layer_conflicts","suppressed_city_ids","background","map_settings"):
        if seed.get(field)!=p.get(field):
            skipped.add(field)
    return modifications,sorted(skipped)


def apply(model,states,meta,ops,era):
    """Apply changes only to fresh, disposable decoded structures."""
    cfg = model["Collections"]
    countries = rebase.unique(cfg["Country"])
    sites = rebase.unique(cfg["Territory"])
    selected = {n:s for n,s in states.items() if era=="unspecified" or n.startswith("CountriesState_"+era+"_")}
    require(selected or not any(x["field"] in ("country_id","capital_city_id") for x in ops),
            "Pas de scénario disponible pour cette ère")
    for op in ops:
        if op["kind"]!="cities":
            continue
        tid = meta["territory_ids"][op["id"]]
        value,field = op["new"],op["field"]
        if field=="country_id":
            owner = meta["country_ids"][value]
            rebase.move_owner(cfg["Country"],tid,owner)
            for s in selected.values():
                rebase.move_owner(s["Countries"]["Countries"],tid,owner,True)
        elif field=="name":
            sites[tid]["Name"] = value
            for row in countries.values():
                for ref in row["Territories"]+[row.get("CapitalTerritory")]:
                    if ref and ref["Id"]==tid:
                        ref["DisplayName"] = value
            for row in sites.values():
                for ref in row["Neighbours"]:
                    if ref["Id"]==tid:
                        ref["DisplayName"] = value
        elif field in ("x","y"):
            sites[tid][field.upper()] = value
    for op in ops:
        if op["field"]!="capital_city_id":
            continue
        country = meta["country_ids"][op["id"]]
        tid = meta["territory_ids"][op["new"]]
        countries[country]["CapitalTerritory"] = dict(Id=tid,DisplayName=sites[tid]["Name"])
        for s in selected.values():
            state_countries = rebase.unique(s["Countries"]["Countries"],"ConfigId")
            state_countries[country]["CapitalConfigId"] = tid
    for row in countries.values():
        cap = row["CapitalTerritory"]
        if cap:
            require(cap["Id"] in {t["Id"] for t in row["Territories"]},
                    "Capitale incohérente • "+row["Name"])
    for name,s in states.items():
        try:
            rebase.state_check(s,cfg)
        except ValueError as exc:
            raise ValueError(f"{name} • {exc}. Vérifie les capitales de ce scénario.") from exc
    require(not profile.drift(profile.config(model)[1]),"Dérive du schéma")
    return sorted(selected)


def simulate(folder):
    folder = inside(folder,PACKAGES)
    info = public.decode((LOGS/"projection-80.json").read_bytes())
    require(catalog.sha(SEED)==info["source_manifest"],"Export de référence modifié")
    seed = maps.load(SEED)
    current = maps.load(folder/"attt.json")
    changes,skipped = diff(seed,current)
    result = dict(package=folder.name,offline_only=True,operations=changes,
                  planner_only=skipped,can_activate=False,era=current["era"])
    if changes:
        meta = public.decode(rebase.SCENARIOS.read_bytes())
        sources = []
        for record in info["artifacts"]:
            path = inside(rebase.LAB/record["name"],rebase.LAB)
            require(path.name==record["name"] and catalog.sha(path)==record["sha256"],
                    "Fichier de laboratoire différent")
            sources.append(path)
        config = unity.payloads(sources[0])
        states = unity.payloads(sources[1])
        result["scenarios"] = apply(config["GameConfig"],states,meta,changes,current["era"])
        target = LOCAL/"preview"/catalog.sha(folder/"attt.json")[:12]
        result["outputs"] = [rebase.bundle_preview(sources[0],config,target),
                             rebase.bundle_preview(sources[1],states,target)]
        result["directory"] = target.relative_to(LOCAL).as_posix()
    save(LOGS/"simulation-export.json",result,LOGS)
    return result
