"""Build 23853469 corrections found in the ATTTL game log and world view."""
from copy import deepcopy
import hashlib
import re
import struct
from . import catalog, unity, rebase
from .unity import require
from .workspace import LOCAL, save

DIRECT = {656,662,669,670,671,672,673,674,675,676,677,678,731}
FR = {"Montenegro":"Monténégro","Argentina":"Argentine","Brazil":"Brésil",
      "El Salvador":"Salvador","Dominican Republic":"République dominicaine",
      "Haiti":"Haïti","Colombia":"Colombie","Chile":"Chili","Bolivia":"Bolivie",
      "Peru":"Pérou","Ecuador":"Équateur"}
PLACES = {
    "en":{"La Havana":"Havana","Saint-Domingue":"Santo Domingo","Jamaïca":"Jamaica",
          "Antilles Française":"French Antilles","Trinidad and Tabago":"Trinidad and Tobago",
          "Panama canal":"Panama Canal","Falkland":"Falkland Islands","Curacao":"Curaçao"},
    "fr":{"Tehran":"Téhéran","Isfahan":"Ispahan","Shiraz":"Chiraz","La Havana":"La Havane",
          "Panama canal":"Canal de Panama","Virgin Islands":"Îles Vierges","Jamaïca":"Jamaïque",
          "Antilles Française":"Antilles françaises","Trinidad and Tabago":"Trinité-et-Tobago",
          "Curacao":"Curaçao","Falkland":"Îles Malouines","Montenegro":"Monténégro"}}
ADJECTIVES = {
    "en":"Iranian Montenegrin Guatemalan Salvadoran Honduran Costa_Rican Nicaraguan Panamanian Cuban Haitian Dominican Venezuelan Colombian Brazilian Paraguayan Uruguayan Argentinian Chilean Bolivian Peruvian Ecuadorian",
    "fr":"iranien monténégrin guatémaltèque salvadorien hondurien costaricien nicaraguayen panaméen cubain haïtien dominicain vénézuélien colombien brésilien paraguayen uruguayen argentin chilien bolivien péruvien équatorien"}
TAGS = "irn mne gua els hon cos nic pan cub hai dom ven col bre par uru arg chl bol per equ".split()
FORMATIONS = {"en":["Division","Dragoons","Hussars","Brigade","Battalion"],
              "fr":["Division","Dragons","Hussards","Brigade","Bataillon"]}


def repair(cfg,stock,flags):
    # Keep the actual owner in all scenarios. No invented foreign client.
    direct = {t["Id"] for t in cfg["Territory"] if t["IsColony"] and t["ClientCountry"] is None}
    require(direct==DIRECT,"Liste des dépendances sans client inattendue")
    for t in cfg["Territory"]:
        if t["Id"] in direct:
            t["IsColony"] = False
    def budgets(c):
        return c["CountriesSettings"][0]["MilitaryBudget"]["CountriesSettings"]
    rows = budgets(cfg)
    japan = deepcopy(next(x for x in budgets(stock) if x["Country"]["Id"]==12))
    require(japan["Id"]==64 and not any(x["Country"]["Id"]==12 for x in rows),"Budget du Japon inattendu")
    old = rebase.unique(rows)[64]
    require(old["Country"]["Id"]==64,"Conflit de budget inconnu")
    old["Id"] = max(x["Id"] for x in rows)+1
    rows.append(japan)
    expected = set(range(1,81))-{9,10}
    for key in rebase.BUDGETS:
        settings = cfg["CountriesSettings"][0][key]["CountriesSettings"]
        require(len(rebase.unique(settings))==len(expected) and
                {x["Country"]["Id"] for x in settings}==expected,"Budget incomplet • "+key)
    units = cfg["MilitaryUnitInfo"]
    templates = [x for x in units if x["Country"]["Id"]==63]
    countries = rebase.unique(cfg["Country"])
    missing = expected-{x["Country"]["Id"] for x in units}
    require(missing=={x["id"] for x in flags.values()} and len(templates)==7,"Modèle des unités différent")
    # These are name lookups, not new armies. Keep counts and types from the project.
    uid = max(x["Id"] for x in units)
    label_id = 1000000
    labels = {}
    for cid in sorted(missing):
        nation = countries[cid]
        types = set()
        for donor in templates:
            row = deepcopy(donor)
            uid += 1
            row.update(Id=uid,Country=dict(Id=cid,DisplayName=nation["Name"]))
            types.update(t["Id"] for t in row["Types"])
            for index,entry in enumerate(row["NameLocaleIds"],1):
                key = f"attt_unit_{cid}_{donor['Id']}_{index}"
                label_id += 1
                labels[key] = ["mexico_infantry_name1","mexico_cavalry_name1","mexico_cavalry_name2",
                               "mexico_artillery_name1","mexico_tank_name1"].index(entry["Value"])
                entry.update(Id=label_id,Value=key)
            units.append(row)
        require(all(r["UnitType"]["Id"] in types for r in nation["InitialUnits"]),"Type absent")
    rebase.unique(units)
    return labels


