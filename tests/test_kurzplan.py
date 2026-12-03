"""Kurzplan (kurzplan.py): Grammatik, Normalform, Prüfungen, Progression/Deload, Erzeugen. Offline:
python3 -m unittest discover -s tests -v"""
import datetime, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BEISPIEL = REPO / "beispiel"
os.environ["GARMIN_PLAN_BEISPIEL"] = "1"
sys.path.insert(0, str(REPO))
import kurzplan as k  # noqa: E402
import katalog  # noqa: E402

KOPF = "Tage: Mo,Mi,Fr | Wochen: 6 | Start: 2030-01-07 | Phase: 1\n"


def eine(zeile):
    fehler = []
    u = k.uebung_lesen(zeile, 1, fehler)
    return u, fehler


class Grammatik(unittest.TestCase):
    def test_dosis(self):
        fall = {
            "Kniebeuge 3x10": dict(sets=3, reps=10),
            "Kniebeuge 3 × 10": dict(sets=3, reps=10),
            "Liegestütz 3x8-12": dict(sets=3, reps=8, reps_bis=12),
            "Plank 3x45s": dict(sets=3, hold=45),
            "Plank 2x1:30": dict(sets=2, hold=90),
            "Plank 1x2min": dict(sets=1, hold=120),
            "Ausstieg 3xStoppuhr": dict(sets=3, lap=True),
            "Klimmzug 5-4-4-4-4": dict(sets=5, reps_liste=[5, 4, 4, 4, 4]),
            "90/90 Hip Switch: 2x6": dict(name="90/90 Hip Switch", sets=2, reps=6),
        }
        for zeile, erwartet in fall.items():
            u, f = eine(zeile)
            self.assertFalse(f, zeile)
            for a, v in erwartet.items():
                self.assertEqual(getattr(u, a), v, f"{zeile}: {a}")

    def test_zusaetze_und_notiz(self):
        u, f = eine('Split Squat [LUNGE/SPLIT_SQUAT] 3x8 @2x10kg P90 je Seite Seitenpause 20s Puls 110-125 vorab '
                    '"tief | langsam @ Boden" | +1,25kg/2 Wochen bis 15')
        self.assertFalse(f)
        self.assertEqual((u.name, u.garmin, u.hanteln, u.kg, u.rest, u.seiten, u.side_rest, u.puls, u.vorab),
                         ("Split Squat", "LUNGE/SPLIT_SQUAT", 2, 10, 90, True, 20, [110, 125], True))
        self.assertEqual(u.notiz, "tief | langsam @ Boden")
        self.assertEqual(u.progression, [k.Progression("kg", 1.25, 2, 15)])

    def test_pausen_und_last(self):
        self.assertEqual(eine("A 3x5 P2min")[0].rest, 120)
        self.assertEqual(eine("A 3x5 rest 90")[0].rest, 90)
        self.assertEqual(eine("A 3x5 @2,5kg")[0].kg, 2.5)
        self.assertEqual(eine("A 3x5 @2.5kg")[0].kg, 2.5)
        self.assertEqual(eine("A 3x5 @Weste+5kg")[0].last_text, "Weste+5kg")

    def test_englisch(self):
        kp = k.parse("Days: Mon,Wed | Weeks: 2 | Start: 2030-01-07 | Plan: 2\nDeload: W2 sets -1\n## A (Mon)\n"
                     "Warm-up: upper\nSquat 3x5 each side HR 100-120 before | +1 rep/week until 8\n"
                     "## B (Wed) [cycling]\nRide 1x20min\n")
        self.assertEqual((kp.sprache, kp.tage, kp.phase), ("en", [0, 2], 2))
        u = kp.workouts[0].uebungen[0]
        self.assertTrue(u.seiten and u.vorab)
        self.assertEqual(kp.workouts[0].warmup, "oberkoerper")
        self.assertEqual(kp.workouts[1].sport, "rad_indoor")
        self.assertEqual(kp.deloads, [k.Deload([2], saetze_minus=1)])


class Normalform(unittest.TestCase):
    NORMAL = (KOPF + "Deload: W4 -10%\n\n## Kraft A (Mo,Fr)\nAufwärmen: standard\nRampe: 1-2\n"
              "Goblet [SQUAT/GOBLET_SQUAT] 3x10 @16kg P90 | +2,5kg/Woche bis 24\n"
              'Split [LUNGE/SPLIT_SQUAT] 3x8 @2x10kg P2min je Seite Puls 110-125 "langsam" | +1 Wdh/2 Wochen\n'
              "Plank 3x45s P30 | +5s/Woche\n\n## Rad (Mi) [rad_indoor]\nAufwärmen: 10min Einfahren Puls 100-120\n"
              "Rad locker 1x30min\n")

    def test_normalform_bleibt(self):
        self.assertEqual(k.schreibe(k.parse(self.NORMAL)), self.NORMAL)

    def test_ohne_normalform(self):
        roh = ("tage: mo, fr | WOCHEN: 3 | start: 2030-01-07 | phase: 1\n## A (fr,mo)\n"
               "Goblet   3 × 10   @16.5kg   P 90 |+2.5kg / Woche\n")
        kp = k.parse(roh)
        self.assertEqual(k.parse(k.schreibe(kp)), kp)
        self.assertIn("@16,5kg P90 | +2,5kg/Woche", k.schreibe(kp))
        self.assertIn("## A (Mo,Fr)", k.schreibe(kp))


