"""Verify the frozen first playable build without launching it or writing to it."""
from pathlib import Path
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from attt import public, catalog
from attt.workspace import LOCAL, ROOT
from attt.unity import require

BASELINE = ROOT/"e/c/g"
BACKUP = LOCAL/"restore-214050"


def verify():
    hashes = BACKUP/"hashes.json"
    archive = BACKUP/"runtime.zip"
    require(catalog.sha(hashes)=="a56ac9c166b07bc9a533d3758c0db94226b51309c840e62cb2474920a83f02e3",
            "Inventaire de la première version altéré")
    require(catalog.sha(archive)=="11082df62212b54fab717c06d5b82dea8aff121e3cbd787653ee7b3d9a2f3cc9",
            "Archive de secours altérée")
    lock = public.decode(hashes.read_bytes())
    require(len(lock)==117 and {p.relative_to(BASELINE).as_posix() for p in BASELINE.rglob("*")
            if p.is_file()}==set(lock),"Copie initiale incomplète ou modifiée")
    with zipfile.ZipFile(archive) as z:
        for name,expected in lock.items():
            path = BASELINE/name
            require(path.resolve()==path and path.stat().st_nlink==1 and catalog.sha(path)==expected,name)
            if name in z.namelist():
                require(public.digest(z.read(name))==expected,name)
            else:
                require(catalog.sha(ROOT/"s/c/g"/name)==expected,name)
    return len(lock)


if __name__=="__main__":
    print(verify(),"fichiers vérifiés. Copie initiale et secours conformes.")
