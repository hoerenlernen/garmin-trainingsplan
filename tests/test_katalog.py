"""Katalog, Namen, Muskeln (katalog.py) und --suche über Namen. Offline:  python3 -m unittest discover -s tests -v"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AUSZUG = REPO / "beispiel" / "katalog_auszug"
os.environ["GARMIN_PLAN_BEISPIEL"] = "1"
sys.path.insert(0, str(REPO))
import katalog  # noqa: E402


class Properties(unittest.TestCase):
    def test_format(self):
        text = ("# Kommentar\n! auch Kommentar\n\n"
                "SQUAT_GOBLET_SQUAT=Goblet-Kniebeuge\n"
                "BANDED_EXERCISES_AB_TWIST = Bauch-Twist mit Band\n"
                "ESC_UMLAUT=R\\u00fccken\n"
                "LANG_ZEILE=erster Teil \\\n    zweiter Teil\n"
                "DOPPELPUNKT:wert\n")
        p = katalog.lies_properties(text.encode("latin-1"))
        self.assertEqual(p["SQUAT_GOBLET_SQUAT"], "Goblet-Kniebeuge")
        self.assertEqual(p["BANDED_EXERCISES_AB_TWIST"], "Bauch-Twist mit Band")
        self.assertEqual(p["ESC_UMLAUT"], "Rücken")
        self.assertEqual(p["LANG_ZEILE"], "erster Teil zweiter Teil")
        self.assertEqual(p["DOPPELPUNKT"], "wert")
        self.assertEqual(katalog.lies_properties("A=Rücken".encode("utf-8"))["A"], "Rücken")   # Garmin liefert UTF-8
        self.assertEqual(katalog.lies_properties("A=R\xfccken".encode("latin-1"))["A"], "Rücken")

    def test_kategorie_mit_unterstrich_nie_getrennt(self):
        props = {"BANDED_EXERCISES_AB_TWIST": "Bauch-Twist", "BANDED_AB_TWIST": "falsch", "category_type_X": "Kategorie"}
        n = katalog.uebersetzungen(props, [("BANDED_EXERCISES", "AB_TWIST"), ("SQUAT", "FEHLT")])
        self.assertEqual(n, {("BANDED_EXERCISES", "AB_TWIST"): "Bauch-Twist"})

    def test_normiere(self):
        self.assertEqual(katalog.normiere("Straße-Übung_KNIE"), "strasse uebung knie")


class IndexAufloesen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = katalog.Index(AUSZUG, REPO / "beispiel" / "uebungen.json")

    def test_auszug_mit_namen_und_muskeln(self):
        self.assertTrue(self.idx.mit_namen)
        e = self.idx.get("SQUAT/AIR_SQUAT")
        self.assertTrue(e.de)
        self.assertIn("QUADS", e.muskeln["primaer"])

    def test_reihenfolge(self):
        e = self.idx.get("SQUAT/AIR_SQUAT")
        self.assertIs(self.idx.aufloesen("[SQUAT/AIR_SQUAT]")[0], e)          # 1. Schlüssel
        self.assertIs(self.idx.aufloesen(e.de)[0], e)                          # 2. genauer Name
        self.assertIs(self.idx.aufloesen(e.de.upper())[0], e)                  #    normiert
        self.assertIs(self.idx.aufloesen("Pistol")[0], self.idx.get("SQUAT/PISTOL_SQUAT"))   # 3. eindeutiges Teilwort
        weg, kand = self.idx.aufloesen("Push")                                 # 4. mehrdeutig
        self.assertIsNone(weg)
        self.assertGreater(len(kand), 1)
        self.assertEqual(self.idx.aufloesen("xyzzy"), (None, []))

    def test_gleicher_name_fuer_zwei_schluessel_ist_mehrdeutig(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "Exercises.json").write_text(json.dumps({"categories": {
                "A": {"exercises": {"X": {}}}, "B": {"exercises": {"Y": {}}}}}))
            (t / "exercise_types_de.properties").write_text("A_X=Gleich\nB_Y=Gleich\n", encoding="utf-8")
            idx = katalog.Index(t, t / "keine.json")
            e, kand = idx.aufloesen("gleich")
            self.assertIsNone(e)
            self.assertEqual({k.schluessel for k in kand}, {"A/X", "B/Y"})

    def test_gleicher_schluessel_in_kraft_und_yoga(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for datei in ("Exercises.json", "Yoga.json"):
                (t / datei).write_text(json.dumps({"categories": {"PLANK": {"exercises": {"PLANK": {}}}}}))
            (t / "exercise_types_de.properties").write_text("PLANK_PLANK=Unterarmstütz\n", encoding="utf-8")
            idx = katalog.Index(t, t / "keine.json")
            self.assertEqual(len(idx), 2)
            self.assertEqual(idx.aufloesen("Unterarmstütz", "Exercises")[0].katalog, "Exercises")
            self.assertEqual(idx.aufloesen("Unterarmstütz", "Yoga")[0].katalog, "Yoga")

    def test_ohne_namensdateien(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "Exercises.json").write_text(json.dumps({"categories": {"SQUAT": {"exercises": {"GOBLET_SQUAT": {}}}}}))
            idx = katalog.Index(t, t / "keine.json")
            self.assertFalse(idx.mit_namen)
            self.assertEqual(idx.aufloesen("goblet squat")[0].schluessel, "SQUAT/GOBLET_SQUAT")


class SucheUeberNamen(unittest.TestCase):
    def test_suche_deutsch(self):
        with tempfile.TemporaryDirectory() as t:
            env = {**os.environ, "GARMIN_PLAN_BEISPIEL": "1", "TMPDIR": t}
            env.pop("GARMIN_PLAN_EINSTELLUNGEN", None)
            de = katalog.Index(AUSZUG).get("SQUAT/AIR_SQUAT").de
            r = subprocess.run([sys.executable, "garmin_upload.py", "--suche", de.split()[0]], cwd=REPO, env=env,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("SQUAT/AIR_SQUAT", r.stdout)


if __name__ == "__main__":
    unittest.main()
