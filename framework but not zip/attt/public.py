"""Data-only package API 0.1. No imperative scripts or native engine identifiers."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from .unity import require

API = "0.1.0"
ID = r"[a-z][a-z0-9-]*(?:\.[a-z][a-z0-9-]*)+"
REF = ID + r"/[a-z][a-z0-9_-]*/[a-z0-9][a-z0-9_.-]*"
SUPPORTED = {"map.project", "map.flags", "data.patch"}
ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, OverflowError)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      indent=2).encode("utf-8")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Clé JSON répétée " + key)
        result[key] = value
    return result


def decode(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    json.dumps(obj, allow_nan=False)
    return obj


def version(value):
    require(re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", value),
            "Version attendue sous la forme 1.0.0")
    return tuple(map(int, value.split(".")))


def accepts(value, interval):
    current = version(value)
    require(isinstance(interval, str) and interval.strip(), "Intervalle de versions vide")
    valid = True
    for test in interval.split():
        match = re.fullmatch(r"(>=|<=|>|<|=)?([0-9.]+)", test)
        require(match, "Intervalle invalide " + test)
        op, target = match.groups()
        goal = version(target)
        valid &= {">=": current >= goal, "<=": current <= goal, ">": current > goal,
                  "<": current < goal, "=": current == goal, None: current == goal}[op]
    return valid


def digest(data):
    return hashlib.sha256(data).hexdigest()


def asset(root, name):
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*", name)
            and all(part not in (".", "..") and not part.endswith(".") for part in name.split("/"))
            and PurePosixPath(name).suffix in (".json", ".png") and name.lower() != "attt.json",
            f"Ressource interdite {name}")
    file = root.joinpath(*name.split("/"))
    require(file.resolve().is_relative_to(root.resolve()) and file.is_file()
            and file.stat().st_size <= 32*1024**2, f"Ressource absente ou invalide {name}")
    return file.read_bytes()


def read(root):
    root = Path(root)
    manifest = decode((root/"attt.json").read_bytes())
    require(re.fullmatch(ID, manifest["id"]), "Identifiant auteur.mod attendu")
    for field in ("name", "author", "description"):
        require(isinstance(manifest[field], str) and manifest[field].strip(), "Champ requis " + field)
    version(manifest["version"])
    require(accepts(API, manifest["api"]), "Version d’API incompatible")
    require(type(manifest.get("priority", 0)) is int, "Priorité entière requise")
    caps = manifest["capabilities"]
    require(isinstance(caps, list) and set(caps) <= SUPPORTED, "Capacité non reconnue")
    for kind in ("requires", "optional"):
        for key, interval in manifest.get(kind, {}).items():
            require(re.fullmatch(ID, key), "Dépendance invalide")
            accepts(API, interval)
    for kind in ("conflicts", "overrides"):
        require(isinstance(manifest.get(kind, []), list) and
                all(re.fullmatch(ID, k) for k in manifest.get(kind, [])), "Liste invalide " + kind)
    files = {}
    require(isinstance(manifest["resources"], dict), "Table de ressources requise")
    for name, checksum in manifest["resources"].items():
        raw = asset(root, name)
        require(digest(raw) == checksum, "SHA-256 divergent " + name)
        if name.endswith(".json"):
            decode(raw)
        else:
            from .maps import png
            require("map.flags" in caps, "Capacité map.flags requise")
            png(raw)
        files[name] = raw
    require(len({x.casefold() for x in files}) == len(files), "Doublon de chemin")
    ops = manifest.get("operations", [])
    require(isinstance(ops, list) and (not ops or "data.patch" in caps), "Opérations non déclarées")
    seen = set()
    for op in ops:
        require(re.fullmatch(REF, op["target"]) and re.fullmatch(r"[a-zA-Z_]\w*", op["field"])
                and "value" in op, "Opération invalide")
        key = op["target"], op["field"]
        require(key not in seen, "Opération répétée")
        seen.add(key)
    if "map.project" in caps:
        from .maps import from_public
        project = from_public(files)
        require(project["namespace"] == manifest["id"], "Identifiant de carte différent du manifeste")
    return manifest, files


def resolve(manifests):
    """Stable dependency order. Lower priorities first. No silent override."""
    pending, issues, order, writes = {}, [], [], {}
    for mod in manifests:
        key = mod["id"]
        if key in pending:
            issues.append("Identifiant répété " + key)
        pending[key] = mod
    deps = {}
    for key, mod in pending.items():
        deps[key] = set()
        for kind in ("requires", "optional"):
            for name, interval in mod.get(kind, {}).items():
                if name not in pending:
                    if kind == "requires":
                        issues.append(f"{key} demande {name} {interval}")
                else:
                    deps[key].add(name)
                    if not accepts(pending[name]["version"], interval):
                        issues.append(f"{key} demande {name} {interval} • version incompatible")
        for name in mod.get("conflicts", []):
            if name in pending:
                issues.append(f"{key} incompatible avec {name}")
        deps[key].update(set(mod.get("overrides", [])) & pending.keys())
    while pending:
        ready = [k for k in pending if not deps[k].intersection(pending)]
        if not ready:
            issues.append("Cycle ou dépendance bloquée " + ", ".join(sorted(pending)))
            break
        key = min(ready, key=lambda k: (pending[k].get("priority", 0), k))
        mod = pending.pop(key)
        order.append(key)
        ops = list(mod.get("operations", []))
        if "map.project" in mod["capabilities"]:
            ops.append(dict(target="attt.world/map/combined", field="snapshot",
                            value=mod["resources"]["map.json"]))
        for op in ops:
            field = op["target"] + "#" + op["field"]
            old = writes.get(field)
            if old and encode(old["value"]) != encode(op["value"]):
                if old["source"] not in mod.get("overrides", []):
                    issues.append(f"Conflit {field} entre {old['source']} et {key}")
                    continue
            writes[field] = dict(source=key, value=op["value"])
    return dict(order=order, errors=issues, fields=writes, valid=not issues, can_activate=False)
