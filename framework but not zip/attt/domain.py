"""Pure domain checks. No file paths or dependency on Unity."""
from dataclasses import dataclass
from typing import Protocol


class Reporter(Protocol):
    def __call__(self, code: str, level: str = "error", **evidence) -> None: ...


@dataclass(frozen=True)
class Definitions:
    countries: dict[int, str]
    territories: frozenset[int]


@dataclass(frozen=True)
class Scenario:
    countries: frozenset[int]
    territories: frozenset[int]
    capitals: dict[int, int]
    ownership: frozenset[int]


def references(scenario: Scenario, definitions: Definitions):
    return dict(missing_countries=sorted(scenario.countries - definitions.countries.keys()),
                missing_territories=sorted(scenario.territories - definitions.territories))


def compare(scenario: Scenario, selected: Definitions, origin: Definitions | None):
    result = references(scenario, selected)
    capitals = set(scenario.capitals.values()) - {-1}
    result.update(countries=len(scenario.countries), territories=len(scenario.territories),
                  dangling_capitals=sorted(capitals - scenario.territories),
                  dangling_ownership=sorted(scenario.ownership - scenario.territories),
                  identity_changes=None)
    if origin is not None:
        result["origin_references"] = references(scenario, origin)
        common = scenario.countries & selected.countries.keys() & origin.countries.keys()
        result["identity_changes"] = [
            dict(id=i, selected=selected.countries[i], origin=origin.countries[i],
                 capital=scenario.capitals[i]) for i in sorted(common)
            if selected.countries[i] != origin.countries[i]]
    return result


def diagnose(name, result, issue: Reporter):
    for field in ("missing_countries", "missing_territories", "dangling_capitals",
                  "dangling_ownership", "identity_changes"):
        if result[field]:
            issue(field.upper(), scenario=name, count=len(result[field]))
    if result["identity_changes"] is None:
        issue("IDENTITY_UNVERIFIED", "warning", scenario=name)
    if any(result.get("origin_references", {}).values()):
        issue("ORIGIN_REFERENCES_INVALID", scenario=name)
