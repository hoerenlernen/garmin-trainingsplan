# garmin-trainingsplan

*[Deutsche Version](README.md)*

Write your workouts on your Mac or PC and get them onto your watch without clicking through web forms.
You describe your plan as a calendar (ICS) or directly as JSON. The scripts turn it into structured workouts
in Garmin Connect and put them on the Garmin calendar. Your watch picks them up when it syncs.

```
plan as ICS  ──ics_zu_wochen.py──▶  plan JSON per week  ──garmin_upload.py──▶  Garmin Connect + calendar  ──▶  watch
                                           │
                                           └──tagebuch.py──▶  training diary (CSV)  ◀──garmin_tageswerte.py── overnight values, scale
```

## This is not a training plan for you

This repository contains **tools**, not a plan. The files in `beispiel/` ("example") are a shortened, cleaned-up excerpt
from a plan written for **one specific person**, with their own values, limitations and goals. They exist only to
demonstrate and test the formats and scripts. **Do not train by them.** Build your own plan, ideally together with a
coach, physiotherapist or doctor.

## What it does

- **Upload workouts** (`garmin_upload.py`): strength with sets, reps, pyramids, holds, stopwatch attempts, sides
  (right/left) and weight per set. Also yoga, cardio, and cycling with a heart-rate target per step.
  Uploading again updates instead of duplicating. Calendar entries are scheduled day by day in file order. Changed
  workouts are rescheduled, because the watch only reloads a workout through a new calendar entry.
- **Plan from a calendar** (`ics_zu_wochen.py`): a whole phase (e.g. 13 weeks) from one ICS file. Anything unknown is
  reported, never guessed. Test results from the previous phase adjust pyramids and conditions.
- **Training diary** (`tagebuch.py`): one CSV per week with target rows to fill in.
- **Overnight values** (`garmin_tageswerte.py`): resting HR, HRV, sleep, weight/body composition and other daily values
  go into the diary, a TSV file and a weekly chart. It also adds rule hints such as "weekly resting HR +5". It can run
  daily via launchd.
- **Handstand analysis** (`handstand_auswertung.py`): duration of each stopwatch attempt, median per exercise.

## Quick start

Requirements: Python 3.12+, a Garmin Connect account, a Garmin watch with workouts/calendar support.

```sh
git clone https://github.com/hoerenlernen/garmin-trainingsplan.git
cd garmin-trainingsplan
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Try it without an account or your own data (example mode, writes only to the temp directory)
python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ueberschreiben
python3 garmin_upload.py beispiel/plan_beispiel.json --trocken      # --trocken = dry run
python3 -m unittest discover -s tests

# Your own data
cp einstellungen.beispiel.json einstellungen.json     # settings: adjust the paths
python3 kataloge_laden.py                             # download Garmin's exercise catalogs
python3 garmin_upload.py my_plan.json --trocken       # check
python3 garmin_upload.py my_plan.json --planen        # upload + schedule (asks for login and MFA the first time)
```

## Language

Code, comments, command-line options and output are in German (`--trocken` = dry run, `--planen` = schedule,
`--loeschen` = delete). The plan format is documented in English as well: [docs/plan-format.en.md](docs/plan-format.en.md).
The other documents are in German ([docs/](docs/)). Issues and pull requests in English are very welcome.

## Contributing

Uploaders for **other watches** (Coros, Polar, Suunto, Wear OS, Apple Watch …) are especially welcome. The plan
JSON is deliberately independent of Garmin, so a new uploader can read the same files.
See [docs/plan-format.en.md](docs/plan-format.en.md) and [docs/weitere-uhren.md](docs/weitere-uhren.md).
Please run `python3 -m unittest discover -s tests` before opening a pull request.

## Notes

- **Health:** the scripts implement whatever the plan says. They do not check whether it suits you. Train at your
  own risk, and see a doctor if you have pain, a medical condition or any doubt.
- **Not affiliated with Garmin:** this project is not affiliated with, endorsed or reviewed by Garmin Ltd. Garmin,
  Garmin Connect and device names are trademarks of their owners. The scripts use the unofficial library
  [garminconnect](https://github.com/cyberjunky/python-garminconnect), and Garmin may change its interface at any time.
- **Your data stays with you:** login tokens are stored locally (`~/.garminconnect-trainingsplan`). Plans and diaries
  live in your own folders outside the repository (`einstellungen.json` is git-ignored).

License: [MIT](LICENSE). A project by [hoerenlernen](https://github.com/hoerenlernen), also behind
[Hören lernen](https://github.com/hoerenlernen/hoeren-lernen).
