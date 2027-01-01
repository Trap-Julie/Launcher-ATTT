import json
from pathlib import Path
import tempfile
import unittest
from attt import catalog, domain, profile, unity
from attt.api import analyze
from attt.catalog import AA, REL
from .fixtures import fixture, encode, definitions, STATE, STATES, ATLAS, CURRENT, OLD


class Offline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent, prefix="t")
        self.addCleanup(temp.cleanup)
        self.game = fixture(Path(temp.name))
        self.folder = self.game / REL

    def codes(self):
        return {f["code"] for f in analyze(self.game)["findings"]}

    def test_end_to_end_and_read_only(self):
        def fingerprint():
            return {p: (p.stat().st_mtime_ns, catalog.sha(p))
                    for p in self.game.parent.parent.rglob("*") if p.is_file()}
        before = fingerprint()
        r = analyze(self.game)
        self.assertEqual(before, fingerprint())
        self.assertEqual(r, analyze(self.game))
        self.assertEqual(r["steam"]["buildid"], "999")
        self.assertEqual(r["inventory"]["outside"], [OLD])
        self.assertEqual(r["inventory"]["crc_checked"], 3)
        self.assertEqual(r["catalog"]["assets"]["GameConfig.asset"]["bundle"], CURRENT)
        self.assertFalse(r["plan"]["can_activate"])
        self.assertEqual(r["plan"]["operations"], [])
        self.assertTrue(r["plan"]["partial"])
        self.assertEqual(r["plan"]["status"], "blocked")
        s = r["scenarios"][STATE]
        self.assertEqual(s["missing_countries"], [64])
        self.assertEqual(s["missing_territories"], [665])
        self.assertEqual(s["identity_changes"], [dict(id=39, selected="A", origin="B", capital=665)])
        self.assertFalse(any(s["origin_references"].values()))

    def test_unknown_profile(self):
        self.assertIn("UNKNOWN_PROFILE", self.codes())
        self.assertFalse(profile.known({"buildid": profile.BUILD},
                                       {"sha256": "wrong", "addressables": "1.25.0"}))

    def test_unmatched_state_does_not_infer_names(self):
        (self.game / "Mods/sample/files" / REL / STATES).write_bytes(b"other")
        self.assertIsNone(analyze(self.game)["scenarios"][STATE]["identity_changes"])

    def test_no_mod(self):
        r = analyze(self.game, mods=[])
        self.assertEqual(r["mods"], [])
        self.assertIsNone(r["scenarios"][STATE]["identity_changes"])

    def test_corrupted_crc_equal_size(self):
        path = self.folder / ATLAS
        path.write_bytes(path.read_bytes()[:-1]+b"X")
        self.assertIn("CRC_MISMATCH", self.codes())
        self.assertNotIn("SIZE_MISMATCH", self.codes())

    def test_truncated_bundle(self):
        (self.folder / CURRENT).write_bytes(b"UnityFS\0")
        self.assertTrue({"SIZE_MISMATCH", "BUNDLE_INVALID", "CONFIG_OR_ASSET_INVALID"} <= self.codes())

    def test_missing_bundle(self):
        (self.folder / STATES).unlink()
        self.assertTrue({"BUNDLE_MISSING", "STATES_UNREADABLE"} <= self.codes())

    def test_catalog_corrupt(self):
        path = self.game / AA / "catalog.json"
        data = json.loads(path.read_bytes())
        data["m_EntryDataString"] = "!!!!"
        path.write_bytes(encode(data))
        self.assertIn("CATALOG_OR_INVENTORY_INVALID", self.codes())

    def test_bad_manifest_still_inventories(self):
        (self.game.parent.parent / "appmanifest_1662210.acf").write_text("bad")
        r = analyze(self.game)
        self.assertIn("STEAM_INVALID", r["plan"]["blockers"])
        self.assertEqual(r["inventory"]["physical"], 4)


class Contracts(unittest.TestCase):
    def test_duplicate_and_invalid_ids(self):
        for ids in ([1, 1], [True], ["1"], [-1], []):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                profile.config(definitions({1: "A"}, ids))

    def test_zero_missing_is_not_proof_of_identity(self):
        state = domain.Scenario(frozenset({39}), frozenset({1}), {39: 1}, frozenset({1}))
        a, b = [domain.Definitions({39: n}, frozenset({1})) for n in ("A", "B")]
        self.assertFalse(any(domain.references(state, a).values()))
        self.assertEqual(len(domain.compare(state, a, b)["identity_changes"]), 1)
        self.assertEqual(domain.compare(state, a, a)["identity_changes"], [])

    def test_forbidden_catalog_paths(self):
        for leaf in ("../catalog.json", "D:/a.json", "x:y.json", r"..\a.json", "file.exe"):
            with self.subTest(leaf=leaf), self.assertRaises(ValueError):
                catalog.leaf(catalog.RUNTIME+leaf, catalog.RUNTIME, ".json")

    def test_lz4_overlapping_match(self):
        self.assertEqual(unity.decompress(b"\x22ab\x02\x00\x10!", 9, 3), b"abababab!")

    def test_reject_bad_blocks(self):
        for block, size, kind in [(b"\x00\x00\x00", 4, 2), (b"\xf0\x01", 16, 3),
                                  (b"a", 1, 1), (b"a", 2, 0)]:
            with self.subTest(block=block), self.assertRaises(ValueError):
                unity.decompress(block, size, kind)
