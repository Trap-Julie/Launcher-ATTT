"""Compare selected resources and historical backups independently."""
from . import unity
from .catalog import sha
import struct
import zlib

READ_ERRORS = (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError,
               struct.error, zlib.error, RecursionError, OverflowError)


def inspect(folder, files, backup, full, issue):
    physical = {p.name: p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".bundle"}
    extras = sorted(physical.keys()-files.keys())
    if extras:
        issue("BUNDLE_OUTSIDE_CATALOG", "warning", names=extras)
    for name, row in files.items():
        path = physical.get(name)
        row["actual"] = None
        row["crc_status"] = "disabled" if not row["crc"] else "unchecked"
        if path is None:
            issue("BUNDLE_MISSING", file=name)
            continue
        row["actual"] = path.stat().st_size
        if row["actual"] != row["size"]:
            issue("SIZE_MISMATCH", file=name, expected=row["size"], actual=row["actual"])
        try:
            if row["crc"]:
                if not full and row["actual"] > 64*unity.MIB:
                    issue("CRC_DEFERRED", "warning", file=name)
                else:
                    value = unity.crc(path)
                    row["actual_crc"] = value
                    row["crc_status"] = "ok" if value == row["crc"] else "mismatch"
                    if value != row["crc"]:
                        issue("CRC_MISMATCH", file=name, expected=row["crc"], actual=value)
            else:
                with unity.bundle(path) as (version, _, _, _):
                    row["engine"] = version
        except READ_ERRORS as exc:
            issue("BUNDLE_INVALID", file=name, reason=str(exc))
        old = backup / name
        if old.is_file():
            try:
                row["historical"] = {"size": old.stat().st_size, "sha256": sha(old)}
                if row["crc"]:
                    value = unity.crc(old)
                    row["historical"]["crc"] = value
                    if value != row["crc"]:
                        issue("HISTORICAL_CRC_MISMATCH", "warning", file=name,
                              expected=row["crc"], actual=value)
            except READ_ERRORS as exc:
                issue("HISTORICAL_INVALID", "warning", file=name, reason=str(exc))
    return dict(expected=len(files), physical=len(physical), outside=extras,
                missing=sorted(files.keys()-physical.keys()),
                size_mismatches=sorted(k for k, v in files.items()
                                       if v["actual"] not in (None, v["size"])),
                crc_checked=sum("actual_crc" in r for r in files.values()),
                crc_declared=sum(bool(r["crc"]) for r in files.values()))
