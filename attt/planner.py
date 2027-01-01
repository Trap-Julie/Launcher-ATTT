"""Read-only preflight for Map Planner v1. Never follow project-supplied paths."""
import json
from .catalog import sha
from .unity import require


def preview(data, issue):
    projects = sorted((data / "projects").glob("*.json"))
    require(len(projects) == 1, "un seul projet v1 attendu pour la préanalyse")
    project = json.loads(projects[0].read_bytes())
    require(project["schema_version"] == 1, "version du projet inconnue")
    export = data / "exports/Export_For_Codex"
    report = dict(project=projects[0].name, sha256=sha(projects[0]),
                  coordinates=project["coordinate_system"], suppressed=project["suppressed_city_ids"])
    for kind in ("countries", "cities"):
        rows = project[kind]
        ids = {x["id"] for x in rows}
        combined = json.loads((export / f"combined_{kind}.json").read_bytes())
        additions = json.loads((export / f"{kind}.json").read_bytes())
        expected = {x["id"] for x in rows if x["source"] == "project"}
        if (len(rows) != len(ids) or len(combined) != len(ids) or ids != {x["id"] for x in combined}
                or len(expected) != len(additions) or expected != {x["id"] for x in additions}):
            issue("PLANNER_EXPORT_DRIFT", collection=kind)
        report[kind] = dict(total=len(rows), additions=len(additions),
                            external=sum(x["source"] == "mod" for x in rows))
    owners = {c["id"] for c in project["countries"]}
    if any(c["country_id"] not in owners for c in project["cities"]):
        issue("PLANNER_OWNER_MISSING")
    flags = {p.stem: sha(p) for p in sorted((export / "assets/flags").glob("*.png"))}
    if set(flags) != {x["id"] for x in project["countries"] if x.get("flag_path")}:
        issue("PLANNER_FLAG_DRIFT")
    report["flag_hashes"] = flags
    return report
