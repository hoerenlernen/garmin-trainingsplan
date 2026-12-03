# Weitere Uhren

*[English version](other-watches.en.md)*

Das Plan-JSON ([plan-format.md](plan-format.md)) ist die gemeinsame Schnittstelle. `garmin_upload.py` ist nur
**ein** Uploader dafür. Ein Uploader für Coros, Polar, Suunto, Wear OS, Apple Watch oder eine andere Plattform liest
dieselben Dateien. Plan, Konverter und Tagebuch bleiben gleich. Beiträge sind sehr willkommen
([CONTRIBUTING.md](../CONTRIBUTING.md)). Eine Code-Skizze steht in der [englischen Fassung](other-watches.en.md).

## Wie ein Uploader aussehen sollte

1. **Eine Datei, ein Name:** `<plattform>_upload.py`, gleiche Optionen wie `garmin_upload.py`, wo sinnvoll:
   `PLAN.json`, `--trocken`, `--planen`, `--nur TEXT`, `--loeschen`, `--beispiel`.
2. **Pfade über `pfade.py`** (Datenordner, Beispielmodus, `pfade.heute()`). Im Beispielmodus ohne `--beispiel`
   nichts ins Konto schreiben: `pfade.garmin_erlaubt(flag)` vor dem Anmelden aufrufen.
3. **Eigenes Log** im Datenordner (wie `erstellt.json`): IDs, Termine, Inhalts-Hash. So aktualisiert ein erneuter
   Upload statt Dubletten anzulegen.
4. **`--trocken` ohne Netz und ohne Login**, mit lesbarer Übersicht und dem erzeugten Plattform-JSON zur Ansicht.
5. **Tests** in `tests/` mit `beispiel/plan_beispiel.json`, offline.
6. **Was die Plattform nicht kann**, sauber abbilden und in der Ausgabe nennen, z. B. Puls-Ziel als Text in die Notiz,
   Stoppuhr-Schritt als offene Dauer.

## Schrittfolge eines Workouts

So baut `garmin_upload.py` die Schritte; ein anderer Uploader sollte dieselbe Folge erzeugen:

1. **Aufwärmen:** `"warmup": "standard"` → Blöcke aus `aufwaermen.json`: `oberkoerper`, wenn der Name „Oberkörper“,
   „TEST Zug“ oder „TEST Druck“ enthält, sonst `unterkoerper` (oder ausdrücklich `"oberkoerper"`/`"unterkoerper"`).
   Ein Aufwärm-Block mit `entfaellt_wenn` fällt weg, wenn ein Block des Workouts diesen Text im Namen hat.
   `{"text", "time", "puls"?}` = ein Countdown-Schritt, Text = ein Schritt bis zur Runden-Taste.
2. **Blöcke mit `vor_hauptteil: true`** in ihrer Reihenfolge.
3. **Rampe** (nur bei Standard-Aufwärmen, `rampe` ≠ `false`): Aufwärmsätze der ersten Hauptübung, 60 s Pause dazwischen,
   vor Satz 1 die Satzpause (höchstens 120 s, bei `lap` voll). Vorgaben: `rampe` in [plan-format.md](plan-format.md).
4. **Hauptteil:** übrige Blöcke. Je Block `sets` Wiederholungen von: je Eintrag in `sides` ein Arbeitsschritt
   (dazwischen `side_rest` bzw. `seitenpause`), danach `rest`. `reps` als Liste = ein Schritt je Satz (Pyramide).
5. **Cool-down:** `cooldown` als Schritt bis zur Runden-Taste.

`zeitraum` begrenzt, welche Kalendertermine ein Upload anfassen darf. `in_garmin: false` heißt: nicht auf die Uhr,
vorhandene Termine im Zeitraum entfernen.

## Felder und Abbildung

| Plan-JSON | Bedeutung | Pflicht | Hinweis für Uploader |
| --- | --- | --- | --- |
| `zeitraum` | `[von, bis]` | nein | nur dort Termine ändern; Standard: erstes bis letztes Datum |
| `seitenpause` | Pause zwischen Seiten (s) | nein | Standard für alle Blöcke mit `sides` |
| `workouts[].name` | Name | ja | eindeutig über alle Dateien |
| `workouts[].date` | Datum oder Liste | nein | ohne Datum: nur Bibliothek |
| `workouts[].sport` | `kraft`, `yoga`, `cardio`, `rad_indoor` | nein (`kraft`) | |
| `workouts[].description` | Text | nein | Länge begrenzen |
| `workouts[].warmup` | `"standard"`, `"oberkoerper"`, `"unterkoerper"`, `{"text","time","puls"}`, Text | nein | siehe Schrittfolge |
| `workouts[].rampe` | Liste, `{"hold": [...]}`, `false` | nein | siehe Schrittfolge |
| `workouts[].cooldown` | Text | nein | Schritt bis Runden-Taste |
| `workouts[].in_garmin` | `false` = nicht auf die Uhr | nein | auf allen Plattformen gleich behandeln |
| `workouts[].blocks[]` | Übungen | ja | Reihenfolge einhalten |
| `blocks[].sets` | Sätze | praktisch ja | Wiederholungsgruppe |
| `blocks[].reps` \| `hold` \| `lap` | Wdh. / Sekunden / Stoppuhr | genau eins | `reps` als Liste = Pyramide |
| `blocks[].rest` | Pause (s) | nein | bei Rad: Erholung |
| `blocks[].sides`, `side_rest` | Seiten, Pause dazwischen | nein | ein Schritt je Seite |
| `blocks[].vor_hauptteil` | vor die Rampe | nein | |
| `blocks[].note` | Notiz | nein | |
| `blocks[].kg` | Gewicht je Arbeitssatz | nein | |
| `blocks[].puls` | `[unten, oben]` | nein | sonst als Text |
| `blocks[].garmin` | Garmin-Katalogschlüssel | nein | eigene Zuordnung je Plattform nötig |

Die Übungsschlüssel (`garmin`) sind Garmin-spezifisch. Für eine andere Plattform braucht es eine eigene Zuordnung,
am besten als zusätzliches Feld in `uebungen.json` (z. B. `"coros": "…"`), das der Konverter in den Block übernimmt.
Ein Vorschlag dafür ist willkommen.
