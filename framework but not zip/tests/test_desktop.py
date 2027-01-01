import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from attt import public, maps, editor, launcher, nations
from attt.workspace import PROJECTS, LOCAL, LOGS, ROOT, HISTORY


class Contract(unittest.TestCase):
    def setUp(self):
        self.base, self.other = [public.read(ROOT/"examples"/x)[0] for x in ("base","dependent")]

    def test_examples(self):
        r = public.resolve([self.other,self.base])
        self.assertTrue(r["valid"])
        self.assertEqual(r["order"],["demo.geography","demo.colors"])
        self.assertEqual(len(r["fields"]),2)
        self.assertFalse(r["can_activate"])

    def test_dependency(self):
        self.assertFalse(public.resolve([self.other])["valid"])
        self.other["requires"]["demo.geography"] = ">2.0.0"
        self.assertFalse(public.resolve([self.base,self.other])["valid"])

    def test_cycle(self):
        self.base["requires"] = {"demo.colors":"1.0.0"}
        self.assertFalse(public.resolve([self.other,self.base])["valid"])

    def test_priority_and_optional(self):
        self.other.pop("requires")
        self.base["optional"] = {"demo.absent":"1.0.0"}
        self.assertEqual(public.resolve([self.base,self.other])["order"][0],"demo.colors")

    def test_conflict_override(self):
        self.other["operations"][0]["field"] = "name"
        self.assertFalse(public.resolve([self.other,self.base])["valid"])
        self.other["overrides"] = ["demo.geography"]
        self.assertTrue(public.resolve([self.other,self.base])["valid"])
        self.other["conflicts"] = ["demo.geography"]
        self.assertFalse(public.resolve([self.other,self.base])["valid"])

    def test_invalid_packages(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            for updates in (dict(api=">=2.0.0"),dict(id="bad"),dict(resources={"../x.json":""}),
                            dict(capabilities=["game.inject"]),dict(resources={"data.json":"abc"}),
                            dict(resources={"exec.exe":"123"})):
                (root/"attt.json").write_bytes(public.encode(dict(self.base,**updates)))
                (root/"data.json").write_bytes(b"{}")
                with self.subTest(updates=updates),self.assertRaises(ValueError):
                    public.read(root)

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            public.decode(b'{"id":"a","id":"b"}')

    def test_create_and_delete_country_with_last_city(self):
        p = maps.imported(dict(countries=[],cities=[]))
        editor.edit(p,"countries","AAA",dict(name="Test",display_color="#334455"))
        editor.edit(p,"cities","V1",dict(country_id="AAA",name="A",x=-1.25,y=5.1,type="port"))
        self.assertTrue(maps.validate(p))
        self.assertEqual(p["countries"][0]["capital_city_id"],"V1")
        editor.delete(p,"cities","V1")
        editor.delete(p,"countries","AAA")
        self.assertEqual((p["countries"],p["cities"]),([],[]))

    def test_layer_commits_only_once(self):
        base = maps.imported(dict(countries=[],cities=[]))
        layer = maps.imported(dict(countries=[dict(id="N",name="Nation",display_color="#123456",capital_city_id="A")],
                                   cities=[dict(id="A",name="Site",country_id="N",x=5.1,y=4.5,type="capital")]))
        editor.overlay(base,layer)
        first = copy.deepcopy(base)
        editor.overlay(base,layer)
        self.assertEqual(first,base)
        layer["cities"][0]["x"]=0
        with self.assertRaises(ValueError):
            editor.overlay(base,layer)

    def test_three_way(self):
        old = [dict(Id=1,x=2)]
        mod = [dict(Id=1,x=3)]
        current = [dict(Id=1,x=2,DecalSlots=[1])]
        rows,_,errors = nations.three_way(old,mod,current,"sample")
        self.assertFalse(errors)
        self.assertEqual(rows,[dict(Id=1,x=3,DecalSlots=[1])])
        current[0]["x"] = 4
        self.assertTrue(nations.three_way(old,mod,current,"sample")[2])

    def test_bom_python_v1_pixels(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path = Path(folder)/"old.json"
            path.write_bytes(b"\xef\xbb\xbf"+public.encode(dict(schema_version=1,
                 countries=[dict(id="N",name="Nord",capital_city_id="A",display_color="#abc")],
                 cities=[dict(id="A",country_id="N",name="Alpha",x=-2.75,y=1.5,type="capital")])))
            p = maps.load(path)
            maps.validate(p)
            self.assertEqual(p["coordinate_system"],"PIXELS")
            self.assertEqual(maps.project_xy(p,-2.75,1.5),(-2.75,1.5))


@unittest.skipUnless(HISTORY.is_file(),"Archives privées requises")
class RealMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(HISTORY) as archive:
            cls.old = public.decode(archive.read(maps.DATA+"projects/Extended_nation_mod.json"))
        cls.p = maps.load(maps.bootstrap())

    def test_original_fields(self):
        for k in self.old:
            self.assertEqual(self.p[k],self.old[k],k)
        self.assertEqual(len(self.p["images"]),21)
        self.assertEqual(len(self.p["countries"]),49)
        self.assertEqual(len(self.p["cities"]),697)
        self.assertEqual(sum(any(x[k]!=int(x[k]) for k in "xy") for x in self.p["cities"]),687)
        self.assertEqual(self.p["suppressed_city_ids"],["T189_MONTENEGRO"])

    def test_projection(self):
        for c in self.p["cities"]:
            x,y = maps.project_xy(self.p,c["x"],c["y"])
            a,b = maps.project_xy(self.p,x,y,True)
            self.assertAlmostEqual(a,c["x"])
            self.assertAlmostEqual(b,c["y"])

    def test_real_v1_export(self):
        path = Path.home()/"Documents/New project 4/ATTT-Map-Editor/ATTTMapEditor_Data"
        p = maps.load(path/"projects/Extended_nation_mod.json")
        q = maps.load(path/"exports/Export_For_Codex/scenario_info.json")
        for doc in (p,q):
            self.assertEqual(len(doc["images"]),19)
            self.assertEqual(len(doc["cities"]),697)
            self.assertTrue(maps.validate(doc))
        self.assertEqual(p["images"],q["images"])

    def test_edit_save_open_and_export_twice(self):
        doc = editor.Document(copy.deepcopy(self.p))
        doc.apply(lambda p:p["cities"][0].update(name="TEST",x=-1.125))
        changed = copy.deepcopy(doc.p)
        doc.step()
        self.assertEqual(self.p,doc.p)
        doc.step(True)
        with tempfile.TemporaryDirectory(dir=PROJECTS) as tmp:
            path = Path(tmp)/"test.json"
            doc.write(path)
            p = maps.load(path)
            self.assertEqual(p,changed)
            export = maps.export(p,root=Path(tmp))
            check = maps.load(export/"attt.json")
            self.assertEqual(check["images"],p["images"])
            self.assertEqual(check["cities"],p["cities"])
            self.assertEqual(maps.package_files(check),maps.package_files(p))
            editor.overlay(p,check)
            editor.overlay(p,check)
            self.assertEqual(p,changed)
            with self.assertRaises(ValueError):
                maps.export(p,root=Path(tmp))
            (export/"flags/CUB.png").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                public.read(export)

    def test_ownership_capital_and_undo(self):
        doc = editor.Document(copy.deepcopy(self.p))
        cub = editor.find(doc.p,"countries","CUB")
        city = next(c for c in doc.p["cities"] if c["country_id"]=="CUB" and c["type"]!="capital")
        doc.apply(lambda p:editor.capital(p,editor.find(p,"countries","CUB"),city["id"]))
        self.assertTrue(maps.validate(doc.p))
        self.assertNotEqual(cub["capital_city_id"],city["id"])
        doc.step()
        self.assertEqual(doc.p,self.p)

    def test_no_external_write(self):
        with self.assertRaises(ValueError):
            editor.Document(self.p).write(ROOT/"not-a-project.json")

    def test_no_broken_reference(self):
        p = copy.deepcopy(self.p)
        p["cities"][0]["country_id"] = "missing"
        with self.assertRaises(ValueError):
            maps.validate(p)

    def test_historical_bindings(self):
        refs = nations.collect(self.p)
        self.assertEqual(refs["nested_records"],21)
        self.assertEqual(len(refs["external_owners"]),13)
        self.assertEqual(len(refs["city_refs"]),89)
        self.assertEqual(refs["owner_differences"][0]["city"],"C001_USA_101")

    def test_derived_reports(self):
        atlas = public.decode((LOGS/"atlas-ab.json").read_bytes())
        self.assertEqual(sorted(len(v["missing_before"]) for v in atlas.values()),[0,0,2,2,6,21])
        self.assertTrue(all(not v["missing_after"] and v["object_payloads_identical"] and
                            v["resources_equal"] and v["visual_result"] is None for v in atlas.values()))
        r = public.decode((LOGS/"extended-nations.json").read_bytes())
        self.assertEqual(len(r["identity_collisions"]),16)
        self.assertEqual(r["projection"]["decal_slots"],249)
        self.assertEqual(r["projection"]["decals"],19)
        self.assertTrue(all(not any(v.values()) for v in r["scenario_references_if_reassigned"].values()))


@unittest.skipUnless(os.environ.get("ATTT_GUI"),"Activer ATTT_GUI pour tester les vues")
class Desktop(unittest.TestCase):
    def test_real_window_document(self):
        from attt.planner_ui import Planner,root
        w = root("ATTT • test de copie",1366,800)
        self.addCleanup(w.destroy)
        app = Planner(w)
        w.update()
        app.canvas.paint()
        self.assertEqual(len(app.canvas.points),697)
        app.select("cities","TERR_644")
        app.fields["name"].set("Test Téhéran")
        app.fields["x"].set("607,125")
        app.commit()
        self.assertEqual(app.cities["TERR_644"]["x"],607.125)
        app.step(False)
        self.assertEqual(app.cities["TERR_644"]["x"],606.5)
        app.step(True)
        with tempfile.TemporaryDirectory(dir=PROJECTS) as tmp:
            path = Path(tmp)/"copie.json"
            with patch("attt.planner_ui.filedialog.asksaveasfilename",return_value=str(path)):
                app.write_as()
            app.replace(maps.load(path),path)
            self.assertEqual(app.cities["TERR_644"]["name"],"Test Téhéran")
            self.assertEqual((len(app.countries),len(app.cities)),(49,697))
            app.check()
            app.leave()

    def test_loader(self):
        from attt.loader_ui import Loader,root
        w = root("ATTT • test de détection",1220,760)
        self.addCleanup(w.destroy)
        ui = Loader(w)
        def done():
            if ui.future is None:
                w.quit()
            else:
                w.after(150,done)
        w.after(150,done)
        w.after(25000,w.quit)
        w.mainloop()
        self.assertTrue(ui.game)
        self.assertTrue(ui.report)
        self.assertEqual(ui.report["inventory"]["expected"],83)
        self.assertGreaterEqual(len(ui.rows),3)
        self.assertEqual(ui.launch_btn["state"],"normal")
