"""Build-specific, offline Extended Nations projection. Never targets a game folder."""
from copy import deepcopy
from collections import Counter
import gzip
import json
import struct
from . import profile, catalog, unity, public, maps, nations, launcher
from .workspace import LOCAL, LOGS, save
from .unity import require

LAB = LOCAL/"projection"
SCENARIOS = LOCAL/"scenarios.json"
BUDGETS = ("BudgetDistribution","EconomicalBudget","MilitaryBudget")


def unique(rows, key="Id"):
    data = {x[key]:x for x in rows}
    require(len(data)==len(rows),f"Doublon • {key}")
    return data


def bindings(project, registry):
    countries = {c["id"]:c["attt_config_id"] for c in project["countries"] if c.get("attt_config_id")}
    cities = {c["id"]:c["attt_territory_id"] for c in project["cities"] if c.get("attt_territory_id")}
    for kind,table,refs in (("countries",countries,"country_refs"),("cities",cities,"city_refs")):
        by_key = {c["id"].lower():c["id"] for c in project[kind]}
        for n,ref in registry[refs].items():
            key = by_key[ref.split("/")[-1]]
            require(table.get(key,n)==n,"Référence native ambiguë • "+key)
            table[key] = n
        require(len(table)==len(project[kind])==len(set(table.values())),"Correspondance incomplète • "+kind)
    return countries,cities


def combined(base, custom):
    result = deepcopy(base)
    stock = unique(base["Country"])
    incoming = unique(custom["Country"])
    reserved = sorted(i for i in stock.keys()&incoming.keys() if stock[i]["Name"]!=incoming[i]["Name"])
    start = max(stock.keys()|incoming.keys())+1
    moves = {old:start+n for n,old in enumerate(reserved)}
    require(set(reserved)==set(range(34,50)), "Profil historique différent")
    # Country slots are reassigned only where evidence identifies custom data.
    countries = deepcopy(stock)
    for i,rec in incoming.items():
        new = moves.get(i,i)
        countries[new] = dict(deepcopy(rec),Id=new)
    result["Country"] = list(countries.values())
    result["Territory"] = deepcopy(custom["Territory"])
    for row in result["Territory"]:
        ref = row.get("ClientCountry")
        if ref and ref["Id"] in moves:
            old = ref["Id"]
            if ref["DisplayName"]==incoming[old]["Name"]:
                ref["Id"] = moves[old]
            else:
                require(ref["DisplayName"]==stock[old]["Name"],"ClientCountry ambigu")
    relations = unique(base["CountryRelations"])
    result["CountryRelations"] = deepcopy(custom["CountryRelations"])
    for row in result["CountryRelations"]:
        if row["Id"] in relations:
            require(relations[row["Id"]]==row,"Relation native modifiée")
            continue
        for field in ("CountryA","CountryB"):
            ref = row[field]
            if ref["Id"] in moves:
                require(ref["DisplayName"]==incoming[ref["Id"]]["Name"],"Relation ambiguë")
                ref["Id"] = moves[ref["Id"]]
    result["CountriesSettings"] = deepcopy(custom["CountriesSettings"])
    for key in BUDGETS:
        def rows(doc):
            return doc["CountriesSettings"][0][key]["CountriesSettings"]
        for r in rows(result):
            ref = r["Country"]
            ref["Id"] = moves.get(ref["Id"],ref["Id"])
        rows(result).extend(deepcopy(r) for r in rows(base) if r["Country"]["Id"] in moves)
        unique(rows(result))
        require(all(r["Country"]["Id"] in countries for r in rows(result)),key)
    return result,moves


def remap_state(original, custom, moves):
    result = deepcopy(custom)
    rows = result["Countries"]["Countries"]
    source = unique(original["Countries"]["Countries"],"ConfigId")
    for row in rows:
        key = row["ConfigId"]
        row["ConfigId"] = moves.get(key,key)
        for group,links in row["Diplomacy"].items():
            if not isinstance(links,dict):
                continue
            for entry in links.get("Relations",[]):
                ref = entry["CountryConfigId"]
                # Historical scenarios have no incoming ties to the 16 inactive countries.
                if ref in moves and key in source:
                    previous = source[key]["Diplomacy"].get(group,{}).get("Relations",[])
                    require(not any(x["CountryConfigId"]==ref for x in previous),"Relation d’origine ambiguë")
                entry["CountryConfigId"] = moves.get(ref,ref)
    for i in moves:
        require(not source[i]["TerritoriesConfigIds"] and source[i]["CapitalConfigId"]==-1,
                "Ancien titulaire actif")
        rows.append(deepcopy(source[i]))
    unique(rows,"ConfigId")
    return result


