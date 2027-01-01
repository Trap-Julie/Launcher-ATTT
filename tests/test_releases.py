"""Regression tests. All drafts, snapshots and preferences are temporary."""
import ast
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from attt import editor, i18n, maps, play, preview, public, releases, runtime_data
from attt.workspace import LOCAL


class Language(unittest.TestCase):
    def test_persistence(self):
        with tempfile.TemporaryDirectory(dir=LOCAL) as d:
            f = Path(d)/"lang.json"
            self.assertEqual(i18n.read_language(f),"fr")
            i18n.set_language("en",f)
            self.assertEqual(i18n.read_language(f),"en")
            with self.assertRaises(ValueError):
                i18n.set_language("bad",f)
            i18n.set_language("fr",f)
            self.assertEqual(i18n.read_language(f),"fr")

    def test_catalog(self):
        directory = Path(i18n.__file__).parent
        catalog = public.decode((directory/"en.json").read_bytes())
        for file in ("ui.py","loader_ui.py","planner_ui.py"):
            code = ast.parse((directory/file).read_bytes())
            for node in ast.walk(code):
                if isinstance(node,ast.Call) and getattr(node.func,"id","")=="t_":
                    self.assertTrue(catalog[ast.literal_eval(node.args[0])])
        with patch.object(i18n,"LANG","en"):
            self.assertEqual(i18n.diagnostic("Nom manquant pour X"),"Missing name for X")
            self.assertEqual(i18n.diagnostic("a.b demande c.d >=1.0.0"),"a.b requires c.d >=1.0.0")
            self.assertEqual(i18n.t_("Enregistrer et mettre à jour le mod"),"Save and update mod")

    def test_game_language_is_independent(self):
        cfg = {"Country":[dict(Id=65,Name="Montenegro",EraSettings=[dict(HistoryDescLocaleId="history")],
                               CapitalTerritory=dict(DisplayName="Cetinje"))],
               "Territory":[dict(Id=710,Name="La Havana",NameLocaleId="city",PlaceOfInterest=[])]}
        flags = {"MONTENEGRO_1914":dict(id=65,icon="sprite_icon_ext_mne")}
        with patch.object(i18n,"LANG","fr"):
            en,fr = [runtime_data.translations(cfg,flags,{"unit":1},lang) for lang in ("en","fr")]
        self.assertEqual(en.keys(),fr.keys())
        self.assertEqual((en["country_ext_mne_name"],fr["country_ext_mne_name"]),("Montenegro","Monténégro"))
        self.assertEqual((en["city"],fr["city"]),("Havana","La Havane"))
        self.assertEqual(en["unit"],"{0} {1} Dragoons")
        self.assertEqual(len(set(runtime_data.TAGS)),21)
        for group in runtime_data.ADJECTIVES.values():
            self.assertEqual(len(group.split()),21)


