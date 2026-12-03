# Contributing

*Deutsch: siehe unten.*

Issues and pull requests are welcome, in English or German. Uploaders for **other watches** are especially welcome,
see [docs/other-watches.en.md](docs/other-watches.en.md).

## Workflow

1. Fork, create a branch.
2. Python 3.12+, `pip install -r requirements.txt`.
3. Make your change. Keep the plan format backwards compatible; a breaking change needs a note in `CHANGELOG.md`.
4. `python3 -m unittest discover -s tests` must pass. Tests run offline in example mode, never against an account.
5. Update the docs. Plan format and other-watches pages exist in German and English; please update both if you can
   (a rough translation is fine, we will polish it).
6. Open a pull request describing what and why.

## Language and names

Code, comments, command-line options and output are German. Please keep that style for consistency; English
comments in new files are fine. Glossary:

| German | English |
| --- | --- |
| `--trocken` | dry run |
| `--planen` | schedule (calendar) |
| `--loeschen` / `--aufraeumen` | delete all / remove orphaned workouts |
| `--nur TEXT` | only workouts containing TEXT |
| `--beispiel` | allow account access in example mode |
| Beispielmodus | example mode (no `einstellungen.json`) |
| Plan-Datei, Workout, Block, Satz, Pause | plan file, workout, block, set, rest |
| Aufwärmen, Hauptteil, Rampe | warm-up, main part, warm-up sets |
| Tagebuch, Einstellungen, Datenordner | diary, settings, data folder |

## Never commit personal data

- No `einstellungen.json`, plans, diaries, `erstellt.json`, `testwerte.json`, tokens, health data or screenshots with
  personal values. `.gitignore` covers the usual files, but check `git status` before committing.
- Changes to `beispiel/` must stay neutral, invented example data.
- Optional: `werkzeuge/privat_pruefen.py` scans staged files (or the whole history) against your own blocklist,
  as a pre-commit hook (`werkzeuge/pre-commit`) and before every push (`werkzeuge/pre-push`, whole history).
  Instructions are at the top of the file.

---

# Mitmachen

Issues und Pull Requests sind willkommen, auf Deutsch oder Englisch, besonders Uploader für andere Uhren
([docs/weitere-uhren.md](docs/weitere-uhren.md)).

1. Forken, Branch anlegen, Python 3.12+, `pip install -r requirements.txt`.
2. Plan-Format abwärtskompatibel halten; ein Bruch braucht einen Eintrag in `CHANGELOG.md`.
3. `python3 -m unittest discover -s tests` muss durchlaufen (offline, Beispielmodus).
4. Doku nachziehen; Plan-Format und Weitere-Uhren gibt es deutsch und englisch.
5. **Keine persönlichen Daten** committen (Einstellungen, Pläne, Kurzpläne, Tagebücher, Tokens, Gesundheitswerte).
   Optional `werkzeuge/privat_pruefen.py` mit eigener Sperrliste als pre-commit- und pre-push-Hook.
