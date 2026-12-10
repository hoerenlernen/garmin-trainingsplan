"""
Offline-Tests mit dem Beispiel (kein Garmin-Konto, kein Netz):  python3 -m unittest discover -s tests -v
Alle Läufe im erzwungenen Beispielmodus (GARMIN_PLAN_BEISPIEL=1), geschrieben wird nur in ein Temp-Verzeichnis.
"""
import datetime, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BEISPIEL = REPO / "beispiel"


class Beispiel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.t = Path(cls.tmp.name)
        cls.env = {**os.environ, "GARMIN_PLAN_BEISPIEL": "1", "TMPDIR": str(cls.t), "GARMIN_TOKEN_DIR": str(cls.t / "kein-token")}
        cls.env.pop("GARMIN_PLAN_EINSTELLUNGEN", None)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def lauf(self, *args, ok=True):
        r = subprocess.run([sys.executable, *map(str, args)], cwd=REPO, env=self.env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=300)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def test_ics_zu_wochen_p1_ohne_meldungen(self):
        ziel = self.t / "p1"
        r = self.lauf("ics_zu_wochen.py", BEISPIEL / "phase1_beispiel.ics", "--ziel", ziel)
        self.assertIn("BEISPIELMODUS", r.stderr)
        self.assertNotIn("unbekannt", r.stdout)
        erzeugt = json.loads((ziel / "p1_w1.json").read_text())
        erwartet = json.loads((BEISPIEL / "plan_beispiel.json").read_text())
        for d in (erzeugt, erwartet):
            d.pop("_info", None), d.pop("_hinweis", None)
        self.assertEqual(erzeugt, erwartet, "plan_beispiel.json passt nicht mehr zur Beispiel-ICS")

    def test_ics_zu_wochen_p2_mit_bedingungen(self):
        ziel = self.t / "p2"
        r = self.lauf("ics_zu_wochen.py", BEISPIEL / "phase2_beispiel.ics", "--ziel", ziel, "--ohne-testwerte")
        self.assertNotIn("unbekannt", r.stdout)
        self.assertTrue((ziel / "p2_w2.json").exists())

    def test_testwerte_verschieben_pyramide(self):
        tw = self.t / "tw.json"
        tw.write_text(json.dumps({"2": {"TEST Klimmzug Maximum": 16}}))
        ohne, mit = self.t / "p2_ohne", self.t / "p2_mit"
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase2_beispiel.ics", "--ziel", ohne, "--ohne-testwerte")
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase2_beispiel.ics", "--ziel", mit, "--testwerte", tw)
        self.assertNotEqual((ohne / "p2_w1.json").read_text(), (mit / "p2_w1.json").read_text())

    def test_ohne_yin_cool_down(self):
        u = json.loads((BEISPIEL / "uebungen.json").read_text(encoding="utf-8"))
        del u["regel_workouts"]["Yin Cool Down"]
        datei = self.t / "uebungen_ohne_yin.json"
        datei.write_text(json.dumps(u, ensure_ascii=False), encoding="utf-8")
        ziel = self.t / "p1_ohne_yin"
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase1_beispiel.ics", "--ziel", ziel, "--uebungen", datei)
        ws = json.loads((ziel / "p1_w1.json").read_text(encoding="utf-8"))["workouts"]
        self.assertFalse([w for w in ws if "Yin Cool Down" in w["name"]])
        self.assertTrue(all("Yin Cool Down" not in w.get("description", "") for w in ws))

    def test_aufwaermen_als_eigenes_workout(self):
        u = json.loads((BEISPIEL / "uebungen.json").read_text(encoding="utf-8"))
        u["regel_workouts"]["Aufwärmen"] = {"description": "Vor dem Krafttraining."}
        datei = self.t / "uebungen_aufwaermen.json"
        datei.write_text(json.dumps(u, ensure_ascii=False), encoding="utf-8")
        ziel = self.t / "p1_aufwaermen"
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase1_beispiel.ics", "--ziel", ziel, "--uebungen", datei)
        plan = ziel / "p1_w1.json"
        ws = json.loads(plan.read_text(encoding="utf-8"))["workouts"]
        auf = [w for w in ws if w.get("nur_aufwaermen")]
        kraft = [w for w in ws if w.get("aufwaermen_extern")]
        self.assertEqual({w["warmup"] for w in auf}, {"oberkoerper", "unterkoerper"})
        self.assertTrue(kraft and all(w["description"].startswith("Vorher: Aufwärmen") for w in kraft))
        namen = [w["name"] for w in ws]
        self.assertTrue(all(namen.index(a["name"]) < namen.index(k["name"]) for a in auf for k in kraft),
                        "Aufwärmen steht nicht vor dem Kraft-Workout")
        tage = lambda w: set([w["date"]] if isinstance(w["date"], str) else w["date"])
        self.assertEqual(set().union(*map(tage, auf)), set().union(*map(tage, kraft)))
        # Upload: Aufwärm-Workout = Aufwärmblöcke ohne "im_training"; Kraft-Workout nur noch Aufwärmsätze
        self.lauf("garmin_upload.py", plan, "--trocken")
        out = {w["workoutName"]: w for w in json.loads(
            (self.t / "garmin-trainingsplan-beispiel" / "p1_w1.garmin.json").read_text(encoding="utf-8"))}
        warm = lambda w: [s.get("description", "") for s in w["workoutSegments"][0]["workoutSteps"]
                          if s["stepType"]["stepTypeKey"] == "warmup"]
        for a in auf:
            self.assertTrue(warm(out[a["name"] + " ·S"]))
        for k in kraft:
            self.assertTrue(all(d.startswith("Aufwärmsatz") for d in warm(out[k["name"] + " ·S"])))

    def test_oberkoerper_gleich_in_beiden_skripten(self):
        r = self.lauf("-c", "import ics_zu_wochen as k, garmin_upload as g; print(k.OBERKOERPER == g.OBERKOERPER)")
        self.assertEqual(r.stdout.strip(), "True")

    def test_tagebuch_ohne_datum(self):
        plaene = self.t / "ohne_datum"
        plaene.mkdir()
        (plaene / "p1_w1.json").write_text(json.dumps({"workouts": [{"name": "P1 X", "blocks": []}]}))
        r = self.lauf("tagebuch.py", "--phase", "1", "1", "--plaene", plaene, "--ziel", self.t / "tb_x", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("kein Workout mit Datum", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_upload_trocken(self):
        r = self.lauf("garmin_upload.py", BEISPIEL / "plan_beispiel.json", "--trocken")
        self.assertIn("Trockenlauf ok", r.stdout)
        out = json.loads((self.t / "garmin-trainingsplan-beispiel" / "plan_beispiel.garmin.json").read_text())
        self.assertTrue(all(w["workoutName"].endswith(" ·S") for w in out))
        self.assertTrue(any(s.get("targetType", {}).get("workoutTargetTypeKey") == "heart.rate.zone"
                            for w in out for s in w["workoutSegments"][0]["workoutSteps"]), "Puls-Ziel fehlt")

    def test_plan_ohne_datum(self):
        plan = self.t / "ohne_datum.json"
        plan.write_text(json.dumps({"workouts": [{"name": "Test ohne Datum", "blocks": [
            {"name": "Kniebeugen", "sets": 2, "reps": 10, "garmin": "SQUAT/AIR_SQUAT"}]}]}), encoding="utf-8")
        self.lauf("garmin_upload.py", plan, "--trocken")

    def test_beispiel_hinweis_in_erzeugten_plaenen(self):
        ziel = self.t / "p1_hinweis"
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase1_beispiel.ics", "--ziel", ziel)
        d = json.loads((ziel / "p1_w1.json").read_text(encoding="utf-8"))
        self.assertTrue(d.get("_hinweis", "").startswith("Beispiel"))
        r = self.lauf("garmin_upload.py", ziel / "p1_w1.json", "--trocken")
        self.assertIn("kein Trainingsplan für dich", r.stderr)

    def test_beispielmodus_verweigert_upload(self):
        r = self.lauf("garmin_upload.py", BEISPIEL / "plan_beispiel.json", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ohne --beispiel", r.stderr)

    def test_tagebuch_phase1_und_2(self):
        p1, p2, ziel = self.t / "tb_p1", self.t / "tb_p2", self.t / "tb"
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase1_beispiel.ics", "--ziel", p1)
        self.lauf("ics_zu_wochen.py", BEISPIEL / "phase2_beispiel.ics", "--ziel", p2, "--ohne-testwerte")
        self.lauf("tagebuch.py", "--phase", "1", "1", "2", "--plaene", p1, "--ziel", ziel)
        self.lauf("tagebuch.py", "--phase", "2", "1", "--plaene", p2, "--ziel", ziel)
        namen = sorted(p.name for p in ziel.glob("*.csv"))
        self.assertEqual(len(namen), 3, namen)
        w2 = next(ziel.glob("*phase1-woche2.csv")).read_text(encoding="utf-8-sig")
        self.assertIn("Standortbestimmung Klimmzug", w2)
        self.assertIn("Referenz Rad Ø Watt", w2)
        r = self.lauf("tagebuch.py", "--phase", "1", "1", "--plaene", p1, "--ziel", ziel)
        self.assertIn("nicht überschrieben", r.stdout)


class Einheiten(unittest.TestCase):
    """Reine Funktionen, im selben Prozess (Beispielmodus)."""
    @classmethod
    def setUpClass(cls):
        os.environ["GARMIN_PLAN_BEISPIEL"] = "1"
        sys.path.insert(0, str(REPO))

    def test_heute_override(self):
        import pfade
        os.environ["GARMIN_PLAN_HEUTE"] = "2030-02-03T09:30"
        try:
            self.assertEqual(pfade.heute(), datetime.date(2030, 2, 3))
            self.assertEqual(pfade.jetzt().hour, 9)
        finally:
            del os.environ["GARMIN_PLAN_HEUTE"]

    def test_stufe(self):
        import tagebuch
        e = {"stufen": [{"ab": None, "soll": "A"}, {"ab": "2030-01-13", "soll": "B"}], "soll_woche": {"4": "W4"}}
        self.assertEqual(tagebuch.stufe(e, datetime.date(2030, 1, 6), 1), "A")
        self.assertEqual(tagebuch.stufe(e, datetime.date(2030, 1, 13), 2), "B")
        self.assertEqual(tagebuch.stufe(e, datetime.date(2030, 1, 6), 4), "W4")

    def test_ordnen_haelt_handwerte(self):
        import tagebuch
        z = [["06.01.2030", "Sonntag", "Tagescheck", "Gewicht", "", "80,1", "kg", ""],
             ["06.01.2030", "Sonntag", "Training", "Ruhetag", "", "ja", "", ""]]
        o = tagebuch.ordnen([list(x) for x in z])
        self.assertEqual(o[0][3], "Ruhetag")
        self.assertEqual(o[1][2], "Automatisch")
        self.assertEqual(o[1][5], "80,1")

    def test_wochenregeln(self):
        import garmin_tageswerte as tw
        so = datetime.date(2030, 3, 3)
        daten = {}
        for i in range(35):
            d = so - datetime.timedelta(days=34 - i)
            daten[d.isoformat()] = {"ruhepuls": "50" if i < 28 else "58", "gewicht_kg": "80" if i < 28 else "79"}
        t = tw.wochentexte(so, daten, {})
        self.assertIn("Regel ausgelöst", t[tw.RUHEPULS_W][1])
        self.assertIn("Regel ausgelöst", t["Gewicht Veränderung zur Vorwoche"][1])


if __name__ == "__main__":
    unittest.main()