@unittest.skipUnless(preview.SEED.is_file(),"Local Extended Nations fixture required")
class Releases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=LOCAL)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.seed = maps.load(preview.SEED)

    def test_publish_restore_isolation(self):
        def profile(folder):
            return play.product_for(public.read(folder)[0])
        first = releases.publish(self.seed,self.root)
        digest = public.digest((first/"map.json").read_bytes())
        other = releases.snapshot(first,releases.EXTENDED,self.root)
        editor.find(other,"countries","IRAN_1914")["name"]="Iran ATTT"
        second = releases.publish(other,self.root)
        self.assertEqual(releases.check_game(second),"")
        self.assertNotEqual(profile(first),profile(second))
        self.assertEqual(len(profile(second)),len(play.PRODUCT))
        restored = releases.publish(releases.snapshot(first,releases.EXTENDED,self.root),self.root)
        self.assertEqual(profile(first),profile(restored))
        self.assertEqual(profile(first),play.PRODUCT)
        self.assertEqual([p for v,p in releases.history(releases.EXTENDED,self.root)],[restored,second,first])
        self.assertEqual(digest,public.digest((first/"map.json").read_bytes()))
        self.assertEqual(digest,public.digest((restored/"map.json").read_bytes()))
        self.assertEqual(len(releases.signature(self.root)),3)

    def test_invalid_export_not_published(self):
        self.seed["cities"].append(self.seed["cities"][0])
        with self.assertRaises(ValueError):
            releases.publish(self.seed,self.root)
        self.assertFalse(releases.signature(self.root))

    def test_planner_only_still_preserved(self):
        self.seed["countries"][0]["display_color"]="#abc123"
        folder = releases.publish(self.seed,self.root)
        self.assertIn("display_color",releases.check_game(folder))
        self.assertEqual(releases.snapshot(folder,releases.EXTENDED,self.root),self.seed)

    def test_derived_capital_fields(self):
        p = maps.load(preview.SEED)
        editor.capital(p,editor.find(p,"countries","IRAN_1914"),"TERR_645")
        changes,blocked = preview.diff(self.seed,p)
        self.assertEqual(blocked,[])
        self.assertEqual([op["field"] for op in changes],["capital_city_id"])
        p["era"]="Era1"
        self.assertIn("Era1",releases.check_game(releases.publish(p,self.root)))

    def test_other_namespace_and_staging(self):
        self.seed["namespace"]="test.independent"
        folder = releases.publish(self.seed,self.root)
        self.assertEqual(folder.name,"test.independent-0.1.0")
        self.assertTrue(releases.check_game(folder))
        with self.assertRaises(ValueError):
            releases.snapshot(folder,releases.EXTENDED,self.root)
        folder.rename(self.root/".staging-hidden")
        self.assertEqual(releases.signature(self.root),())
        self.assertFalse(releases.history("test.independent",self.root))

    def test_tampering(self):
        folder = releases.publish(self.seed,self.root)
        (folder/"map.json").write_bytes(b"{}")
        self.assertIn("SHA-256",releases.check_game(folder))
        with self.assertRaises(ValueError):
            releases.snapshot(folder,releases.EXTENDED,self.root)

    @unittest.skipUnless(os.environ.get("ATTT_GUI"),"Tk desktop required")
    def test_planner_history_on_copy(self):
        from attt import planner_ui as ui
        w = ui.root("ATTT • test",1350,900)
        w.withdraw()
        self.addCleanup(w.destroy)
        errors = []
        w.report_callback_exception = lambda t,v,tb: errors.append(v)
        a = ui.Planner(w)
        a.replace(self.seed)
        draft = self.root/"draft.json"
        a.doc.path = draft
        original = releases.publish(self.seed,self.root)
        publish = releases.publish
        history = releases.history
        snapshot = releases.snapshot
        with patch.object(editor,"PROJECTS",self.root), patch.object(ui,"PROJECTS",self.root), \
                patch.object(releases,"publish",lambda p: publish(p,self.root)), \
                patch.object(releases,"history",lambda ns,root=self.root: history(ns,root)), \
                patch.object(releases,"snapshot",lambda path,ns: snapshot(path,ns,self.root)), \
                patch.object(ui.messagebox,"showwarning",side_effect=AssertionError):
            a.select("countries","IRAN_1914")
            a.fields["name"].set("Iran ATTT")
            self.assertTrue(a.write())
            self.assertEqual(len(releases.signature(self.root)),1)
            release = Path(a.publish_btn.invoke())
            self.assertFalse(errors)
            self.assertEqual(maps.load(draft),maps.load(release/"attt.json"))
            a.history()
            dialog = next(c for c in w.winfo_children() if isinstance(c,ui.tk.Toplevel))
            table = next(c for host in dialog.winfo_children() for c in host.winfo_children()
                         if isinstance(c,ui.ttk.Treeview))
            table.selection_set("1")
            next(c for c in dialog.winfo_children() if isinstance(c,ui.tk.Button)).invoke()
            self.assertIsNone(a.doc.path)
            self.assertEqual(a.doc.p,maps.load(original/"attt.json"))
            restored = Path(a.publish_btn.invoke())
            self.assertFalse(errors)
            self.assertTrue(a.leave())
            self.assertFalse(errors)
            self.assertEqual((restored/"map.json").read_bytes(),(original/"map.json").read_bytes())
            self.assertEqual(len(releases.signature(self.root)),3)
            self.assertEqual(editor.find(maps.load(draft),"countries","IRAN_1914")["name"],"Iran ATTT")
