# Weitere Uhren / Other watches

Das Plan-JSON ([plan-format.md](plan-format.md), [English](plan-format.en.md)) ist die gemeinsame Schnittstelle.
`garmin_upload.py` ist nur **ein** Uploader dafür. Ein Uploader für Coros, Polar, Suunto, Wear OS, Apple Watch oder
eine andere Plattform liest dieselben Dateien. Plan, Konverter und Tagebuch bleiben gleich.

*The plan JSON is the shared interface; `garmin_upload.py` is just one uploader. An uploader for another platform
reads the same files. Contributions are very welcome. The table below is bilingual.*

## Wie ein Uploader aussehen sollte / What an uploader should do

1. **Eine Datei, ein Name:** `<plattform>_upload.py`, gleiche Optionen wie `garmin_upload.py`, wo sinnvoll:
   `PLAN.json`, `--trocken` (dry run), `--planen` (schedule), `--nur TEXT`, `--loeschen`.
2. **Pfade über `pfade.py`** (Datenordner, Beispielmodus, `pfade.heute()`). Im Beispielmodus ohne `--beispiel`
   nichts ins Konto schreiben: `pfade.garmin_erlaubt(flag)` gilt sinngemäß für jede Plattform.
3. **Eigenes Log** im Datenordner (wie `erstellt.json`): IDs, Termine, Inhalts-Hash. So aktualisiert ein erneuter
   Upload statt Dubletten anzulegen.
4. **`--trocken` ohne Netz und ohne Login**, mit lesbarer Übersicht und dem erzeugten Plattform-JSON zur Ansicht.
5. **Tests** in `tests/` mit `beispiel/plan_beispiel.json`, offline.
6. **Was die Plattform nicht kann**, sauber abbilden und in der Ausgabe nennen, z. B. Puls-Ziel als Text in die Notiz,
   Stoppuhr-Schritt als offene Dauer.

## Pflichtfelder und Abbildung / Required fields and mapping

| Plan-JSON | Bedeutung / meaning | Pflicht / required | Hinweis für Uploader / note |
| --- | --- | --- | --- |
| `workouts[].name` | Name | ja / yes | eindeutig über alle Dateien / unique across files |
| `workouts[].date` | Datum oder Liste / date or list | nein / no | ohne Datum: nur Bibliothek / library only |
| `workouts[].sport` | `kraft` strength, `yoga`, `cardio`, `rad_indoor` cycling | nein (Standard `kraft`) | |
| `workouts[].description` | Text | nein | Länge begrenzen / truncate |
| `workouts[].warmup` | `"standard"` / `{"text","time","puls"}` / Text | nein | `"standard"` → Blöcke aus `aufwaermen.json` |
| `workouts[].blocks[]` | Übungen / exercises | ja | Reihenfolge einhalten / keep order |
| `blocks[].sets` | Sätze / sets | ja | Wiederholungsgruppe / repeat group |
| `blocks[].reps` \| `hold` \| `lap` | Wdh. / Sekunden / Stoppuhr | genau eins / exactly one | `reps` als Liste = Pyramide, ein Schritt je Satz |
| `blocks[].rest` | Pause in s / rest | nein | |
| `blocks[].sides` | Seiten / sides | nein | ein Schritt je Seite / one step per side |
| `blocks[].note` | Notiz / note | nein | |
| `blocks[].kg` | Gewicht / weight | nein | |
| `blocks[].puls` | `[unten, oben]` HR target | nein | sonst als Text / else as text |
| `blocks[].garmin` | Garmin-Katalogschlüssel | nein | eigene Zuordnung je Plattform nötig / map per platform |
| `workouts[].in_garmin` | `false` = nicht auf die Uhr | nein | für alle Plattformen gleich behandeln / treat the same |

Die Übungsschlüssel (`garmin`) sind Garmin-spezifisch. Für eine andere Plattform braucht es eine eigene Zuordnung,
am besten als zusätzliches Feld in `uebungen.json` (z. B. `"coros": "…"`), das der Konverter in den Block übernimmt.
Ein Vorschlag dafür ist willkommen.