def translations(cfg,flags,units,lang,labels=None):
    forms = FORMATIONS.get(lang,FORMATIONS["en"])
    text = {key:("{0} " if i==4 else "{0} {1} ")+forms[i] for key,i in units.items()}
    places = PLACES.get(lang,{})
    adjectives = dict(zip(TAGS,ADJECTIVES.get(lang,ADJECTIVES["en"]).split(),strict=True))
    nations = rebase.unique(cfg["Country"])
    for code,info in flags.items():
        row = nations[info["id"]]
        name = row["Name"]
        title = (labels or {}).get(code,FR.get(name,name) if lang=="fr" else name)
        tag = info["icon"].removeprefix("sprite_icon_ext_")
        for stem in {name.lower(),name.lower().replace(" ",""),name.lower().replace(" ","_"),"ext_"+tag}:
            for suffix in ("name","prefix","adjective"):
                text["country_"+stem+"_"+suffix] = (adjectives[tag].replace("_"," ")
                    if suffix=="adjective" and code not in (labels or {}) else title)
        for era in row["EraSettings"]:
            if key:=era["HistoryDescLocaleId"]:
                capital = row["CapitalTerritory"]["DisplayName"]
                capital = places.get(capital,capital)
                text[key] = (f"{title} a pour capitale {capital}." if lang=="fr"
                             else f"The capital of {title} is {capital}.")
    for row in cfg["Territory"]:
        if row["Id"]>=644 or row["Id"]==189 or row["NameLocaleId"].startswith("territory_attt_"):
            user_label = row["NameLocaleId"].startswith("territory_attt_")
            value = row["Name"] if user_label else places.get(row["Name"],row["Name"])
            text[row["NameLocaleId"]] = value
            for point in row["PlaceOfInterest"]:
                text[point["Value"]] = value
    return text


def table(obj,lang):
    # SharedTableData and StringTable in Unity Localization, audited build only.
    pos = 116 if lang=="shared" else 84 if lang=="en" else 76
    require(b"UILocalizations" in obj[28:64],"Table de traduction inconnue")
    n, = struct.unpack_from("<I",obj,pos)
    require(8000<=n<=12000,"Nombre de textes invalide")
    i = pos+4
    rows = {}
    for _ in range(n):
        k,z = struct.unpack_from("<qI",obj,i)
        require(k not in rows and i+12+z<=len(obj),"Identifiant de traduction invalide")
        rows[k] = obj[i+12:i+12+z].decode()
        i = (i+12+z+3)&~3
        meta, = struct.unpack_from("<I",obj,i)
        i += 4+meta*8
    require(len(obj)-i in (124,116,8),"Structure de fin de table inconnue")
    return pos,i,rows


def extend(data,lang,values,ids):
    pos,pid,_,start,size = next(row for row in unity.object_table(data) if row[2]==114 and row[4]>100000)
    obj = data[start:start+size]
    header,tail,old = table(obj,lang)
    if lang=="shared":
        require(not ids,"Clés initialisées deux fois")
        for key in sorted(values.keys()-set(old.values())):
            ids[key] = int.from_bytes(hashlib.sha256(("sab.extended-nations/"+key).encode()).digest()[:7],"little")+2**60
        require(len(ids)==len(set(ids.values())),"Collision de clés")
    new = {v:k if lang=="shared" else values[k] for k,v in ids.items()}
    require(not new.keys()&old.keys(),"Collision avec le jeu")
    part = bytearray(obj[:header])+struct.pack("<I",len(old)+len(new))+obj[header+4:tail]
    for k,value in new.items():
        b = value.encode()
        part.extend(struct.pack("<qI",k,len(b))+b+bytes(-len(b)%4+4))
    part.extend(obj[tail:])
    require(table(part,lang)[2]==old|new,"Textes perdus")
    # Preserve the surrounding objects byte for byte and restore 8-byte alignment.
    delta = len(part)-size
    pad = -delta%8 if start+size<len(data) else 0
    result = bytearray(data[:start])+part+bytes(pad)+data[start+size:]
    struct.pack_into(">Q",result,24,len(result))
    struct.pack_into("<I",result,pos+16,len(part))
    for p,_,_,s,_ in unity.object_table(data):
        if s>start:
            offset, = struct.unpack_from("<Q",data,p+8)
            struct.pack_into("<Q",result,p+8,offset+delta+pad)
    for _,key,_,s,z in unity.object_table(result):
        if key!=pid:
            _,_,_,a,b = next(r for r in unity.object_table(data) if r[1]==key)
            require(data[a:a+b]==result[s:s+z],"Objet voisin altéré")
    return bytes(result)


def localize(clean,target,cfg,flags,units,labels=None):
    from tools.flags_lab import read,plain
    ids,files = {},{}
    paths = [clean/"localization-assets-shared_assets_all.bundle",*sorted(clean.glob("localization-string-tables-*.bundle"))]
    require(len(paths)==8,"Langues du build incomplètes")
    for path in paths:
        lang = "shared" if path==paths[0] else re.search(r"\((\w+)\)",path.name)[1]
        engine,nodes,data = read(path)
        require(len(nodes)==1 and nodes[0][0]==0 and nodes[0][2]&4,"Bundle de langue inconnu")
        values = translations(cfg,flags,units,lang,labels)
        output = extend(data,lang,values,ids)
        file = target/path.name
        save(file,plain(output,[(0,len(output),*nodes[0][2:])],engine),LOCAL)
        require(read(file)[2]==output,"Relecture des traductions impossible")
        files[file.name] = file
    return files,len(ids)
