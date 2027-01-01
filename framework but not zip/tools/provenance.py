"""Build a portable index from the already verified private P0 snapshot."""
from pathlib import Path
import json
import zipfile
from hashlib import file_digest

VAULT = Path(__file__).resolve().parents[1] / "private"
WIN = "Arms Trade Tycoon Tanks_Data/StreamingAssets/aa/StandaloneWindows64/"


def summary():
    files = json.loads((VAULT / "inventory.json").read_bytes())["files"]
    roots = ("launcher/main", "launcher/presentation", "noarms/main", "noarms/presentation",
             "nations", "planner", "audit", "installation", "steam")

    def members(prefix, suffix):
        return {k[len(prefix):]: r["sha256"] for k, r in files.items()
                if k.startswith(prefix) and k.endswith(suffix)}

    def compare(first, second, suffix, count):
        a, b = members(first, suffix), members(second, suffix)
        if a != b or len(a) != count:
            raise ValueError(f"Écart entre {first} et {second}")
        return a

    packages = {}
    with zipfile.ZipFile(VAULT / "history.zip") as archive:
        for folder in ("nations/Iran1914", "nations/extended nations",
                       "noarms/main/NoArmsIncompatibility", "noarms/presentation/NoArmsIncompatibility",
                       "installation/Mods/extended nations", "installation/Mods/NoArmsIncompatibility"):
            meta = json.loads(archive.read(folder+"/mod.json"))
            packages[folder] = dict(name=meta["name"], version=meta["version"],
                                    bundles=members(folder+"/files/"+WIN, ".bundle"))
    pairs = {
        "launcher": compare("launcher/main/", "launcher/presentation/", "launcher.py", 1),
        "nations": compare("nations/extended nations/files/"+WIN,
                           "installation/Mods/extended nations/files/"+WIN, ".bundle", 3),
        "noarms": compare("noarms/main/out/", "installation/Mods/NoArmsIncompatibility/files/"+WIN,
                          ".bundle", 2),
        "flags": compare("planner/ATTT-Map-Editor/ATTTMapEditor_Data/exports/Export_For_Codex/assets/flags/",
                         "nations/extended nations/data/map_editor/Export_For_Codex/assets/flags/", ".png", 19),
    }
    with (VAULT / "history.zip").open("rb") as f:
        archive_sha = file_digest(f, "sha256").hexdigest()
    with (VAULT / "inventory.json").open("rb") as f:
        inventory_sha = file_digest(f, "sha256").hexdigest()
    return dict(inventoried=len(files), archived=sum(v["archived"] for v in files.values()),
                groups={k: len(members(k+"/", "")) for k in roots}, packages=packages,
                matching_sha256=pairs, archive_sha256=archive_sha, inventory_sha256=inventory_sha,
                reference="uncertified")


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True))
