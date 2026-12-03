# Skripte

Alle Skripte lesen ihre Pfade aus `einstellungen.json` (siehe [einrichtung.md](einrichtung.md)). Ohne die Datei
laufen sie im Beispielmodus. `-h` zeigt bei jedem Skript alle Optionen.

## Typischer Ablauf

```sh
# 1. Wochen einer Phase aus der ICS erzeugen
python3 ics_zu_wochen.py phase1_meinplan.ics
# 2. Prüfen, offline und ohne Login (schreibt p1_w1.garmin.json neben die Plan-Datei, im Beispielmodus ins Temp-Verzeichnis)
python3 garmin_upload.py ~/Trainingsplan/daten/p1_w1.json --trocken
# 3. Hochladen und in den Kalender eintragen, dann die Uhr synchronisieren
python3 garmin_upload.py ~/Trainingsplan/daten/p1_w1.json --planen
# 4. Tagebuch der Woche anlegen (überschreibt vorhandene nicht)
python3 tagebuch.py --phase 1 1
# 5. Nach einem Handstand-Training: auswerten und ins Tagebuch schreiben
python3 handstand_auswertung.py --tagebuch
```

## assistent.py und kurzplan.py: Plan eintippen

```sh
python3 assistent.py [--laden DATEI] [--englisch] [--beispiel]
python3 kurzplan.py DATEI.plan.txt [--vorschau] [--trocken | --planen] [--ziel ORDNER] [--ueberschreiben] [--eintragen] [--wochen 1,2]
python3 katalog.py kniebeuge             # Übungssuche über Garmins Namen, mit Muskelgruppen
```

Siehe [kurzplan.md](kurzplan.md).

## garmin_upload.py: Plan-Datei → Garmin Connect

```sh
python3 garmin_upload.py PLAN.json --trocken          # nur prüfen, Garmin-JSON zur Ansicht schreiben
python3 garmin_upload.py PLAN.json                    # Workouts anlegen bzw. aktualisieren, ohne Kalender
python3 garmin_upload.py PLAN.json --planen           # dazu Kalendertermine
python3 garmin_upload.py PLAN.json --planen --neu-planen   # alle Termine der Datei neu setzen (--neu-planen nur mit --planen)
python3 garmin_upload.py PLAN.json --nur "Oberkörper A"    # nur Workouts mit diesem Text im Namen
python3 garmin_upload.py --suche PULL_UP              # Übungskataloge durchsuchen (auch über deutsche Namen: --suche kniebeuge)
python3 garmin_upload.py --aufraeumen p1_w*[0-9].json --trocken   # verwaiste Workouts zeigen, dann ohne --trocken löschen
python3 garmin_upload.py --loeschen                   # ALLES löschen, was in erstellt.json steht (ohne Trockenlauf, Vorsicht)
```

- **Erneutes Hochladen** ist gefahrlos. Gleichnamige Workouts werden aktualisiert (gleiche ID). Geänderte Daten
  verschieben Termine, entfernte Daten nehmen sie aus dem Kalender.
- **Geänderter Inhalt:** Die Uhr lädt ein geändertes Workout nur über einen neuen Termin nach. Mit `--planen` setzt
  das Skript die Termine ab heute an den betroffenen Tagen neu (der ganze Tag, damit die Reihenfolge bleibt).
- **Umbenennen** eines Workouts in der Plan-Datei legt ein neues an. Das alte bleibt stehen, also danach `--aufraeumen`.
- **`--aufraeumen`** nimmt das erste Wort jedes Workout-Namens der übergebenen Dateien als Präfix (z. B. `P1 `) und
  löscht jedes Skript-Workout aus `erstellt.json` mit diesem Präfix, das in keiner der Dateien (mehr) vorkommt oder
  dort `"in_garmin": false` hat. Darum **immer alle Dateien der Phase** übergeben und Namen mit `P<Phase> ` beginnen.
  Bei Namen ohne solches Präfix („Kraft A“) würde ein Aufruf mit nur einer Datei die Workouts der anderen Dateien
  löschen. Vorher immer `--trocken`. Ein Glob wie `p1_w*.json` trifft auch `*.garmin.json`, daher `p1_w*[0-9].json`.
- **Termine** werden an jedem Datum der Datei eingetragen, auch in der Vergangenheit. Wegen geänderten Inhalts neu
  gesetzt werden nur Termine ab heute.
- **Workout-Name in Connect:** Name aus der Plan-Datei plus ` ·S`.
- **Beispielmodus:** Hochladen, Löschen und Aufräumen nur mit `--beispiel`.

## ics_zu_wochen.py: ICS → Plan-Dateien

Siehe [ics-format.md](ics-format.md).

## wochen_vergleich.py

```sh
python3 wochen_vergleich.py ORDNER_A ORDNER_B p1                 # p1_w*.json in beiden Ordnern vergleichen
python3 wochen_vergleich.py ORDNER_A ORDNER_B p1 --nur-struktur  # Freitextfelder ausblenden
```