def move_owner(countries, tid, owner, state=False):
    key,field = ("ConfigId","TerritoriesConfigIds") if state else ("Id","Territories")
    item = None
    for row in countries:
        for record in list(row[field]):
            if (record if state else record["Id"])==tid:
                require(item is None,"Deux titulaires pour un territoire")
                item = record
                row[field].remove(record)
    require(item is not None, "Territoire sans propriétaire")
    unique(countries,key)[owner][field].append(item)


def state_check(s,cfg):
    countries = unique(s["Countries"]["Countries"],"ConfigId")
    territories = unique(s["Countries"]["Territories"],"ConfigId")
    require(countries.keys()<=unique(cfg["Country"]).keys(),"Pays absent")
    require(territories.keys()==unique(cfg["Territory"]).keys(),"Données territoriales incomplètes")
    owners = {}
    links = 0
    for i,row in countries.items():
        for tid in row["TerritoriesConfigIds"]:
            require(tid in territories and tid not in owners,"Affectation territoriale invalide")
            owners[tid] = i
        require(row["CapitalConfigId"]==-1 or row["CapitalConfigId"] in row["TerritoriesConfigIds"],
                "Capitale étrangère")
        for group in row["Diplomacy"].values():
            if isinstance(group,dict):
                for rel in group.get("Relations",[]):
                    require(rel["CountryConfigId"] in countries,"Relation orpheline")
                    links += 1
    return owners,dict(countries=len(countries),territories=len(territories),assigned=len(owners),
                       diplomacy_checked=links)


def project(game, p):
    def config(folder):
        return unity.payloads(next(folder.glob("gameconfig_*.bundle")))["GameConfig"]
    def states(folder):
        return unity.payloads(next(folder.glob("predefinedstates_*.bundle")))
    source = game/"Mods/extended nations/files"/catalog.REL
    clean = launcher.STAGE/catalog.REL
    require(catalog.sha(next(clean.glob("gameconfig_*.bundle")))==profile.CONFIG,"Référence divergente")
    require(catalog.sha(next(source.glob("gameconfig_*.bundle"))) ==
            "13c2d76bfdf0ab418d8caf08c06f6515457658a45f91f838530d9beedd6e7b79","Paquet inconnu")
    require(catalog.sha(next(source.glob("predefinedstates_*.bundle"))) ==
            "e1dbe57484ed71d8a1534c37efa80aa168efc7b0faeda164ad0bb6ee397304b2","États non reconnus")
    raw = config(clean)
    base = raw["Collections"]
    original = config(game/"Backup/originals"/catalog.REL)["Collections"]
    require(all(base[k]==original[k] for k in nations.GEOGRAPHY),"Révision géographique différente")
    cfg,moves = combined(base,config(source)["Collections"])
    registry = nations.collect(p)
    countries,cities = bindings(p,registry)
    countries = {key:moves.get(i,i) for key,i in countries.items()}
    keys = {v:k for k,v in countries.items()}
    city_keys = {v:k for k,v in cities.items()}
    raw["Collections"] = cfg
    definitions,summary = profile.config(raw)
    require(not profile.drift(summary) and all(definitions.countries[c["Id"]]==c["Name"]
                for c in base["Country"]), "Altération de la base")
    world = {r["id"]:r["country_id"] for r in p["cities"]}
    owners = {v["Id"]:c["Id"] for c in cfg["Country"] for v in c["Territories"]}
    overrides = []
    for key,tid in cities.items():
        target = countries[world[key]]
        if owners[tid]!=target:
            overrides.append(dict(city=key,territory=tid,project=world[key],legacy=keys[owners[tid]]))
            move_owner(cfg["Country"],tid,target)
    require([r["territory"] for r in overrides]==[670],"Autres différences de propriété à examiner")
    lookup = unique(cfg["Territory"])
    refs = {key:[city_keys[q["Id"]] for q in lookup[tid]["Neighbours"] if q["Id"] in city_keys]
            for key,tid in cities.items()}
    views = {}
    old,new = states(clean),states(source)
    require(old.keys()==new.keys() and len(new)==8,"Scénarios incomplets")
    out = {}
    reports = {}
    fixes = []
    for name in sorted(new):
        state = remap_state(old[name],new[name],moves)
        if name=="CountriesState_Era2_2":
            rows = unique(state["Countries"]["Countries"],"ConfigId")
            albania = rows[29]
            require(albania["CapitalConfigId"]==189 and not albania["TerritoriesConfigIds"]
                    and 189 in rows[6]["TerritoriesConfigIds"],"Cas du Monténégro non reconnu")
            albania["CapitalConfigId"] = -1
            fixes.append(dict(scenario=name,country=29,previous=189,capital=-1,owner=6))
        for row in overrides:
            move_owner(state["Countries"]["Countries"],row["territory"],countries[row["project"]],True)
        owners,stats = state_check(state,cfg)
        assigned = {city_keys[t]:keys[i] for t,i in owners.items()}
        capitals = {keys[c["ConfigId"]]:city_keys[c["CapitalConfigId"]] for c in state["Countries"]["Countries"]
                    if c["CapitalConfigId"]!=-1}
        require(assigned.keys()==world.keys(),"Couverture du scénario incomplète")
        views[name] = dict(owners=assigned,capitals=capitals)
        reports[name] = dict(stats,owner_differences=sum(k!=world[v] for v,k in assigned.items()))
        out[name] = state
    meta = dict(namespace=p["namespace"],neighbours=refs,views=views,world=world,
                territory_ids=cities,country_ids=countries)
    report = dict(offline_only=True,build=profile.BUILD,mapping=moves,
                  preserved=sorted(moves),unmarked=sorted(set(lookup)-city_keys.keys()),
                  overrides=overrides,capital_fixes=fixes,summary=summary,scenarios=reports,
                  warnings=["IDS_OVER_64_UNTESTED","NO_VISUAL_CONFIRMATION"])
    return raw,out,meta,report


