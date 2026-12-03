# garmin-trainingsplan

*[Deutsche Version](README.md)*

Write your workouts on your Mac or PC and get them onto your watch without clicking through web forms.
You build your plan in the assistant, write it as a short text file, as a calendar (ICS) or directly as JSON.
The scripts turn it into structured workouts in Garmin Connect and put them on the Garmin calendar. Your watch picks
them up when it syncs.

```
assistant / short plan ──kurzplan.py──┐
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

- **Type your plan** (`assistent.py --englisch`, `kurzplan.py`): the assistant asks for days, weeks and exercises and
  finds the exercise via Garmin's exercise names ("goblet" → Goblet Squat …). The result is a short plan, one line
  per exercise such as `Goblet squat 3x10 @16kg P90 | +2.5kg/week`, with progression, deload and a preview of
  muscle groups per week. It produces the weekly plan files that `garmin_upload.py` uploads.
- **Upload workouts** (`garmin_upload.py`): strength with sets, reps, pyramids, holds, stopwatch attempts, sides
  (right/left) and weight per set. Also yoga, cardio, and cycling with a heart-rate target per step.
  Uploading again updates instead of duplicating. Calendar entries are scheduled day by day in file order. Changed
  workouts are rescheduled, because the watch only reloads a workout through a new calendar entry.
  Exercises come from Garmin's own exercise catalog, so the watch and Garmin Connect also show the muscle groups worked
  (primary and secondary muscles, as a muscle map after the workout; details depend on the watch model).
- **Plan from a calendar** (`ics_zu_wochen.py`): a whole phase (e.g. 13 weeks) from one ICS file. Anything unknown is
  reported, never guessed. Test results from the previous phase adjust pyramids and conditions.
- **Training diary** (`tagebuch.py`): one CSV per week with target rows to fill in.
- **Overnight values** (`garmin_tageswerte.py`): resting HR, HRV, sleep, weight/body composition and other daily values
  go into the diary, a TSV file and a weekly chart. It also adds rule hints such as "weekly resting HR +5". It can run
  daily via launchd.
- **Handstand analysis** (`handstand_auswertung.py`, special-purpose tool): duration of each stopwatch attempt, median per exercise.

## Quick start

Requirements: Python 3.12+, a Garmin Connect account, a Garmin watch with workouts and calendar support
(developed and tested with a fēnix 7; reports about other models are welcome).

```sh
git clone https://github.com/hoerenlernen/garmin-trainingsplan.git
cd garmin-trainingsplan
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Try it without an account or your own data (example mode, writes only to the temp directory)
python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ueberschreiben   # → <tmp>/garmin-trainingsplan-beispiel/plaene/
python3 garmin_upload.py beispiel/plan_beispiel.json --trocken            # --trocken = dry run, offline, no login
python3 kurzplan.py beispiel/kurzplan_beispiel.plan.txt --vorschau  # short plan preview: values per week, muscles
python3 -m unittest discover -s tests

# Your own data
cp einstellungen.beispiel.json einstellungen.json     # settings: adjust the paths (data folder outside the repo)
python3 kataloge_laden.py                             # Garmin's exercise catalogs and names, required before the first --trocken
python3 assistent.py --englisch                       # build a plan (or write my_plan.json by hand)
python3 garmin_upload.py my_plan.json --trocken       # check
python3 garmin_upload.py my_plan.json --planen        # upload + schedule (asks for login and MFA the first time)
```

In the example, output such as `Hinweis: … zweites heißt '… (Sa)'` ("note: second one is called …") is normal. Once an
`einstellungen.json` exists, the example commands use your folders too; prefix them with `GARMIN_PLAN_BEISPIEL=1`.

A minimal `my_plan.json`:

```json
{"workouts": [{"name": "Strength A", "date": "2030-01-07", "blocks": [
  {"name": "Goblet squat", "sets": 3, "reps": 10, "rest": 90, "kg": 16, "garmin": "SQUAT/GOBLET_SQUAT"},
  {"name": "Plank", "sets": 2, "hold": 45, "rest": 45, "garmin": "PLANK/PLANK"}]}]}
```

Find catalog keys with `python3 garmin_upload.py --suche SQUAT`. Only the settings key `daten` (data folder) is
required; `aufwaermen.json`, `uebungen.json` and `tagebuch.json` are needed only for the standard warm-up, the ICS
converter and the diary (templates in `beispiel/`).

## Documentation

| Document | Content |
| --- | --- |
| [docs/kurzplan.en.md](docs/kurzplan.en.md) | Assistant and short plan: syntax (English keywords), progression, deload, muscle groups |
| [docs/plan-format.en.md](docs/plan-format.en.md) | The plan JSON: the interface between plan and watch |
| [docs/troubleshooting.en.md](docs/troubleshooting.en.md) | Login, watch, script messages, exit codes |
| [docs/limitations.en.md](docs/limitations.en.md) | Unofficial API, watch quirks, what the ICS converter assumes |
| [docs/other-watches.en.md](docs/other-watches.en.md) | Writing an uploader for another platform |
| [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) | Contributing (with a glossary of the German options); tokens, health data, reporting vulnerabilities |
| [docs/einrichtung.md](docs/einrichtung.md) (German) | Installation, settings, login, daily run with launchd (macOS) or cron/systemd (Linux) |
| [docs/erster-plan.md](docs/erster-plan.md) (German) | First plan by hand |
| [docs/ics-format.md](docs/ics-format.md), [docs/skripte.md](docs/skripte.md), [docs/tagebuch.md](docs/tagebuch.md) (German) | ICS converter, all scripts, diary |

On Windows use `py` instead of `python3`. The default log path (`~/Library/Logs`) is macOS-specific; set `log` in
`einstellungen.json` on other systems.

## Language

Code, comments, command-line options and output are in German (`--trocken` = dry run, `--planen` = schedule,
`--loeschen` = delete). The plan format is documented in English as well: [docs/plan-format.en.md](docs/plan-format.en.md).
Some documents are German only (see the table above). Issues and pull requests in English are very welcome.

## Contributing

Uploaders for **other watches** (Coros, Polar, Suunto, Wear OS, Apple Watch …) are especially welcome. The plan
JSON is deliberately independent of Garmin, so a new uploader can read the same files.
See [docs/other-watches.en.md](docs/other-watches.en.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
Please run `python3 -m unittest discover -s tests` before opening a pull request.

## Notes

- **Health:** the scripts implement whatever the plan says. They do not check whether it suits you. Heart-rate
  targets and rule hints are not a medical assessment. Train at your own risk, and see a doctor if you have pain, a
  medical condition or any doubt.
- **Not affiliated with Garmin:** this project is not affiliated with, endorsed or reviewed by Garmin Ltd. Garmin,
  Garmin Connect and device names are trademarks of their owners. The scripts use the unofficial library
  [garminconnect](https://github.com/cyberjunky/python-garminconnect), and Garmin may change its interface at any time.
- **Your data stays with you:** login tokens are stored locally (`~/.garminconnect-trainingsplan`). Plans and diaries
  live in your own folders outside the repository (`einstellungen.json` is git-ignored). Tokens work like a password,
  health values are stored unencrypted on your computer: see [SECURITY.md](SECURITY.md).
- **Deleting:** `--aufraeumen` and `--loeschen` delete workouts in your account. Run `--aufraeumen` with `--trocken` first.

License: [MIT](LICENSE). A project by [hoerenlernen](https://github.com/hoerenlernen), also behind
[Hören lernen](https://github.com/hoerenlernen/hoeren-lernen).
