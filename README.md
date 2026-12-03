# garmin-trainingsplan

*[English version](README.en.md)*

Trainings am Mac oder PC schreiben und ohne Klickerei auf die Uhr bringen.
Du stellst deinen Plan im Assistenten zusammen, schreibst ihn als kurze Textdatei, als Kalender (ICS) oder direkt
als JSON. Die Skripte machen daraus strukturierte Workouts in Garmin Connect, tragen sie in den Garmin-Kalender ein,
und die Uhr holt sie sich beim Synchronisieren.

```
Assistent / Kurzplan ──kurzplan.py──┐
Plan als ICS  ──ics_zu_wochen.py──▶  Plan-JSON je Woche  ──garmin_upload.py──▶  Garmin Connect + Kalender  ──▶  Uhr
                                            │
                                            └──tagebuch.py──▶  Trainingstagebuch (CSV)  ◀──garmin_tageswerte.py── Nachtwerte, Waage
```

## Das ist kein Trainingsplan für dich

Das Repo enthält **Werkzeuge**, keinen Plan. Was in `beispiel/` liegt, ist ein gekürzter und bereinigter Auszug aus
einem Plan, der für **eine** bestimmte Person geschrieben wurde: mit ihren Werten, Einschränkungen und Zielen.
Er dient nur dazu, die Formate und Skripte zu zeigen und zu testen. **Trainiere nicht danach.** Erstelle deinen
eigenen Plan, am besten mit einem Trainer, einer Physiotherapeutin oder deinem Arzt.

## Was es kann

- **Plan eintippen** (`assistent.py`, `kurzplan.py`): Der Assistent fragt Tage, Wochen und Übungen ab und sucht die
  Übung über Garmins deutsche Namen („kniebeuge“ → Goblet-Kniebeuge …). Ergebnis ist ein Kurzplan, eine Zeile je
  Übung wie `Goblet-Kniebeuge 3x10 @16kg P90 | +2,5kg/Woche`, mit Progression, Deload und einer Vorschau der
  Muskelgruppen je Woche. Daraus entstehen die Wochen-Dateien, die `garmin_upload.py` hochlädt.
- **Workouts hochladen** (`garmin_upload.py`): Kraft mit Sätzen, Wiederholungen, Pyramiden, Haltezeiten, Stoppuhr-Versuchen,
  Seiten (rechts/links), Gewicht je Satz. Dazu Yoga, Cardio und Rad mit Puls-Ziel je Schritt.
  Erneutes Hochladen aktualisiert statt Dubletten anzulegen. Termine werden Tag für Tag in der Reihenfolge der Datei
  eingeplant. Geänderte Workouts setzt das Skript neu in den Kalender, weil die Uhr sie sonst nicht nachlädt.
  Die Übungen stammen aus Garmins eigenem Übungskatalog. Deshalb zeigen Uhr und Garmin Connect auch die beanspruchten
  Muskelgruppen an (Haupt- und Hilfsmuskeln, nach dem Training als Muskelkarte; Umfang je nach Uhrmodell).
- **Plan aus dem Kalender** (`ics_zu_wochen.py`): Eine ganze Phase (z. B. 13 Wochen) aus einer ICS-Datei.
  Unbekanntes wird gemeldet, nicht geraten. Testwerte der Vorphase passen Pyramiden und Bedingungen an.
- **Trainingstagebuch** (`tagebuch.py`): eine CSV je Woche mit Soll-Zeilen zum Ausfüllen.
- **Nachtwerte** (`garmin_tageswerte.py`): Ruhepuls, HRV, Schlaf, Gewicht/Körperwerte und weitere Tageswerte ins
  Tagebuch, als TSV und als Wochen-Chart. Dazu Regel-Hinweise wie „Ruhepuls-Wochenmittel +5“. Läuft auf Wunsch täglich (launchd).
- **Handstand-Auswertung** (`handstand_auswertung.py`, Spezialwerkzeug): Dauer jedes Stoppuhr-Versuchs, Median je Übung.

## Schnellstart

Voraussetzungen: Python 3.12 oder neuer, ein Garmin-Connect-Konto, eine Garmin-Uhr mit Trainings- und Kalenderfunktion
(entwickelt und getestet mit einer fēnix 7; Rückmeldungen zu anderen Modellen willkommen).

```sh
git clone https://github.com/hoerenlernen/garmin-trainingsplan.git
cd garmin-trainingsplan
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Ausprobieren ohne Konto und ohne eigene Daten (Beispielmodus, schreibt nur ins Temp-Verzeichnis)
python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ueberschreiben   # → <tmp>/garmin-trainingsplan-beispiel/plaene/
python3 garmin_upload.py beispiel/plan_beispiel.json --trocken            # offline, ohne Login
python3 kurzplan.py beispiel/kurzplan_beispiel.plan.txt --vorschau  # Kurzplan: Werte je Woche, Muskelgruppen
python3 -m unittest discover -s tests

# Eigene Daten
cp einstellungen.beispiel.json einstellungen.json     # Pfade anpassen (Datenordner außerhalb des Repos)
python3 kataloge_laden.py                             # Garmins Übungskataloge und -namen, Pflicht vor dem ersten --trocken
python3 assistent.py                                  # Plan zusammenstellen (oder mein_plan.json von Hand)
python3 garmin_upload.py mein_plan.json --trocken     # prüfen
python3 garmin_upload.py mein_plan.json --planen      # hochladen + in den Kalender (fragt beim ersten Mal nach Login und MFA)
```