class Pruefungen(unittest.TestCase):
    def fehler(self, text):
        with self.assertRaises(k.KurzplanFehler) as c:
            k.parse(text)
        return "\n".join(c.exception.fehler)

    def test_fehler_mit_zeile(self):
        self.assertIn("kein Montag", self.fehler("Tage: Mo | Wochen: 1 | Start: 2030-01-08 | Phase: 1\n## A\nX 3x5\n"))
        self.assertIn("Zeile 3", self.fehler(KOPF + "## A (Mo,Mi,Fr)\nKniebeuge drei mal zehn\n"))
        self.assertIn("nicht in den Tagen", self.fehler(KOPF + "## A (Di)\nX 3x5\n"))
        self.assertIn("Deload W9", self.fehler(KOPF + "Deload: W9 -10%\n## A (Mo)\nX 3x5\n"))
        self.assertIn("doppelt", self.fehler(KOPF + "## A (Mo)\nX 3x5\n## A (Mi)\nY 3x5\n"))
        self.assertIn("Stoppuhr", self.fehler(KOPF + "## A (Mo)\nX 3xStoppuhr | +1 Wdh/Woche\n"))
        self.assertIn("ohne Gewicht", self.fehler(KOPF + "## A (Mo)\nX 3x5 | +2kg/Woche\n"))
        self.assertIn("Puls", self.fehler(KOPF + "## A (Mo)\nX 1x10min Puls 130-120\n"))
        self.assertIn("3 Tage", self.fehler(KOPF + "## A\nX 3x5\n## B\nY 3x5\n"))
        self.assertIn("Dosis", self.fehler(KOPF + "## A (Mo)\nX 3x5-4-4\n"))


class Review(unittest.TestCase):
    """Fälle aus der Prüfung 1.1.0."""
    def fehler(self, text):
        with self.assertRaises(k.KurzplanFehler) as c:
            k.parse(text)
        return "\n".join(c.exception.fehler)

    def test_zusaetze_vor_der_dosis(self):
        self.assertIn("hinter die Dosis", self.fehler(KOPF + "## A (Mo)\nKniebeuge @16kg 3x10\n"))
        self.assertIn("hinter die Dosis", self.fehler(KOPF + "## A (Mo)\nKniebeuge P90 3x10\n"))

    def test_wertebereiche(self):
        for zeile, text in [("X 0x10", "mindestens 1"), ("X 3x0", "mindestens 1"), ("X 3x5 P0", "Pause"),
                            ("X 3x5 @16kg | +2,5kg/Woche bis 10", "unter dem Startwert"),
                            ("X 3x5 | +1 Satz/0 Wochen", "größer 0"), ("X 3x5 @16", "Gewicht"), ("X 3x5 @-5kg", "Gewicht"),
                            ("X 3x5 | +1 Wdh/Woche bis 12 kg", "Einheit"), ("X 3x5 | +1 Wdh/Woche bis 12,5", "ganzzahlig")]:
            self.assertIn(text, self.fehler(KOPF + f"## A (Mo)\n{zeile}\n"), zeile)
        self.assertIn("zwischen 0 und 100", self.fehler(KOPF + "Deload: W2 -150%\n## A (Mo)\nX 3x5\n"))
        self.assertIn("mindestens 1", self.fehler("Tage: Mo | Wochen: 2 | Start: 2030-01-07 | Phase: 0\n## A\nX 3x5\n"))

    def test_schreibweisen(self):
        u, f = eine("X 3x5 @16 kg")
        self.assertEqual((u.kg, f), (16, []))
        u, f = eine("X 3x5 @2 x 10 kg")
        self.assertEqual((u.hanteln, u.kg, f), (2, 10, []))
        u, f = eine("X [squat/air_squat] 3x5")
        self.assertEqual(u.name, "X")                                      # Schlüssel in Kleinschreibung wird erkannt
        kp = k.parse(KOPF + "## A (Mo)\n#1 Übung 3x10\n# Kommentar\n")
        self.assertEqual(kp.workouts[0].uebungen[0].name, "#1 Übung")     # nur "# " ist Kommentar

    def test_deload_nur_kraft(self):
        kp = k.parse(KOPF + "Deload: W2 -10%\n## A (Mo)\nX 3x10\n## B (Mi) [cardio]\nLocker 1x30min\n## C (Fr)\nY 3x10\n")
        self.assertEqual(k.woche(kp, 2, "q")["workouts"][1]["blocks"][0]["hold"], 1800)
        self.assertEqual(k.woche(kp, 2, "q")["workouts"][0]["blocks"][0]["reps"], 9)


