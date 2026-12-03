# Erster eigener Plan

Du brauchst **keine ICS-Datei** und keinen Konverter. Am bequemsten ist der Assistent (`python3 assistent.py`), der
einen Kurzplan schreibt ([kurzplan.md](kurzplan.md)). Diese Seite zeigt den Weg von Hand über eine Plan-Datei (JSON).

## 1. Einrichten

Schritte 1, 3 und 4 aus [einrichtung.md](einrichtung.md): `einstellungen.json` mit deinem Datenordner anlegen,
`python3 kataloge_laden.py` ausführen.

## 2. Übungen finden

```sh
python3 garmin_upload.py --suche SQUAT
python3 garmin_upload.py --suche PUSH_UP
```

Jede Zeile zeigt einen Katalogschlüssel `KATEGORIE/NAME`, z. B. `SQUAT/GOBLET_SQUAT`. Mit Schlüssel kennt Garmin die
Übung samt Muskelgruppen, ohne Schlüssel bleibt der Schritt reiner Text.

## 3. Plan-Datei schreiben

`mein_plan.json`, z. B. im Datenordner:

```json
{
 "workouts": [
  {
   "name": "Kraft A",
   "date": "2030-01-07",
   "blocks": [
    {"name": "Goblet Squat", "sets": 3, "reps": 10, "rest": 90, "kg": 16, "garmin": "SQUAT/GOBLET_SQUAT"},
    {"name": "Liegestütz", "sets": 3, "reps": 12, "rest": 60, "garmin": "PUSH_UP/PUSH_UP"},
    {"name": "Unterarmstütz", "sets": 2, "hold": 45, "rest": 45, "garmin": "PLANK/PLANK"}
   ]
  }
 ]
}
```

Ohne `warmup` braucht es keine `aufwaermen.json`. Alle Felder: [plan-format.md](plan-format.md).

## 4. Prüfen, hochladen, einplanen

```sh
python3 garmin_upload.py mein_plan.json --trocken   # offline: prüft Felder und Schlüssel, schreibt mein_plan.garmin.json
python3 garmin_upload.py mein_plan.json --planen    # anlegen und am Datum in den Kalender (Login beim ersten Mal)
```

Dann die Uhr synchronisieren. Das Workout heißt in Connect „Kraft A ·S“ (das Suffix markiert Workouts dieses Skripts).

## 5. Ändern

Plan-Datei ändern und wieder mit `--planen` hochladen. Das Workout wird aktualisiert (gleiche ID), Termine ab heute
mit geändertem Inhalt werden neu gesetzt, damit die Uhr die neue Fassung lädt.
**Nicht umbenennen**, sonst entsteht ein zweites Workout (siehe [fehlerbehebung.md](fehlerbehebung.md)).

## Wie es weitergeht

- Eine Datei je Woche (`p1_w1.json`, `p1_w2.json` …) und Namen mit Phase und Woche (`P1 W1 Kraft A`) machen
  `--aufraeumen` und das Tagebuch einfach.
- Wiederkehrendes Aufwärmen: `aufwaermen.json` und `"warmup": "standard"`.
- Mehrere Wochen mit Progression und Deload ohne JSON: Kurzplan bzw. Assistent ([kurzplan.md](kurzplan.md)).
- Ganzer Plan aus einem Kalender: [ics-format.md](ics-format.md). Der Konverter ist auf eine bestimmte Schreibweise
  und Planstruktur zugeschnitten ([grenzen.md](grenzen.md)), für Einsteiger ist die Plan-Datei von Hand einfacher.
- Tagebuch: [tagebuch.md](tagebuch.md).
