"""Steam and compact Addressables catalog. No path supplied by a catalog is opened directly."""
import base64
import hashlib
import json
import re
import struct
from pathlib import Path
from .unity import require

RUNTIME = "{UnityEngine.AddressableAssets.Addressables.RuntimePath}/"
PLATFORM = "StandaloneWindows64"
LOCATOR = "AddressablesMainContentCatalog"
AA = Path("Arms Trade Tycoon Tanks_Data/StreamingAssets/aa")
REL = AA / PLATFORM


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def manifest(text):
    # Only direct AppState properties count. Depot sections may also contain buildids.
    tokens = re.findall(r'"([^"]*)"|([{}])', text.lstrip("\ufeff"))
    require(tokens[:2] == [("AppState", ""), ("", "{")], "manifeste Steam illisible")
    depth, result, key = 1, {}, None
    for value, brace in tokens[2:]:
        if brace:
            depth += 1 if brace == "{" else -1
            require(depth >= 0, "structure Steam incorrecte")
            key = None
        elif depth == 1:
            if key is None:
                key = value.lower()
            else:
                require(key not in result, "clé Steam dupliquée")
                result[key] = value
                key = None
    require(depth == 0 and result["appid"] == "1662210" and result["buildid"].isdigit(),
            "jeu ou build non identifié")
    return {k: result[k] for k in ("appid", "buildid", "installdir")}


def leaf(value, prefix, suffix):
    value = value.replace("\\", "/")
    require(value.startswith(prefix), "chemin Addressables non local")
    name = value[len(prefix):]
    require(re.fullmatch(r"[\w.() -]+", name) and not name.startswith(".") and
            name.endswith(suffix), "nom de fichier interdit")
    return name


def options(extra, pos):
    require(0 <= pos < len(extra) and extra[pos] == 7, "option de bundle absente")
    pos += 1
    pos += 1+extra[pos]
    cls = extra[pos+1:pos+1+extra[pos]]
    require(cls.endswith(b".AssetBundleRequestOptions"), "type d'option inconnu")
    pos += 1+extra[pos]
    size, = struct.unpack_from("<I", extra, pos)
    pos += 4
    require(pos+size <= len(extra) and size % 2 == 0, "options tronquées")
    obj = json.loads(extra[pos:pos+size].decode("utf-16le"))
    n, crc = obj["m_BundleSize"], obj["m_Crc"]
    require(type(n) is int and n >= 0 and type(crc) is int and 0 <= crc < 2**32,
            "taille ou CRC invalide")
    return n, crc


def buckets(blob, keys, count):
    total, = struct.unpack_from("<I", blob)
    require(total == struct.unpack_from("<I", keys)[0], "nombre de clés")
    pos = 4
    result = []
    for _ in range(total):
        key, n = struct.unpack_from("<II", blob, pos)
        pos += 8
        require(4 <= key < len(keys) and n <= count, "index de clé invalide")
        entries = struct.unpack_from(f"<{n}I", blob, pos)
        require(all(i < count for i in entries), "dépendance hors table")
        result.append(entries)
        pos += 4*n
    require(pos == len(blob), "taille de table incohérente")
    return result


def decode(catalog):
    require(catalog["m_LocatorId"] == LOCATOR and not catalog.get("m_InternalIdPrefixes"),
            "catalogue ou préfixes inconnus")
    entries, refs, keys, extra = (
        base64.b64decode(catalog[f"m_{table}DataString"], validate=True)
        for table in ("Entry", "Bucket", "Key", "Extra"))
    count, = struct.unpack_from("<I", entries)
    require(len(entries) == 4+28*count, "table d'entrées tronquée")
    links = buckets(refs, keys, count)
    files, ids, assets = {}, {}, {}
    for i, row in enumerate(struct.iter_unpack("<7i", entries[4:])):
        internal, provider, dep, _, pos, primary, resource = row
        require(min(internal, provider, primary, resource) >= 0 and primary < len(links)
                and -1 <= dep < len(links), "index Addressables invalide")
        path = catalog["m_InternalIds"][internal].replace("\\", "/")
        kind = catalog["m_ProviderIds"][provider].split(".")[-1]
        if kind == "AssetBundleProvider":
            name = leaf(path, RUNTIME+PLATFORM+"/", ".bundle")
            require(name not in files, "bundle dupliqué")
            n, crc = options(extra, pos)
            files[name] = dict(entry=i, size=n, crc=crc)
            ids[i] = name
        elif kind == "BundledAssetProvider":
            asset = path.split("/")[-1]
            if asset in ("GameConfig.asset", "IconsAtlas.spriteatlasv2") or (
                    asset.startswith("CountriesState_") and asset.endswith(".asset")):
                require(dep >= 0, "dépendance manquante pour "+asset)
                assets.setdefault(asset, []).append((i, links[dep]))
    resolved = {}
    for asset, rows in assets.items():
        targets = {ids[idx] for _, group in rows for idx in group}
        require(len(targets) == 1 and all(group for _, group in rows), "résolution ambiguë "+asset)
        resolved[asset] = dict(entries=[i for i, _ in rows], bundle=targets.pop())
    require(files, "aucun bundle")
    return dict(entries=count, files=files, assets=resolved)


def read(aa):
    settings = json.loads((aa / "settings.json").read_bytes())
    require(settings["m_buildTarget"] == PLATFORM, "plateforme non prise en charge")
    locations = [x for x in settings["m_CatalogLocations"] if LOCATOR in x["m_Keys"]]
    require(len(locations) == 1, "catalogue principal non unique")
    path = aa / leaf(locations[0]["m_InternalId"], RUNTIME, ".json")
    raw = path.read_bytes()
    return dict(addressables=settings["m_AddressablesVersion"],
                sha256=hashlib.sha256(raw).hexdigest(), **decode(json.loads(raw)))