Ordnet Workouts über den Namen zu und Blöcke über ihre Position. Jede Abweichung erscheint mit Pfad und beiden
Werten. Fehlercode 1 bei Abweichungen. Nützlich nach Änderungen an `uebungen.json` oder am Konverter.

## tagebuch.py: Wochen-Tagebuch (CSV)

```sh
python3 tagebuch.py --phase 1 1 2 3      # Phase 1, Wochen 1–3
python3 tagebuch.py --phase 2 1 --ziel /tmp/test --plaene /tmp/p2
python3 tagebuch.py --phase K1 1 2       # Kurzplan 1 (k1_w*.json)
```

Siehe [tagebuch.md](tagebuch.md).

## garmin_tageswerte.py: Nachtwerte ins Tagebuch

```sh
python3 garmin_tageswerte.py                     # letzte 7 Tage
python3 garmin_tageswerte.py --von 2030-01-07    # ab Datum nachholen
python3 garmin_tageswerte.py --trocken           # nur zeigen
python3 garmin_tageswerte.py --nicht-interaktiv  # für launchd/cron: nie nach dem Passwort fragen
python3 garmin_tageswerte.py --ordner KOPIE --ohne-sperre   # Tests an einer Kopie des Tagebuch-Ordners
```

- Jeder Fehler endet mit Exit 1, einer Zeile `FEHLER: …` im Log und auf macOS einer Mitteilung, mit und ohne
  `--nicht-interaktiv`.
- `--trocken` meldet sich trotzdem bei Garmin an (es holt ja die Werte) und schreibt ins Log, aber keine Daten.
- Werte landen nur in Tagebüchern, **die es schon gibt** (sonst nur in TSV und Chart). Fehlende automatische Zeilen
  legt das Skript in vorhandenen Tagebüchern selbst an.

Siehe [tagebuch.md](tagebuch.md#automatische-werte-garmin_tageswertepy) und für den täglichen Lauf [einrichtung.md](einrichtung.md#6-täglicher-lauf-optional).

## handstand_auswertung.py

```sh
python3 handstand_auswertung.py                  # letzte 14 Tage
python3 handstand_auswertung.py --tage 30
python3 handstand_auswertung.py --workout "TEST Handstand"
python3 handstand_auswertung.py --tagebuch       # Kurzfassung in die Notiz der Tagebuchzeile
```

Ein Spezialwerkzeug für Handstand-Training mit Stoppuhr-Schritten (`lap`). Liest die Aktivitäten, deren Name
„… Skill Handstand …“ enthält (`--workout`), holt das zugehörige Workout aus Garmin und ordnet jeden Satz über
`wktStepIndex` seinem Workout-Schritt zu. Stoppuhr-Übungen (`lap`) bekommen den Median, Countdown-Übungen die
Einzelzeiten. Protokoll: `handstand_protokoll.csv` im Tagebuch-Ordner, jede Aktivität einmal. Zeitnah auswerten:
Ändert sich das Workout später, passen ältere Aktivitäten nicht mehr. Die Stoppuhrzeit enthält das Hineingehen in
die Position (etwas zu hoch, aber von Woche zu Woche vergleichbar). Eine auf der Uhr umbenannte Aktivität wird nicht
gefunden, Aufwärmschritte zählen nicht.

## kataloge_laden.py

Lädt Garmins Übungskataloge und die deutschen und englischen Übungsnamen, siehe
[einrichtung.md](einrichtung.md#4-garmins-übungskataloge).

## werkzeuge/privat_pruefen.py

Sucht vor dem Veröffentlichen nach persönlichen Daten (eigene Sperrliste, optional als pre-commit-Hook, auch über
die ganze git-History). Anleitung im Kopf der Datei.

## Beispielmodus und `--beispiel`

`garmin_upload.py`, `garmin_tageswerte.py` und `handstand_auswertung.py` greifen im Beispielmodus nur mit
`--beispiel` auf dein Konto zu. `kataloge_laden.py` braucht im Beispielmodus `--ziel`.

## Fehler und Exit-Codes

Siehe [fehlerbehebung.md](fehlerbehebung.md).

## Umgebungsvariablen

| Variable | Wirkung |
| --- | --- |
| `GARMIN_PLAN_EINSTELLUNGEN` | Pfad zur `einstellungen.json` |
| `GARMIN_PLAN_BEISPIEL=1` | Beispielmodus erzwingen |
| `GARMIN_PLAN_HEUTE=JJJJ-MM-TT[THH:MM]` | „heute“ festlegen (Tests) |
| `GARMIN_PLAN_LOG` | andere Logdatei für `garmin_tageswerte.py` |
| `GARMIN_TOKEN_DIR` | anderer Token-Ordner |
| `GARMIN_EMAIL`, `GARMIN_PASSWORD` | Anmeldung ohne Abfrage (nur beim ersten Login nötig) |
