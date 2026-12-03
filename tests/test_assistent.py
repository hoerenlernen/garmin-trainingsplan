"""Assistent (assistent.py) ohne Terminal: Eingaben per Pipe, Rückfall auf input(). Offline, Beispielmodus."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.environ["GARMIN_PLAN_BEISPIEL"] = "1"
sys.path.insert(0, str(REPO))
import kurzplan as k  # noqa: E402


class Assistent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.env = {**os.environ, "GARMIN_PLAN_BEISPIEL": "1", "TMPDIR": str(self.t), "GARMIN_TOKEN_DIR": str(self.t / "kt")}
        self.env.pop("GARMIN_PLAN_EINSTELLUNGEN", None)

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, eingaben, *args):
        r = subprocess.run([sys.executable, "assistent.py", *args], cwd=REPO, env=self.env, capture_output=True, text=True,
                           input="\n".join(eingaben) + "\n", timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        return r

    def test_neuer_plan(self):
        datei = self.t / "a.plan.txt"
        r = self.lauf(["Mo,Fr", "4", "2030-01-07", "", "W4 -10%",                         # Kopf
                       "Kraft A", "", "1", "1",                                           # Workout, Tage, Sport, Aufwärmen
                       "kniebeuge mit körpergewicht", "1", "3 x zehn",                    # Dosis falsch …
                       "3x10 @16kg P90 | +2,5kg/Woche",                                    # … dann richtig
                       "xyzzy", "t", "3x45s",                                             # unbekannt → reiner Text
                       "", "", str(datei), "n"])                                          # fertig, speichern
        self.assertIn("Nicht verstanden", r.stdout)
        kp = k.parse(datei.read_text(encoding="utf-8"))
        self.assertEqual((kp.tage, kp.wochen, kp.phase, kp.deloads), ([0, 4], 4, 1, [k.Deload([4], prozent=10)]))
        u = kp.workouts[0].uebungen
        self.assertEqual((u[0].garmin, u[0].kg, u[0].progression[0].wert), ("SQUAT/AIR_SQUAT", 16, 2.5))
        self.assertEqual((u[1].name, u[1].garmin, u[1].hold), ("xyzzy", None, 45))
        self.assertEqual(k.schreibe(kp), datei.read_text(encoding="utf-8"))      # Normalform

    def test_laden_und_erweitern(self):
        datei = self.t / "b.plan.txt"
        datei.write_text("Tage: Mo | Wochen: 2 | Start: 2030-01-07 | Phase: 3\n\n## A (Mo)\nKniebeuge [SQUAT/AIR_SQUAT] 3x10\n",
                         encoding="utf-8")
        self.lauf(["1", "liegestütze", "1", "3x12 P60", "", "", "n"], "--laden", str(datei))
        kp = k.parse(datei.read_text(encoding="utf-8"))
        self.assertEqual([u.garmin for u in kp.workouts[0].uebungen], ["SQUAT/AIR_SQUAT", "PUSH_UP/PUSH_UP"])
        self.assertEqual(kp.phase, 3)

    def test_laden_ohne_tage_und_sonderzeichen(self):
        datei = self.t / "d.plan.txt"
        datei.write_text("Tage: Mo,Mi | Wochen: 2 | Start: 2030-01-07 | Phase: 4\n\n## A\nKniebeuge [SQUAT/AIR_SQUAT] 3x10\n"
                         "## B\nLiegestütze [PUSH_UP/PUSH_UP] 3x10\n", encoding="utf-8")
        r = self.lauf(["", "A", "Neu", "Mo", "1", "4",                        # doppelter Name, dann neues Workout am Mo
                       "xyzzy | +1 Wdh/Woche", "t", "@16kg 3x10", "3x10 @16kg", "", "", "n"], "--laden", str(datei))
        self.assertIn("gibt es schon", r.stdout)
        self.assertIn("hinter die Dosis", r.stdout)
        kp = k.parse(datei.read_text(encoding="utf-8"))
        self.assertEqual([w.tage for w in kp.workouts], [[0], [2], [0]])
        u = kp.workouts[2].uebungen[0]
        self.assertEqual((u.name, u.kg, u.progression), ("xyzzy / +1 Wdh/Woche", 16, []))

    def test_englisch(self):
        datei = self.t / "c.plan.txt"
        self.lauf(["Mon", "2", "2030-01-07", "", "", "A", "", "1", "1", "push up", "1", "3x10 | +1 rep/week", "", "",
                   str(datei), "n"], "--englisch")
        text = datei.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Days: Mon | Weeks: 2"))
        self.assertIn("+1 rep/week", text)


if __name__ == "__main__":
    unittest.main()
