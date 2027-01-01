"""Build a one-shot, private, directly copied verification tree. Never writes to Steam."""
import json
from pathlib import Path
import shutil
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from attt import catalog, profile, unity
from attt.api import analyze

stage = ROOT / "s"
inventory = json.loads((ROOT / "private/inventory.json").read_bytes())
game = Path(inventory["roots"]["installation"])
dest = stage / "c/g"
baseline = {
    "atlases": "3335c191d6674db442591a4d278c2acd2159c32f541c1b43aff5b673cf990a7d",
    "predefinedstates": "c2f3155bafa3bbbd060ebcdacd94544f03c8483794d8f0971daabad4c3994dbc"
}


def copy_once():
    stage.mkdir(exist_ok=False)
    cat = catalog.read(game / catalog.AA)
    unity.require(cat["sha256"] == profile.CATALOG, "Catalogue différent")
    # Minimal metadata for the offline reader. No Steam account fields.
    (stage / "appmanifest_1662210.acf").write_text(
        f'"AppState" {{ "appid" "1662210" "buildid" "{profile.BUILD}" "installdir" "g" }}')
    hashes = {}
    for key, row in inventory["files"].items():
        if not key.startswith("installation/"):
            continue
        rel = Path(key.removeprefix("installation/"))
        if rel.parts[0] in ("Mods", "Backup"):
            continue
        src, expected = game / rel, row["sha256"]
        if rel.parent == catalog.REL:
            if src.name not in cat["files"]:
                continue
            prefix = src.name.split("_")[0]
            if prefix in baseline:
                src = game / "Backup/originals" / rel
                expected = baseline[prefix]
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as source, target.open("xb") as out:
            shutil.copyfileobj(source, out, length=4*1024*1024)
        unity.require(catalog.sha(target) == expected, str(rel))
        hashes[rel.as_posix()] = expected
    (stage/"hashes.json").write_text(json.dumps(hashes, indent=2))
    print(len(hashes), "copies vérifiées", flush=True)


def check():
    report = analyze(dest, mods=[], full=True)
    (stage/"diagnostic.json").write_text(json.dumps(report, indent=2))
    print(report["inventory"], report["plan"], flush=True)
    unity.require(not report["plan"]["blockers"] and not report["inventory"]["outside"]
                  and report["inventory"]["crc_checked"] == 13, "Copie incohérente")


if __name__ == "__main__":
    copy_once()
    check()
