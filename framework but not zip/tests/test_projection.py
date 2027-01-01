import copy
import os
from pathlib import Path
import tempfile
import unittest
from attt import borders, catalog, editor, launcher, maps, public, rebase, unity, preview
from attt.workspace import PROJECTS, LOGS, PACKAGES

SEED = PACKAGES/"sab.extended-nations-0.1.0/attt.json"


class BorderTests(unittest.TestCase):
    def test_containment(self):
        points = [[-1.25,2],[0.65,-4],[7,2]]
        borders.validate(points)
        self.assertTrue(borders.contains(points,0,1))
        self.assertTrue(borders.contains(points,-1.25,2))
        self.assertFalse(borders.contains(points,10,10))

    def test_invalid_shapes(self):
        for shape in ([],[[0,0],[1,1],[2,2]],[[0,0],[1,0],[1,1],[1,0]],
                      [[0,0],[5,4],[0,3],[2,0]],[[1,2],[3,4],[1,float("nan")]]):
            with self.subTest(shape=shape),self.assertRaises(ValueError):
                borders.validate(shape)

    def test_transaction_guard(self):
        d = editor.Document({"cities":[dict(id="A",x=2,y=2)]})
        with self.assertRaises(ValueError):
            d.apply(lambda p:borders.set_boundary(p,"A",[[5,5],[5,6],[6,5]]))
        self.assertNotIn("boundary",d.p["cities"][0])
        self.assertFalse(d.undo)

    def test_log_is_not_menu_proof(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"unity.log"
            self.assertFalse(launcher.launch_observation(path)["unity"])
            path.write_text("Initialize engine version: 2022\nDirect3D:\nRenderer: GPU\nCurl error 6")
            status = launcher.launch_observation(path,0)
            self.assertTrue(status["graphics"])
            self.assertEqual(status["network_errors"],1)
            self.assertIsNone(status["menu_confirmed"])


@unittest.skipUnless(SEED.exists() and rebase.SCENARIOS.exists(),"Projection locale nécessaire")
class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = public.decode((LOGS/"projection-80.json").read_bytes())
        cls.project = maps.load(SEED)
        cls.meta = public.decode(rebase.SCENARIOS.read_bytes())
        cls.config,cls.states = [unity.payloads(rebase.LAB/row["name"]) for row in cls.report["artifacts"]]
        cls.config = cls.config["GameConfig"]["Collections"]
        cls.base = unity.payloads(next((launcher.STAGE/catalog.REL).glob("gameconfig*.bundle")))["GameConfig"]["Collections"]

    def test_fingerprints_and_quarantine(self):
        self.assertTrue(self.report["offline_only"])
        for row in self.report["artifacts"]:
            self.assertEqual(catalog.sha(rebase.LAB/row["name"]),row["sha256"])
            self.assertNotEqual(catalog.sha(launcher.STAGE/catalog.REL/row["name"]),row["sha256"])

    def test_native_preservation(self):
        for k,values in self.base.items():
            if k not in ("Country","Territory","CountriesSettings","CountryRelations"):
                self.assertEqual(self.config[k],values,k)
        countries = rebase.unique(self.config["Country"])
        self.assertEqual(len(countries),80)
        for rec in self.base["Country"]:
            self.assertEqual(countries[rec["Id"]]["Name"],rec["Name"])
            if 34<=rec["Id"]<=49:
                self.assertEqual(countries[rec["Id"]],rec)
        self.assertEqual(countries[39]["Name"],"Gambia")
        self.assertEqual(countries[70]["Name"],"Cuba")
        self.assertEqual(rebase.unique(self.config["Territory"])[37]["ClientCountry"]["Id"],39)

    def test_budgets_and_relations(self):
        for k in rebase.BUDGETS:
            rows = self.config["CountriesSettings"][0][k]["CountriesSettings"]
            ids = {x["Country"]["Id"] for x in rows}
            self.assertTrue(set(range(65,81))<=ids)
            self.assertTrue(set(range(34,50))<=ids)
        defs = rebase.unique(self.config["Country"])
        for r in self.config["CountryRelations"]:
            for f in ("CountryA","CountryB"):
                self.assertIn(r[f]["Id"],defs)
                if r[f]["Id"]>=65:
                    self.assertEqual(r[f]["DisplayName"],defs[r[f]["Id"]]["Name"])

    def test_states(self):
        self.assertEqual(len(self.states),8)
        for name,state in self.states.items():
            ids,checks = rebase.state_check(state,self.config)
            self.assertEqual((checks["countries"],checks["territories"],len(ids)),(78,703,697))
            self.assertEqual(ids[665],70)
            self.assertEqual(ids[670],1)
            rows = rebase.unique(state["Countries"]["Countries"],"ConfigId")
            self.assertEqual(rows[6]["CapitalConfigId"],189)
            self.assertEqual(rows[29]["CapitalConfigId"],-1)
            self.assertEqual(rows[39]["TerritoriesConfigIds"],[])
            self.assertEqual(checks["diplomacy_checked"],self.report["scenarios"][name]["diplomacy_checked"])

    def test_view_connectivity(self):
        cities = {c["id"] for c in self.project["cities"]}
        self.assertEqual(set(self.meta["neighbours"]),cities)
        self.assertEqual(sum(map(len,self.meta["neighbours"].values())),1785)
        for links in self.meta["neighbours"].values():
            self.assertTrue(set(links)<=cities)
        self.assertEqual(len(self.meta["views"]),8)
        self.assertEqual(self.report["unmarked"],[18,19,20,21,22,23])
        for record in self.meta["views"].values():
            self.assertEqual(record["owners"].keys(),cities)
            for country,capital in record["capitals"].items():
                self.assertEqual(record["owners"][capital],country)

    def test_contour_round_trip(self):
        d = editor.Document(copy.deepcopy(self.project))
        shape = [[600.125,-95],[614,-95],[614,-82.25],[600,-82]]
        d.apply(lambda p:borders.set_boundary(p,"TERR_644",shape))
        with tempfile.TemporaryDirectory(dir=PROJECTS) as tmp:
            d.write(Path(tmp)/"test.json")
            restored = maps.load(d.path)
            self.assertEqual(restored,d.p)
            folder = maps.export(restored,root=Path(tmp))
            reread = maps.load(folder/"attt.json")
            self.assertEqual(editor.find(reread,"cities","TERR_644")["boundary"],shape)
            self.assertEqual(maps.package_files(reread),maps.package_files(restored))
        d.step()
        self.assertEqual(d.p,self.project)
        d.step(True)
        self.assertEqual(editor.find(d.p,"cities","TERR_644")["boundary"],shape)

    def test_preview_through_bundles(self):
        project = copy.deepcopy(self.project)
        project["era"]="Era2"
        editor.find(project,"cities","TERR_644").update(x=607.125,y=-90.25,name="Test Téhéran")
        editor.find(project,"cities","C001_USA_101")["country_id"]="C002_USA"
        editor.capital(project,editor.find(project,"countries","CUB"),"C001_CUBA_02")
        editor.find(project,"countries","CUB")["display_color"]="#ffaa66"
        with tempfile.TemporaryDirectory(dir=PACKAGES) as folder:
            path = maps.export(project,version="0.9.9",root=Path(folder))
            result = preview.simulate(path)
            self.assertIn("countries.display_color",result["planner_only"])
            self.assertEqual(len(result["scenarios"]),4)
            self.assertFalse(result["can_activate"])
            config,states = [unity.payloads(rebase.LOCAL/result["directory"]/o["name"]) for o in result["outputs"]]
            cfg = config["GameConfig"]["Collections"]
            site = rebase.unique(cfg["Territory"])[644]
            self.assertEqual((site["X"],site["Y"],site["Name"]),(607.125,-90.25,"Test Téhéran"))
            self.assertEqual(rebase.unique(cfg["Country"])[70]["CapitalTerritory"]["Id"],666)
            for name,state in states.items():
                owners,_ = rebase.state_check(state,cfg)
                self.assertEqual(owners[670],2 if "Era2" in name else 1)
                rows = rebase.unique(state["Countries"]["Countries"],"ConfigId")
                self.assertEqual(rows[70]["CapitalConfigId"],666 if "Era2" in name else 665)
        self.assertEqual(self.project,maps.load(SEED))

    def test_preview_rejects_unmapped_ids(self):
        p = copy.deepcopy(self.project)
        p["cities"].pop()
        with self.assertRaises(ValueError):
            preview.diff(self.project,p)

    @unittest.skipUnless(os.environ.get("ATTT_GUI"),"Activer ATTT_GUI")
    def test_planner_preview_and_drawing(self):
        from attt.planner_ui import Planner,root
        window = root("ATTT • contrôles de carte",1366,800)
        self.addCleanup(window.destroy)
        app = Planner(window)
        window.update()
        app.replace(copy.deepcopy(self.project))
        app.select("cities","TERR_644")
        window.update()
        app.links.set(True)
        self.assertEqual(app.key,"TERR_644")
        for label in app.chooser["values"][1:]:
            app.scenario.set(label)
            app.switch_view()
            app.canvas.paint()
            self.assertEqual(len(app.canvas.points),697)
            self.assertTrue(app.view)
        self.assertEqual(app.doc.p,self.project)
        app.begin_boundary()
        self.assertIsNone(app.view)
        for x,y in [(600,-95),(614,-95),(614,-82),(600,-82)]:
            app.vertex(x,y)
        app.canvas.paint()
        app.finish_boundary()
        app.canvas.paint()
        self.assertEqual(len(app.cities["TERR_644"]["boundary"]),4)
        app.erase_boundary()
        self.assertNotIn("boundary",app.cities["TERR_644"])
        app.step(False)
        self.assertIn("boundary",app.cities["TERR_644"])
        window.after_cancel(app.pending)