def build_serialized(data, replacements):
    """Rewrite only typed byte arrays. Keep object references and table order unchanged."""
    import io
    offset, = struct.unpack_from(">Q",data,32)
    dest = bytearray(data[:offset])
    found = set()
    for pos,pid,cls,start,size in sorted(unity.object_table(data),key=lambda obj:obj[3]):
        part = data[start:start+size]
        if cls==114:
            reader = unity.Reader(io.BytesIO(part))
            reader.take(28)
            name = reader.array().decode()
            reader.align(4)
            if name in replacements:
                require(name not in found,"Objet répété "+name)
                found.add(name)
                state = name.startswith("CountriesState_")
                if state:
                    reader.take(4)
                prefix = part[:reader.stream.tell()]
                reader.array()
                reader.align(4)
                payload = json.dumps(replacements[name],ensure_ascii=False,allow_nan=False,
                                     separators=(",",":")).encode()
                if state:
                    payload = gzip.compress(payload,compresslevel=6,mtime=0)
                part = prefix+struct.pack("<I",len(payload))+payload+bytes(-len(payload)%4)+reader.stream.read()
        dest.extend(bytes(-len(dest)%8))
        struct.pack_into("<QI",dest,pos+8,len(dest)-offset,len(part))
        dest.extend(part)
    require(found==set(replacements),"Payload manquant")
    struct.pack_into(">Q",dest,24,len(dest))
    require([(r[1],r[2]) for r in unity.object_table(dest)]==
            [(r[1],r[2]) for r in unity.object_table(data)],"Table d’objets divergente")
    return bytes(dest)


def bundle_preview(src,replacements,folder=LAB):
    from tools.flags_lab import plain
    with unity.bundle(src) as (engine,nodes,_,chunks):
        require(len(nodes)==1 and nodes[0][0]==0 and nodes[0][2]&4,"Format de bundle non pris en charge")
        data = b"".join(chunks)
    output = build_serialized(data,replacements)
    path = folder/src.name
    save(path,plain(output,[(0,len(output),*nodes[0][2:])],engine),LOCAL)
    require(unity.payloads(path)==replacements,"Erreur de relecture "+src.name)
    return dict(name=path.name,size=path.stat().st_size,sha256=catalog.sha(path),verified=True)


def build():
    from .workspace import PACKAGES
    source = PACKAGES/"sab.extended-nations-0.1.0/attt.json"
    p = maps.load(source)
    raw,states,meta,report = project(launcher.discover(),p)
    clean = launcher.STAGE/catalog.REL
    report["artifacts"] = [bundle_preview(next(clean.glob("gameconfig_*.bundle")),{"GameConfig":raw}),
                           bundle_preview(next(clean.glob("predefinedstates_*.bundle")),states)]
    report["source_manifest"] = catalog.sha(source)
    save(SCENARIOS,meta,LOCAL)
    save(LOGS/"projection-80.json",report,LOGS)
    return report


if __name__=="__main__":
    print(build()["artifacts"])
