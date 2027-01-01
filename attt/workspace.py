"""Local workspace. Writes limited to dedicated development folders."""
import os
from pathlib import Path
import tempfile
import sys
from .public import encode
from .unity import require

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT/".local"
PROJECTS = ROOT/"Cartes"
PACKAGES = ROOT/"Mods"
LOGS = ROOT/"Journaux"
DEFAULT_MAP = LOCAL/"world.png"
HISTORY = ROOT/"private/history.zip"
sys.path.insert(0, str(LOCAL/"runtime"))


def inside(path, root):
    root = Path(root)
    require(root.resolve().is_relative_to(ROOT) and path.resolve().is_relative_to(root.resolve()),
            f"Enregistrer dans {root}")
    return path


def save(path, data, root):
    inside(path, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = data if isinstance(data, bytes) else encode(data)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    try:
        os.replace(out.name, path)
    finally:
        Path(out.name).unlink(missing_ok=True)
