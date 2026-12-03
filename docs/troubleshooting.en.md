# Troubleshooting

*[Deutsche Version](fehlerbehebung.md)*

Messages from the scripts are in German. The German text is quoted so you can search for it.

## Login

| Problem | Fix |
| --- | --- |
| First login asks for an MFA code | Enter the code from Garmin's e-mail or your authenticator app. Tokens are then stored in the token folder and later runs need no password. |
| `Garmin-Token ungültig oder abgelaufen …` / `keine Garmin-Tokens …` ("token invalid/expired", "no tokens") | Happens with `--nicht-interaktiv` (launchd/cron). Run the script once in a terminal without that option; it asks for password and MFA. |
| HTTP 429 / "Too Many Requests" | Garmin throttles. Wait (hours), do not retry in a loop. |
| Login suddenly fails although it used to work | Garmin probably changed its login. Try a newer `garminconnect` (`pip install -U garminconnect`), see [limitations.en.md](limitations.en.md). |
| Start over | Delete the token folder (`~/.garminconnect-trainingsplan` or setting `token`) and run once by hand. |

## Watch and calendar

| Problem | Fix |
| --- | --- |
| The watch shows the old version of a changed workout | The watch only reloads a workout through a **new calendar entry**. Always upload with `--planen`; the script reschedules affected entries from today on. If needed: `--planen --neu-planen`. |
| Workout duplicated after renaming | A new name is a new workout. Run `garmin_upload.py --aufraeumen <all files of the phase> --trocken`, check, then run without `--trocken`. |
| Workouts missing under "My Workouts" on the watch | Depending on the model there are only about 24 slots; the calendar area is separate. Mark workouts that need not be on the watch with `"in_garmin": false`; give identical workouts across weeks the same name. |
| Wrong order within a day | Garmin shows the order of scheduling. Change the order in the plan file and run `--planen --neu-planen`. |
| Dates in the past | New calendar entries are created for any date, including past ones. Rescheduling because of changed content only affects entries from today on. |

## Script messages

| Message | Meaning |
| --- | --- |
| `BEISPIELMODUS …` (stderr) | Example mode: no `einstellungen.json` (settings) found, only `beispiel/` is read. |
| `Abbruch: Beispielmodus ohne --beispiel …` | In example mode no script touches your account unless you pass `--beispiel`. Create `einstellungen.json` for your own data. |
| `Einstellungen nicht gefunden` / `Eintrag 'daten' fehlt` | `GARMIN_PLAN_EINSTELLUNGEN` points nowhere, or `daten` is missing. |
| `Katalog fehlt` | Run `python3 kataloge_laden.py`. |
| `… gibt es nicht im Katalog` | Key misspelled or taken from Mobility/Pilates (not accepted). Use `--suche` to find the right one. |
| `Plan-Datei fehlerhaft` ("plan file invalid") | List of field errors, e.g. `reps` and `hold` together, pyramid length ≠ `sets`, `"warmup": "standard"` without `aufwaermen.json`, `puls` not two integers 40–220. |
| `Nichts gefunden für '…'` | `--suche` found nothing. Example mode only has a tiny catalog excerpt. |
| `uebungen.json fehlt` / `tagebuch.json fehlt` | Copy the template from `beispiel/` into your data folder and adapt it. |
| `'…' ist mehrdeutig` (short plan, "ambiguous") | Several Garmin exercises match. Be more specific or add `[CAT/NAME]`. |
| `… nicht im Katalog – wird reiner Textschritt` | No match: plain text step without Garmin exercise and muscle groups. Search with `python3 katalog.py TERM`. |
| `Abbruch, nichts geschrieben: … stammt aus …` / `… gibt es schon in Garmin` | Another short plan uses the same plan number. Choose a different `Plan:` in the header. |
| `Zeile N: …` (short plan, "line N") | The line does not match the syntax in [kurzplan.en.md](kurzplan.en.md). |
| `Termin-Art unbekannt` | The converter does not know this event name: add an entry to `termine` in `uebungen.json`. |
| `… Meldungen (diese Workouts fehlen)` | The converter did not understand some lines; those workouts are missing from the output. |
| `… Dateien gibt es schon …` | Output files exist; use `--ueberschreiben` (overwrite). |
| `matplotlib fehlt` | `pip install -r requirements.txt`; diary and TSV are written anyway. |

## Exit codes

| Script | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `garmin_upload.py` | ok | plan, catalog or login error | bad command line |
| `ics_zu_wochen.py` | ok | aborted (e.g. answered "no", invalid `uebungen.json`) | workouts missing or files not overwritten |
| `tagebuch.py` | ok | plan file, phase or `tagebuch.json` missing | bad command line |
| `garmin_tageswerte.py` | ok | any error (in the log; on macOS also a notification) | bad command line |
| `wochen_vergleich.py` | no difference | differences | bad command line |