class DokuBeispiele(unittest.TestCase):
    """Die Beispiele in docs/kurzplan*.md müssen im Beispielmodus parsen, zuordnen und rund laufen."""
    def test_doku(self):
        import re
        idx = katalog.Index(BEISPIEL / "katalog_auszug", BEISPIEL / "uebungen.json")
        for datei in ("docs/kurzplan.md", "docs/kurzplan.en.md"):
            text = (REPO / datei).read_text(encoding="utf-8")
            block = re.search(r"```\n((?:Tage|Days):.*?)```", text, re.S).group(1)
            kp = k.parse(block)
            neu, warn = k.aufloesen(kp, idx)
            self.assertFalse(warn, datei)
            self.assertEqual(k.parse(k.schreibe(kp)), kp)


class Werte(unittest.TestCase):
    def setUp(self):
        self.kp = k.parse(KOPF + "Deload: W4 -10%\n## A (Mo)\nG 3x10 @20kg | +2,5kg/Woche bis 25\n"
                          "L 3x8-12 | +1 Wdh/Woche\nP 3x45s | +5s/Woche\nH 3x8 @2x10kg | +1kg/Woche\nZ 5-4-3\n")

    def w(self, i, n):
        return k.werte(self.kp, self.kp.workouts[0].uebungen[i], n)

    def test_progression_und_deload(self):
        self.assertEqual([self.w(0, n)["kg"] for n in range(1, 7)], [20, 22.5, 25, 22.5, 25, 25])   # bis 25, W4 = W3 −10 %
        self.assertEqual([self.w(1, n)["reps"] for n in range(1, 7)], [8, 9, 10, 9, 11, 12])        # Spanne endet bei 12
        self.assertEqual([self.w(2, n)["hold"] for n in (3, 4, 5)], [55, 45, 60])                   # Haltezeit auf 5 s ab
        self.assertEqual(self.w(3, 3)["kg"], 12)                                                    # je Hantel
        self.assertEqual(self.w(4, 4)["reps_liste"], [4, 3, 2])                                     # Pyramide je Stufe
        self.assertEqual(self.w(1, 4)["reps"], 9)

    def test_block(self):
        b = k.block(self.kp, self.kp.workouts[0].uebungen[3], 3)
        self.assertEqual((b["kg"], b["note"]), (24, "2 × 12 kg"))
        b = k.block(self.kp, self.kp.workouts[0].uebungen[1], 1)
        self.assertEqual(b["note"], "8–12")

    def test_saetze_minus(self):
        kp = k.parse(KOPF + "Deload: W2 Sätze -1\n## A (Mo)\nG 3x10\nZ 5-4-3\n")
        self.assertEqual(k.werte(kp, kp.workouts[0].uebungen[0], 2)["sets"], 2)
        self.assertEqual(k.werte(kp, kp.workouts[0].uebungen[1], 2)["reps_liste"], [5, 4])


class Aufloesen(unittest.TestCase):
    def test_genau_vor_teilwort(self):
        idx = katalog.Index(BEISPIEL / "katalog_auszug", BEISPIEL / "uebungen.json")
        de = idx.get("PUSH_UP/PUSH_UP").de
        kp = k.parse(KOPF + f"## A (Mo)\n{de} 3x10\nxyzzy 3x10\n")
        neu, warn = k.aufloesen(kp, idx)
        self.assertEqual(kp.workouts[0].uebungen[0].garmin, "PUSH_UP/PUSH_UP")
        self.assertTrue(warn and "xyzzy" in warn[0])
        kp = k.parse(KOPF + "## A (Mo)\nPush 3x10\n")
        with self.assertRaises(k.KurzplanFehler) as c:
            k.aufloesen(kp, idx)
        self.assertIn("mehrdeutig", c.exception.fehler[0])


