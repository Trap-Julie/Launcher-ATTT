"""Small synthetic UnityFS + Addressables dataset. No game files."""
from base64 import b64encode
import gzip
import json
from struct import pack
import zlib
from attt.catalog import AA, LOCATOR, PLATFORM, REL, RUNTIME

STATE = "CountriesState_Era2_1"
OLD = "gameconfig_assets_old.bundle"
CURRENT = "gameconfig_assets_new.bundle"
STATES = "predefinedstates_assets_test.bundle"
ATLAS = "atlas.bundle"


def encode(obj):
    return json.dumps(obj).encode()


def align(data, n):
    return data + b"\0" * (-len(data) % n)


def array(data):
    return pack("<I", len(data)) + data


def serialized(name, value):
    body = align(bytes(28) + array(name.encode()), 4)
    if name == "GameConfig":
        body += array(encode(value))
    else:
        body += bytes(4) + array(gzip.compress(encode(value), mtime=0))
    meta = b"2022.3\0" + pack("<iBIiBh", 19, 0, 1, 114, 0, 0) + bytes(32)
    meta = align(meta + pack("<I", 1), 4) + pack("<qQII", 5, 0, len(body), 0)
    start = len(meta) + 48
    header = pack(">8xI8xIQQQ", 22, len(meta), start+len(body), start, 0)
    return header + meta + body


def bundle(raw):
    info = bytes(16) + pack(">IIIHIQQI", 1, len(raw), len(raw), 0, 1, 0, len(raw), 4) + b"test\0"
    prefix = b"UnityFS\0" + pack(">I", 8) + b"5.x\0test\0"
    size = len(align(prefix+bytes(20), 16)) + len(info) + len(raw)
    return align(prefix+pack(">QIII", size, len(info), len(info), 64), 16) + info + raw


def definitions(names, territories):
    return dict(ChangeNumber=1, Collections=dict(
        Country=[dict(Id=i, Name=n) for i, n in names.items()],
        Territory=[dict(Id=i) for i in territories], Entity=[], Component=[]))


def fixture(root):
    (root / "appmanifest_1662210.acf").write_text(
        '"AppState" { "appid" "1662210" "buildid" "999" "installdir" "test" '
        '"InstalledDepots" { "buildid" "1" } }')
    game = root / "common/test"
    folder = game / REL
    folder.mkdir(parents=True)
    (game / AA / "settings.json").write_bytes(encode(dict(
        m_buildTarget=PLATFORM, m_AddressablesVersion="1.25.0",
        m_CatalogLocations=[dict(m_Keys=[LOCATOR], m_InternalId=RUNTIME+"catalog.json")])))
    state = dict(Countries=dict(
        Countries=[dict(ConfigId=39, CapitalConfigId=665, TerritoriesConfigIds=[665]),
                   dict(ConfigId=64, CapitalConfigId=-1, TerritoriesConfigIds=[])],
        Territories=[dict(ConfigId=665)]))
    rows = {CURRENT: serialized("GameConfig", definitions({39: "A"}, [1])),
            STATES: serialized(STATE, state), ATLAS: b"atlas"}
    old = bundle(serialized("GameConfig", definitions({39: "B", 64: "C"}, [665])))
    (folder / OLD).write_bytes(old)
    mod = game / "Mods/sample"
    files = mod / "files" / REL
    files.mkdir(parents=True)
    (mod / "mod.json").write_bytes(encode(dict(name="Sample", version="1")))
    (files / OLD).write_bytes(old)
    (files / STATES).write_bytes(bundle(rows[STATES]))
    entries, extra, paths = [], b"", []
    for i, (filename, raw) in enumerate(rows.items()):
        blob = bundle(raw)
        (folder / filename).write_bytes(blob)
        paths.append(RUNTIME+PLATFORM+"/"+filename)
        entries.append(pack("<7i", i, 0, -1, 0, len(extra), i, 0))
        opts = json.dumps(dict(m_BundleSize=len(blob), m_Crc=zlib.crc32(raw))).encode("utf-16le")
        cls = b"test.AssetBundleRequestOptions"
        extra += bytes([7, 0, len(cls)]) + cls + array(opts)
    # Bucket number differs from bundle index. Resolving by index would choose the wrong file.
    for j, asset in enumerate(["GameConfig.asset", STATE+".asset", "IconsAtlas.spriteatlasv2"]):
        paths.append("Assets/"+asset)
        entries.append(pack("<7i", 3+j, 1, 2-j, 0, -1, 3+j, 1))
    keys = buckets = pack("<I", 6)
    for i in [2, 1, 0, 3, 4, 5]:
        buckets += pack("<III", len(keys), 1, i)
        keys += b"\0" + array(paths[i].encode())
    cat = dict(m_LocatorId=LOCATOR, m_InternalIds=paths,
               m_ProviderIds=["AssetBundleProvider", "BundledAssetProvider"])
    for k, v in dict(Entry=pack("<I", 6)+b"".join(entries), Bucket=buckets,
                     Key=keys, Extra=extra).items():
        cat["m_"+k+"DataString"] = b64encode(v).decode()
    (game / AA / "catalog.json").write_bytes(encode(cat))
    return game
