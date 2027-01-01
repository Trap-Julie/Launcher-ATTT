"""Observe legacy packages as evidence and simulate joint targeting, without applying."""
import json
from . import profile, unity
from .catalog import REL, sha
from .inventory import READ_ERRORS


def packages(folders, active, files, issue, verified):
    reports, configs, targets = [], {}, {}
    for folder in folders:
        try:
            meta = json.loads((folder / "mod.json").read_bytes())
            key = folder.name
            row = dict(key=key, name=meta["name"], version=meta["version"], targets={})
            reports.append(row)
            root = folder / "files" / REL
            unity.require(root.is_dir(), "arborescence files non reconnue")
            configs_found = []
            for path in sorted(root.glob("*.bundle")):
                name, digest = path.name, sha(path)
                actual = active / name
                match = actual.is_file() and sha(actual) == digest
                row["targets"][name] = dict(sha256=digest, catalogued=name in files,
                                             same_bytes_on_disk=match)
                targets.setdefault(name, {})[key] = digest
                if name not in files:
                    issue("MOD_TARGET_OBSOLETE", mod=key, file=name)
                elif files[name]["crc"] and unity.crc(path) != files[name]["crc"]:
                    issue("MOD_CRC_MISMATCH", mod=key, file=name)
                if name.startswith("gameconfig_assets_"):
                    configs_found.append(path)
            unity.require(row["targets"], "aucun bundle")
            if configs_found:
                unity.require(len(configs_found) == 1, "plusieurs GameConfig")
                raw = unity.payloads(configs_found[0])["GameConfig"]
                definitions, summary = profile.config(raw)
                row["config"] = summary
                row["config_file"] = configs_found[0].name
                configs[key] = definitions
                changes = profile.drift(summary)
                if verified and changes:
                    issue("MOD_SCHEMA_DRIFT", mod=key, fields=changes)
        except READ_ERRORS as exc:
            issue("MOD_UNREADABLE", mod=folder.name, reason=str(exc))
    for target, sources in targets.items():
        if len(set(sources.values())) > 1:
            issue("MOD_TARGET_CONFLICT", file=target, mods=sorted(sources))
    return reports, configs


def identify(bundle, reports, configs):
    # Co-packaging and byte equality, never loose filenames or ConfigId guesses.
    matches = [r for r in reports if r["key"] in configs and
               r["targets"].get(bundle, {}).get("same_bytes_on_disk")]
    hashes = {r["targets"][r["config_file"]]["sha256"] for r in matches}
    if len(hashes) != 1:
        return None, None
    key = matches[0]["key"]
    return key, configs[key]
