"""
Upload-Logik (garmin_upload.hochladen) gegen ein Fake-Garmin, ohne Netz und ohne Konto:
python3 -m unittest discover -s tests -v
Läuft in einem Unterprozess im erzwungenen Beispielmodus; erstellt.json liegt im Temp-Verzeichnis.
"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

HELFER = r'''
import json, sys, types
from pathlib import Path

class NotFound(Exception):
    pass

stub = types.ModuleType("garminconnect")
stub.GarminConnectNotFoundError = NotFound
stub.Garmin = object
sys.modules["garminconnect"] = stub
sys.path.insert(0, sys.argv[1])
import garmin_upload as gu

aufrufe = []

class Fake:
    n = 100
    def _id(self):
        Fake.n += 1
        return Fake.n
    def upload_workout(self, p):
        i = self._id(); aufrufe.append(["upload", p["workoutName"]]); return {"workoutId": i}
    def update_workout(self, wid, p):
        aufrufe.append(["update", p["workoutName"]])
        if wid in WEG:
            raise NotFound(wid)
    def delete_workout(self, wid):
        aufrufe.append(["delete", wid])
    def schedule_workout(self, wid, d):
        aufrufe.append(["schedule", d]); return {"workoutScheduleId": self._id()}
    def unschedule_workout(self, sid):
        aufrufe.append(["unschedule", sid])
    def get_scheduled_workouts_by_period(self, a, b):
        return []

WEG = set(json.loads(sys.argv[4]))
gu.anmelden = lambda interaktiv=True: Fake()
gu.LOG = Path(sys.argv[3])
plan = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
weg, payloads, zeitraum = gu.vorbereiten(plan, sys.argv[2])
gu.hochladen(weg, payloads, zeitraum, planen=True, beispiel=True, quelle=sys.argv[5] or None)
print("AUFRUFE " + json.dumps(aufrufe, ensure_ascii=False))
'''


class UploadMitFake(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.env = {**os.environ, "GARMIN_PLAN_BEISPIEL": "1", "TMPDIR": str(self.t),
                    "GARMIN_PLAN_HEUTE": "2030-01-01", "GARMIN_TOKEN_DIR": str(self.t / "kein-token")}
        self.env.pop("GARMIN_PLAN_EINSTELLUNGEN", None)
        self.log = self.t / "erstellt.json"
        self.plan = self.t / "plan.json"
        self.plan.write_text(json.dumps({"zeitraum": ["2030-01-07", "2030-01-13"], "workouts": [
            {"name": "K1 W1 Kraft A", "date": ["2030-01-07", "2030-01-10"],
             "blocks": [{"name": "Kniebeuge", "sets": 3, "reps": 10, "rest": 90, "garmin": "SQUAT/AIR_SQUAT"}]},
            {"name": "K1 W1 Yoga", "date": "2030-01-08", "in_garmin": False,
             "blocks": [{"name": "frei", "sets": 1, "hold": 600}]}]}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, weg_ids=(), quelle=""):
        r = subprocess.run([sys.executable, "-c", HELFER, str(REPO), str(self.plan), str(self.log), json.dumps(list(weg_ids)), quelle],
                           cwd=REPO, env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        zeile = next(z for z in r.stdout.splitlines() if z.startswith("AUFRUFE "))
        return json.loads(zeile[8:]), json.loads(self.log.read_text(encoding="utf-8"))

    def test_neu_dann_unveraendert_dann_geaendert(self):
        aufrufe, log = self.lauf()
        self.assertEqual([a[0] for a in aufrufe], ["upload", "schedule", "schedule"])
        self.assertEqual(log[0]["name"], "K1 W1 Kraft A ·S")
        self.assertEqual(sorted(log[0]["termine"]), ["2030-01-07", "2030-01-10"])
        # zweiter Lauf, gleicher Inhalt: nur aktualisieren, keine neuen Termine
        aufrufe, _ = self.lauf()
        self.assertEqual([a[0] for a in aufrufe], ["update"])
        # Inhalt geändert: Termine ab heute neu setzen
        p = json.loads(self.plan.read_text(encoding="utf-8"))
        p["workouts"][0]["blocks"][0]["sets"] = 4
        self.plan.write_text(json.dumps(p), encoding="utf-8")
        aufrufe, _ = self.lauf()
        self.assertEqual([a[0] for a in aufrufe], ["update", "unschedule", "unschedule", "schedule", "schedule"])

    def test_in_connect_geloescht_wird_neu_angelegt(self):
        _, log = self.lauf()
        aufrufe, log2 = self.lauf(weg_ids=[log[0]["id"]])
        self.assertEqual([a[0] for a in aufrufe][:2], ["update", "upload"])
        self.assertEqual([e["name"] for e in log2], ["K1 W1 Kraft A ·S"])    # alter Eintrag ersetzt, nicht doppelt
        self.assertNotIn("quelle", log2[0])

    def test_quelle_im_log(self):
        _, log = self.lauf(quelle="mein.plan.txt")
        self.assertEqual(log[0]["quelle"], "mein.plan.txt")


if __name__ == "__main__":
    unittest.main()