class Erzeugen(unittest.TestCase):
    """CLI im erzwungenen Beispielmodus, geschrieben wird nur ins Temp-Verzeichnis."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.env = {**os.environ, "GARMIN_PLAN_BEISPIEL": "1", "TMPDIR": str(self.t), "GARMIN_TOKEN_DIR": str(self.t / "kt")}
        self.env.pop("GARMIN_PLAN_EINSTELLUNGEN", None)
        self.plaene = self.t / "garmin-trainingsplan-beispiel" / "plaene"

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, *args, ok=True):
        r = subprocess.run([sys.executable, *map(str, args)], cwd=REPO, env=self.env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=300)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def test_beispiel_trocken_und_tagebuch(self):
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--trocken")
        self.assertEqual(r.stdout.count("Trockenlauf ok"), 6)
        sys.path.insert(0, str(REPO))
        import garmin_upload as gu
        for n in range(1, 7):
            plan = json.loads((self.plaene / f"k1_w{n}.json").read_text(encoding="utf-8"))
            self.assertTrue(plan["_hinweis"].startswith("Beispiel"))
            self.assertEqual(gu.pruefe_plan(plan), [])
            self.assertTrue(all(w["name"].startswith(f"K1 W{n} ") for w in plan["workouts"]))
        r = self.lauf("tagebuch.py", "--phase", "K1", "1", "4")
        self.assertIn("_k1-woche1.csv", r.stdout)
        self.assertIn("Ganzkörper A", next((self.t / "garmin-trainingsplan-beispiel" / "tagebuch").glob("*k1-woche1.csv")).read_text(encoding="utf-8-sig"))

    def test_vorschau_schreibt_nichts(self):
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--vorschau")
        self.assertIn("Muskelgruppen", r.stdout)
        self.assertFalse(self.plaene.exists())

    def test_ueberschreiben_und_fremde_quelle(self):
        self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt")
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--ueberschreiben", r.stderr)
        self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--ueberschreiben")
        anderer = self.t / "anderer.plan.txt"                        # gleiche Plan-Nummer, andere Datei: harter Abbruch
        anderer.write_text((BEISPIEL / "kurzplan_beispiel.plan.txt").read_text(encoding="utf-8"), encoding="utf-8")
        r = self.lauf("kurzplan.py", anderer, "--ueberschreiben", ok=False)
        self.assertIn("andere Plan-Nummer", r.stderr)

    def test_fremdes_workout_in_garmin(self):
        log = self.t / "garmin-trainingsplan-beispiel" / "erstellt.json"
        log.parent.mkdir(parents=True)
        log.write_text(json.dumps([{"id": 1, "name": "K1 W2 Ganzkörper A ·S"}]), encoding="utf-8")
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", ok=False)
        self.assertIn("gibt es schon in Garmin", r.stderr)
        self.assertFalse(self.plaene.exists())

    def test_wochen_bereich(self):
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--wochen", "9,0", ok=False)
        self.assertIn("nur 1 bis 6", r.stderr)
        self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--wochen", "1,,2")
        self.assertEqual(sorted(p.name for p in self.plaene.glob("k1_w*.json")), ["k1_w1.json", "k1_w2.json"])

    def test_gleicher_dateiname_anderer_ordner(self):
        text = (BEISPIEL / "kurzplan_beispiel.plan.txt").read_text(encoding="utf-8")
        for d in ("a", "b"):
            (self.t / d).mkdir()
            (self.t / d / "mein.plan.txt").write_text(text, encoding="utf-8")
        self.lauf("kurzplan.py", self.t / "a" / "mein.plan.txt")
        r = self.lauf("kurzplan.py", self.t / "b" / "mein.plan.txt", "--ueberschreiben", ok=False)
        self.assertIn("--uebernehmen", r.stderr)
        self.lauf("kurzplan.py", self.t / "b" / "mein.plan.txt", "--ueberschreiben", "--uebernehmen")

    def test_aufraeumen_nur_eigene_quelle_und_wochen(self):
        self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt")
        quelle = json.loads((self.plaene / "k1_w1.json").read_text(encoding="utf-8"))["_quelle"]
        log = [{"id": i, "name": f"K1 W{w} Alt ·S", "quelle": quelle} for i, w in enumerate((1, 2), 1)]
        log += [{"id": 9, "name": "K1 W1 Fremd ·S", "quelle": "/anderswo/fremd.plan.txt"},
                {"id": 10, "name": "P1 W1 Alt ·S"}]
        (self.t / "garmin-trainingsplan-beispiel" / "erstellt.json").write_text(json.dumps(log), encoding="utf-8")
        r = self.lauf("garmin_upload.py", "--aufraeumen", self.plaene / "k1_w1.json", "--trocken")
        self.assertIn("1 Workouts ohne Platz", r.stdout)
        self.assertIn("K1 W1 Alt", r.stdout)
        self.assertNotIn("Fremd", r.stdout)
        self.assertNotIn("K1 W2 Alt", r.stdout)                         # Woche 2 nicht übergeben

    def test_planen_ohne_beispiel_flag_verweigert(self):
        r = self.lauf("kurzplan.py", BEISPIEL / "kurzplan_beispiel.plan.txt", "--planen", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Beispielmodus", r.stderr)


if __name__ == "__main__":
    unittest.main()
