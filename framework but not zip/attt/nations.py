"""Three-way rehearsal. No Unity output. Report historical substitutions explicitly."""
from copy import deepcopy
from collections import Counter
import zipfile
from . import domain, profile, unity, public, maps, catalog
from .workspace import HISTORY, LOCAL, LOGS, save
from .launcher import STAGE

GEOGRAPHY = ("Country","Territory","CountriesSettings","CountryRelations")
PREFIX = "nations/extended nations/"


def three_way(old, custom, current, name):
    """Apply changes to fields touched by the author only. Preserve new columns."""
    def rows(values):
        by_id = {v["Id"]: v for v in values}
        unity.require(len(by_id)==len(values),"Doublon • "+name)
        return by_id
    before, request, result = rows(old), rows(custom), rows(deepcopy(current))
    changes, conflicts = [], []
    missing = object()
    for key in before.keys()-request.keys():
        conflicts.append(dict(collection=name,id=key,reason="suppression à confirmer"))
    for key,row in request.items():
        target = dict(collection=name,id=key)
        if key not in before:
            if key in result and row!=result[key]:
                conflicts.append(dict(**target,reason="nouvel ID déjà pris"))
            else:
                result[key] = deepcopy(row)
                changes.append(dict(**target,action="add",value=row))
            continue
        if key not in result:
            conflicts.append(dict(**target,reason="entité disparue"))
            continue
        for field in sorted(before[key].keys()|row.keys()):
            source = before[key].get(field,missing)
            value = row.get(field,missing)
            actual = result[key].get(field,missing)
            if source==value:
                continue
            if value is missing or (actual!=source and actual!=value):
                conflicts.append(dict(**target,field=field,reason="conflit de champ"))
                continue
            result[key][field] = deepcopy(value)
            changes.append(dict(**target,field=field,action="set",value=value))
    return list(result.values()),changes,conflicts


def collect(p):
    # Recurse through the nested author directory, never through backup/experiments.
    with zipfile.ZipFile(HISTORY) as archive:
        def read(name):
            return public.decode(archive.read(PREFIX+"data/"+name))
        records = [public.decode(archive.read(k)) for k in archive.namelist()
                   if k.startswith(PREFIX+"data/nations/") and k.endswith(".json")]
        cities = read("cities/map_editor_cities.json")["cities"]
        tags = read("countries.json")["countries"]
    cc = {c["id"]: c for c in p["countries"]}
    cv = {c["id"]: c for c in p["cities"]}
    namespace = p["namespace"]
    registry = {}
    aliases = {"IRN":"IRAN_1914","MNE":"MONTENEGRO_1914"}
    for t in tags:
        key = aliases.get(t["id"],t["id"])
        if key in cc:
            registry[t["country_id"]] = namespace+"/country/"+key.lower()
    refs = {c["territoryId"]: namespace+"/city/"+c["cityId"].lower() for c in cities if c["cityId"] in cv}
    refs.update({c["attt_territory_id"]:namespace+"/city/"+c["id"].lower() for c in cv.values()
                 if c.get("attt_territory_id") and c.get("source")=="mod"})
    mismatches = [dict(city=x["cityId"],project_owner=cv[x["cityId"]]["country_id"],
                       historical_owner=x["ownerSourceId"]) for x in cities
                  if x["cityId"] in cv and cv[x["cityId"]]["country_id"]!=x["ownerSourceId"]]
    return dict(nested_records=len(records),country_refs=registry,city_refs=refs,
                owner_differences=mismatches, external_owners=[c["id"] for c in cv.values()
                if c["source"]=="project" and cc[c["country_id"]]["source"]!="project"])


def rehearse(game):
    backup = game/"Backup/originals"/catalog.REL
    custom = game/"Mods/extended nations/files"/catalog.REL
    def config(folder):
        return unity.payloads(next(folder.glob("gameconfig_*.bundle")))["GameConfig"]
    old,mod,base = config(backup),config(custom),config(STAGE/catalog.REL)
    preview, operations, conflicts = deepcopy(base),[],[]
    for name in GEOGRAPHY:
        rows,ops,errors = three_way(*(doc["Collections"][name] for doc in (old,mod,base)),name)
        preview["Collections"][name] = rows
        operations.extend(ops)
        conflicts.extend(errors)
    current,_ = profile.config(base)
    requested,_ = profile.config(mod)
    merged,summary = profile.config(preview)
    collisions = [dict(id=i,base=current.countries[i],requested=requested.countries[i]) for i in
                  sorted(current.countries.keys() & requested.countries.keys())
                  if current.countries[i]!=requested.countries[i]]
    untouched = [k for k in base["Collections"] if k not in GEOGRAPHY]
    unity.require(all(base["Collections"][k]==preview["Collections"][k] for k in untouched),
                  "Altération inattendue")
    p = maps.load(maps.DEFAULT)
    bindings = collect(p)
    states = unity.payloads(next(custom.glob("predefinedstates_*.bundle")))
    checks = {name:domain.references(profile.state(raw),merged) for name,raw in states.items()}
    codes = []
    if collisions:
        codes.append("NATIONAL_ID_REUSE")
    if bindings["owner_differences"]:
        codes.append("OWNER_OVERRIDE")
    if conflicts or any(any(r.values()) for r in checks.values()):
        codes.append("MERGE_INCOMPLETE")
    report = dict(build=profile.BUILD, dry_run=True, can_activate=False,
                  base_collections_preserved=len(untouched),projection=summary,
                  changes=dict(Counter(x["collection"] for x in operations)),
                  conflicts=conflicts,blocked=codes,identity_collisions=collisions,
                  scenario_references_if_reassigned=checks,bindings=bindings)
    save(LOCAL/"nations-delta.json",dict(operations=operations,bindings=bindings),LOCAL)
    save(LOGS/"extended-nations.json",report,LOGS)
    return report


if __name__=="__main__":
    from .launcher import discover
    report = rehearse(discover())
    print(report["projection"],report["changes"],report["blocked"],report["bindings"]["owner_differences"])
