"""Historical expectations, runnable on reports or directly on this installation."""
import json
import os
from pathlib import Path
import unittest
from attt.api import analyze

REPORTS = Path(__file__).resolve().parents[1] / "reports"


class Expectations:
    def test_build_and_catalog(self):
        r = self.report
        self.assertEqual(r["profile"], "steam-23853469")
        self.assertEqual(r["catalog"]["entries"], 8516)
        self.assertEqual((r["inventory"]["expected"], r["inventory"]["physical"]), (83, 84))
        self.assertEqual(r["inventory"]["missing"], [])
        self.assertEqual(len(r["inventory"]["outside"]), 1)
        self.assertIn("fe27a144", r["inventory"]["outside"][0])
        self.assertEqual([x.split("_")[0] for x in r["inventory"]["size_mismatches"]],
                         ["atlases", "predefinedstates"])
        assets = r["catalog"]["assets"]
        self.assertIn("19d85bc6", assets["GameConfig.asset"]["bundle"])
        self.assertEqual(assets["IconsAtlas.spriteatlasv2"]["entries"], [4693, 4694])

    def test_crc_distinguishes_backup(self):
        files = self.report["catalog"]["files"]
        enabled = [row for row in files.values() if row["crc"]]
        self.assertEqual(len(enabled), 13)
        self.assertEqual(sum(r["crc_status"] == "ok" for r in enabled),
                         13 if self.report["mode"] == "full" else 12)
        old = [r for r in enabled if "historical" in r]
        self.assertEqual(len(old), 8)
        self.assertTrue(all(r["historical"]["crc"] != r["crc"] for r in old))
        self.assertEqual(self.report["reference"], "uncertified")

    def test_all_scenarios(self):
        states = self.report["scenarios"]
        self.assertEqual(set(states), {f"CountriesState_Era{2 if i<5 else 3}_{i}" for i in range(1, 9)})
        for name, row in states.items():
            with self.subTest(scenario=name):
                self.assertEqual((row["countries"], row["territories"]), (62, 703))
                self.assertEqual(row["missing_countries"], [6, 11, 64])
                self.assertEqual(len(set(row["missing_territories"])), 88)
                self.assertFalse(any(row["origin_references"].values()))
                self.assertEqual([x["id"] for x in row["identity_changes"]], list(range(34, 50)))
                self.assertEqual(row["identity_changes"][5],
                                 dict(id=39, origin="Cuba", selected="Gambia", capital=665))
                self.assertEqual(row["historical"], dict(countries=57, territories=615,
                                                        missing_countries=[], missing_territories=[]))

    def test_mod_compatibility(self):
        r = self.report
        self.assertEqual(r["config"]["decal_slots"], 249)
        self.assertEqual(r["config"]["decals"], 19)
        self.assertEqual([m["version"] for m in r["mods"]], ["1.1", "1.2"])
        self.assertTrue(all(m["config"]["decal_slots"] == 0 for m in r["mods"]))
        codes = [f["code"] for f in r["findings"]]
        self.assertEqual(codes.count("MOD_TARGET_CONFLICT"), 1)
        self.assertEqual(codes.count("MOD_TARGET_OBSOLETE"), 3)
        self.assertEqual(codes.count("MOD_SCHEMA_DRIFT"), 2)
        self.assertEqual(set(r["plan"]["blockers"]),
                         {"SIZE_MISMATCH", "MOD_TARGET_CONFLICT", "MOD_TARGET_OBSOLETE",
                          "MOD_SCHEMA_DRIFT", "MISSING_COUNTRIES", "MISSING_TERRITORIES",
                          "IDENTITY_CHANGES"})
        self.assertEqual(r["plan"]["status"], "blocked")
        self.assertFalse(r["plan"]["can_activate"])
        self.assertEqual(r["plan"]["operations"], [])


class ArchivedReport(Expectations, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((REPORTS/"diagnostic.json").read_bytes())

    def test_complete_run(self):
        self.assertEqual(self.report["mode"], "full")
        self.assertFalse(self.report["plan"]["partial"])

    def test_planner_provenance(self):
        p = self.report["planner"]
        archives = json.loads((REPORTS/"provenance.json").read_bytes())
        self.assertEqual(p["countries"], dict(total=49, additions=19, external=2))
        self.assertEqual(p["cities"], dict(total=697, additions=76, external=13))
        self.assertEqual(p["suppressed"], ["T189_MONTENEGRO"])
        self.assertEqual(len(p["flag_hashes"]), 19)
        self.assertEqual({k+".png": v for k, v in p["flag_hashes"].items()},
                         archives["matching_sha256"]["flags"])
        self.assertEqual({r["version"] for r in archives["packages"].values()}, {"1.0", "1.1", "1.2"})


@unittest.skipUnless(os.environ.get("ATTT_GAME"), "ATTT_GAME absent")
class LocalInstallation(Expectations, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = analyze(os.environ["ATTT_GAME"], full=os.environ.get("ATTT_FULL") == "1",
                             planner=os.environ.get("ATTT_PLANNER"))

    def test_reproducibility(self):
        original = json.loads((REPORTS/"diagnostic.json").read_bytes())
        for field in ("steam", "config", "scenarios", "mods", "state_sources"):
            self.assertEqual(self.report[field], original[field])
        if os.environ.get("ATTT_PLANNER"):
            self.assertEqual(self.report["planner"], original["planner"])
        if self.report["mode"] == "full" and os.environ.get("ATTT_PLANNER"):
            self.assertEqual(self.report, original)
