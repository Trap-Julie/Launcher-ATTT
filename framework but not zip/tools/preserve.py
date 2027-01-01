"""Private, create-only P0 snapshot. No extraction, deployment or restore."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "private"
DOCS = Path.home() / "Documents"
GAME = Path(r"D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks")
SOURCES = {
    "launcher/main": DOCS / "New project",
    "launcher/presentation": DOCS / "ATTT/Launcher-ATTT",
    "noarms/main": DOCS / "New project 2",
    "noarms/presentation": DOCS / "ATTT/no canon restriction mod",
    "nations": DOCS / "New project 3",
    "planner": DOCS / "New project 4",
    "audit": ROOT.parent / "outputs",
    "installation": GAME,
    "steam": GAME.parents[1] / "appmanifest_1662210.acf",
}


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory():
    for label, root in SOURCES.items():
        if not root.exists():
            raise FileNotFoundError(root)
        for path in sorted(root.rglob("*")) if root.is_dir() else [root]:
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"Lien non pris en charge : {path}")
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix() if path != root else path.name
            if label == "audit" and rel not in ("ATTT_Audit_technique.md", "ATTT_Releve_technique.md"):
                continue
            include = label not in ("installation", "steam") or (
                rel.startswith(("Mods/", "Backup/")) and path.suffix.lower() in
                {".json", ".txt", ".md", ".svg", ".png"}
            )
            with path.open("rb") as f:
                checksum = digest(f)
            info = path.stat()
            yield f"{label}/{rel}", path, dict(size=info.st_size, modified_ns=info.st_mtime_ns,
                                                 sha256=checksum, archived=include)


def snapshot():
    VAULT.mkdir(exist_ok=False)
    rows = {}
    with zipfile.ZipFile(VAULT / "history.zip", "x", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for key, path, record in inventory():
            rows[key] = record
            if record["archived"]:
                archive.write(path, key)
    manifest = {"roots": {k: str(v) for k, v in SOURCES.items()}, "files": rows}
    with (VAULT / "inventory.json").open("x", encoding="utf-8") as out:
        json.dump(manifest, out, ensure_ascii=False, indent=1)


def verify(originals):
    rows = json.loads((VAULT / "inventory.json").read_bytes())["files"]
    archived = [key for key, value in rows.items() if value["archived"]]
    with zipfile.ZipFile(VAULT / "history.zip") as archive:
        if archive.namelist() != archived:
            raise ValueError("Liste de fichiers divergente")
        for key in archived:
            with archive.open(key) as stream:
                if digest(stream) != rows[key]["sha256"]:
                    raise ValueError(key)
    print(f"SHA-256 OK : {len(archived)} copies sur {len(rows)} fichiers inventoriés")
    if originals:
        current = {key: record for key, _, record in inventory()}
        changes = sorted(k for k in rows.keys() | current.keys() if rows.get(k) != current.get(k))
        if changes:
            raise ValueError(changes[:12])
        print("Originaux inchangés (liste, SHA-256, tailles et dates de modification)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "check", "compare"])
    action = parser.parse_args().action
    if action == "create":
        snapshot()
    verify(action == "compare")
