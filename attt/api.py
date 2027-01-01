"""API for diagnostic clients. Inputs are read-only. Returns JSON-compatible data."""
from pathlib import Path
from . import catalog, domain, inventory, legacy, profile, unity
from .inventory import READ_ERRORS


def scenarios(folder, backup, cat, packages, configs, verified, issue, report):
    assets = cat["assets"]
    config_name = assets["GameConfig.asset"]["bundle"]
    config_path = folder / config_name
    digest = catalog.sha(config_path)
    definitions, summary = profile.config(unity.payloads(config_path)["GameConfig"])
    report["config"] = dict(sha256=digest, **summary)
    if verified:
        if digest != profile.CONFIG:
            issue("CONFIG_CHANGED", file=config_name)
        if changes := profile.drift(summary):
            issue("SCHEMA_DRIFT", fields=changes)
    if "IconsAtlas.spriteatlasv2" not in assets:
        issue("ATLAS_UNRESOLVED")
    states = {k[:-6]: v["bundle"] for k, v in assets.items() if k.startswith("CountriesState_")}
    if not states or (verified and len(states) != 8):
        issue("SCENARIO_COUNT", found=len(states))
    for bundle in sorted(set(states.values())):
        origin_key, origin = legacy.identify(bundle, packages, configs)
        try:
            raw = unity.payloads(folder / bundle)
            report["state_sources"][bundle] = dict(sha256=catalog.sha(folder / bundle), mod=origin_key)
        except READ_ERRORS as exc:
            issue("STATES_UNREADABLE", file=bundle, reason=str(exc))
            continue
        old = {}
        if (backup / bundle).is_file():
            try:
                old = unity.payloads(backup / bundle)
            except READ_ERRORS as exc:
                issue("HISTORICAL_STATES_UNREADABLE", "warning", reason=str(exc))
        for name in sorted(k for k, v in states.items() if v == bundle):
            try:
                result = domain.compare(profile.state(raw[name]), definitions, origin)
                report["scenarios"][name] = result
                domain.diagnose(name, result, issue)
            except READ_ERRORS as exc:
                issue("SCENARIO_INVALID", scenario=name, reason=str(exc))
                continue
            if name in old:
                try:
                    historical = profile.state(old[name])
                    result["historical"] = dict(countries=len(historical.countries),
                                                territories=len(historical.territories),
                                                **domain.references(historical, definitions))
                except READ_ERRORS as exc:
                    issue("HISTORICAL_STATE_INVALID", "warning", scenario=name, reason=str(exc))


def analyze(game, *, full=True, mods=None, planner=None):
    """Inspect one Steam installation. mods=None discovers direct legacy folders."""
    game = Path(game)
    report = dict(schema="attt.diagnostic/0.1", profile="unknown", steam={}, catalog={},
                  inventory={}, mods=[], scenarios={}, state_sources={}, findings=[],
                  reference="uncertified", mode="full" if full else "quick")
    scope = "installation"

    def issue(code, level="error", **evidence):
        report["findings"].append(dict(code=code, level=level, scope=scope, **evidence))

    try:
        path = game.parent.parent / "appmanifest_1662210.acf"
        steam = catalog.manifest(path.read_text(encoding="utf-8-sig"))
        unity.require(steam["installdir"].casefold() == game.name.casefold(), "dossier Steam incohérent")
        report["steam"] = steam
    except READ_ERRORS as exc:
        issue("STEAM_INVALID", reason=str(exc))
    folder, backup = game / catalog.REL, game / "Backup/originals" / catalog.REL
    try:
        cat = catalog.read(game / catalog.AA)
        report["catalog"] = cat
        verified = profile.known(report["steam"], cat)
        if verified:
            report["profile"] = "steam-23853469"
        else:
            issue("UNKNOWN_PROFILE", "warning")
        report["inventory"] = inventory.inspect(folder, cat["files"], backup, full, issue)
    except READ_ERRORS as exc:
        issue("CATALOG_OR_INVENTORY_INVALID", reason=str(exc))
    if report["inventory"]:
        scope = "joint_mod_plan"
        packages, configs = [], {}
        try:
            folders = (sorted(p.parent for p in (game / "Mods").glob("*/mod.json"))
                       if mods is None else [Path(p) for p in mods])
            unity.require(len({f.name.casefold() for f in folders}) == len(folders),
                          "noms de dossiers de mods ambigus")
            packages, configs = legacy.packages(folders, folder, cat["files"], issue, verified)
            report["mods"] = packages
        except READ_ERRORS as exc:
            issue("MOD_DISCOVERY_INVALID", reason=str(exc))
        scope = "installation"
        try:
            scenarios(folder, backup, cat, packages, configs, verified, issue, report)
        except READ_ERRORS as exc:
            issue("CONFIG_OR_ASSET_INVALID", reason=str(exc))
    if planner is not None:
        from .planner import preview
        scope = "planner"
        try:
            report["planner"] = preview(Path(planner), issue)
        except READ_ERRORS as exc:
            issue("PLANNER_INVALID", reason=str(exc))
    errors = sorted({f["code"] for f in report["findings"] if f["level"] == "error"})
    incomplete = any(f["code"] in {"UNKNOWN_PROFILE", "IDENTITY_UNVERIFIED", "CRC_DEFERRED"}
                     for f in report["findings"])
    report["plan"] = dict(status="blocked" if errors else "partial" if incomplete else "checked",
                          blockers=errors, partial=incomplete, operations=[], can_activate=False)
    return report
