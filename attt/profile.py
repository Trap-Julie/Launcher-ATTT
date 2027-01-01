"""The audited profile is recognized for diagnostics only."""
from .domain import Definitions, Scenario
from .unity import require

BUILD = "23853469"
CATALOG = "aa1efef822f4c351c2f050a02b7851285bb1d07e6d2081d58bebf70d31517018"
CONFIG = "2e51bad43b1eda6681e07b1468e06811963b1179bb8adf37dfab9608e55a40c0"


def known(steam, catalog):
    return (steam.get("buildid") == BUILD and catalog["sha256"] == CATALOG
            and catalog["addressables"] == "1.25.0")


def index(rows, field):
    require(isinstance(rows, list) and rows, "liste vide ou invalide")
    result = {}
    for row in rows:
        key = row[field]
        require(type(key) is int and key > 0 and key not in result, f"{field} invalide ou dupliqué")
        result[key] = row
    return result


def config(raw):
    collections = raw["Collections"]
    countries = index(collections["Country"], "Id")
    territories = index(collections["Territory"], "Id")
    names = {k: row["Name"] for k, row in countries.items()}
    require(all(isinstance(x, str) and x.strip() for x in names.values()), "nom de pays invalide")
    components = collections["Component"]
    require(isinstance(components, list) and all(isinstance(x, dict) for x in components),
            "Component invalide")
    for key in ("Decal", "Entity"):
        require(isinstance(collections.get(key, []), list), "collection invalide "+key)
    summary = dict(change=raw["ChangeNumber"], collections=len(collections),
                   countries=len(names), territories=len(territories),
                   decals=len(collections.get("Decal", [])), entities=len(collections["Entity"]),
                   components=len(components), decal_slots=sum("DecalSlots" in c for c in components))
    return Definitions(names, frozenset(territories)), summary


def drift(summary):
    expected = dict(collections=99, change=34827, decals=19, entities=165,
                    components=249, decal_slots=249)
    return {k: dict(expected=v, actual=summary[k]) for k, v in expected.items() if summary[k] != v}


def state(raw):
    data = raw["Countries"]
    countries = index(data["Countries"], "ConfigId")
    territories = index(data["Territories"], "ConfigId")
    capitals, ownership = {}, set()
    for key, row in countries.items():
        capital, ids = row["CapitalConfigId"], row["TerritoriesConfigIds"]
        require(type(capital) is int and isinstance(ids, list)
                and all(type(i) is int for i in ids), "références d'état invalides")
        capitals[key] = capital
        ownership.update(ids)
    return Scenario(frozenset(countries), frozenset(territories), capitals, frozenset(ownership))