Im Beispiel sind Ausgaben wie `Hinweis: … zweites heißt '… (Sa)'` normal. Sobald es eine `einstellungen.json` gibt,
arbeiten auch die Beispielbefehle mit deinen Ordnern; dann `GARMIN_PLAN_BEISPIEL=1` davorsetzen.

Wie `mein_plan.json` aussieht und was in den Datenordner gehört: [docs/erster-plan.md](docs/erster-plan.md).
Ausführlich: [docs/einrichtung.md](docs/einrichtung.md).

## Dokumentation

| Dokument | Inhalt |
| --- | --- |
| [docs/kurzplan.md](docs/kurzplan.md) ([English](docs/kurzplan.en.md)) | Assistent und Kurzplan: Schreibweise, Progression, Deload, Muskelgruppen |
| [docs/erster-plan.md](docs/erster-plan.md) | Erster eigener Plan von Hand als JSON, ohne ICS |
| [docs/einrichtung.md](docs/einrichtung.md) | Installation, Einstellungen, Datenordner, Login/MFA, täglicher Lauf (macOS/Linux) |
| [docs/plan-format.md](docs/plan-format.md) ([English](docs/plan-format.en.md)) | Das Plan-JSON: die Schnittstelle zwischen Plan und Uhr |
| [docs/ics-format.md](docs/ics-format.md) | Wie die ICS aussehen muss, `uebungen.json`, Regeln und Bedingungen des Konverters |
| [docs/skripte.md](docs/skripte.md) | Alle Skripte mit Optionen und typischem Ablauf |
| [docs/tagebuch.md](docs/tagebuch.md) | Tagebuch-CSV, `tagebuch.json`, automatische Werte und Regeln |
| [docs/grenzen.md](docs/grenzen.md) ([English](docs/limitations.en.md)) | Inoffizielle Schnittstelle, Speicherplätze der Uhr, Zuschnitt des Konverters |
| [docs/fehlerbehebung.md](docs/fehlerbehebung.md) ([English](docs/troubleshooting.en.md)) | Login, Uhr, Meldungen, Exit-Codes |
| [docs/weitere-uhren.md](docs/weitere-uhren.md) ([English](docs/other-watches.en.md)) | Uploader für andere Plattformen (Coros, Polar, Wear OS …) |
| [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) | Mitmachen; Tokens, Gesundheitsdaten, Sicherheitslücken melden |
| [beispiel/LIESMICH.md](beispiel/LIESMICH.md) | Was im Beispiel steckt |

## Mitmachen

Issues und Pull Requests sind willkommen, besonders **Uploader für andere Uhren** (Coros, Polar, Suunto, Wear OS,
Apple Watch …). Das Plan-JSON ist bewusst unabhängig von Garmin gehalten; ein neuer Uploader liest dieselben Dateien.
Siehe [docs/weitere-uhren.md](docs/weitere-uhren.md) und [CONTRIBUTING.md](CONTRIBUTING.md). Vor einem Pull Request
bitte `python3 -m unittest discover -s tests`.

Code, Kommentare und Ausgaben sind deutsch. Issues und Pull Requests auf Englisch sind genauso willkommen.

## Hinweise

- **Gesundheit:** Die Skripte setzen um, was im Plan steht, und prüfen nicht, ob er für dich passt. Training auf
  eigene Verantwortung. Puls-Ziele und Regel-Hinweise sind keine medizinische Bewertung. Bei Schmerzen,
  Vorerkrankungen oder Unsicherheit: ärztlich abklären.
- **Keine Verbindung zu Garmin:** Dieses Projekt ist nicht mit Garmin Ltd. verbunden und wird von Garmin weder
  unterstützt noch geprüft. Garmin, Garmin Connect und Gerätenamen sind Marken ihrer Inhaber. Die Skripte nutzen die
  inoffizielle Bibliothek [garminconnect](https://github.com/cyberjunky/python-garminconnect); Garmin kann die
  Schnittstelle jederzeit ändern.
- **Deine Daten bleiben bei dir:** Anmelde-Tokens liegen lokal (`~/.garminconnect-trainingsplan`), Pläne und Tagebücher
  in deinen eigenen Ordnern außerhalb des Repos (`einstellungen.json` steht in `.gitignore`). Tokens wirken wie ein
  Passwort, Gesundheitswerte liegen unverschlüsselt auf deinem Rechner: [SECURITY.md](SECURITY.md).
- **Löschen:** `--aufraeumen` und `--loeschen` löschen Workouts in deinem Konto. `--aufraeumen` erst mit `--trocken`.

Lizenz: [MIT](LICENSE). Ein Projekt von [hoerenlernen](https://github.com/hoerenlernen), auch zu finden bei
[Hören lernen](https://github.com/hoerenlernen/hoeren-lernen).
