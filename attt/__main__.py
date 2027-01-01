import argparse
import json
from .api import analyze


def render(report):
    plan = report["plan"]
    info = report["inventory"]
    lines = [f"ATTT | Steam {report['steam'].get('buildid', '?')} | {plan['status']}",
             "Lecture seule. Aucune opération de chargement."]
    if info:
        lines += [f"{report['catalog']['entries']} entrées | {info['expected']} bundles attendus | "
                  f"{info['physical']} sur disque | CRC {info['crc_checked']}/{info['crc_declared']}"]
    for row in report["findings"]:
        if "scenario" not in row or "count" not in row:
            detail = {k: v for k, v in row.items() if k not in ("scope", "level", "code")}
            lines.append(f"[{row['scope']} / {row['level']}] {row['code']} {detail}")
    for name, row in report["scenarios"].items():
        changes = row["identity_changes"]
        lines.append(f"{name} | pays absents {row['missing_countries']} | "
                     f"territoires absents {len(row['missing_territories'])} | "
                     f"identités modifiées {len(changes) if changes is not None else '?'}")
    if "planner" in report:
        lines.append(f"Map Planner | {report['planner']}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Diagnostic ATTT hors jeu, sans écriture.")
    parser.add_argument("game", help="Dossier Steam du jeu")
    parser.add_argument("--quick", action="store_true", help="Différer les CRC au-delà de 64 Mio")
    parser.add_argument("--json", action="store_true", help="Rapport JSON sur stdout")
    parser.add_argument("--mod", action="append", help="Dossier de mod à étudier, répétable")
    parser.add_argument("--planner", help="Dossier ATTTMapEditor_Data")
    args = parser.parse_args()
    report = analyze(args.game, full=not args.quick, mods=args.mod, planner=args.planner)
    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) if args.json else render(report))
    return {"checked": 0, "partial": 1, "blocked": 2}[report["plan"]["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
