# Plan-Format (Plan-JSON)

*[English version](plan-format.en.md)*

Eine Plan-Datei beschreibt die Workouts einer Woche (oder eines beliebigen Zeitraums). Sie ist die **Schnittstelle**
zwischen Plan und Uhr: `ics_zu_wochen.py` erzeugt sie, `garmin_upload.py` lädt sie zu Garmin, `tagebuch.py` baut
daraus das Tagebuch. Ein Uploader für eine andere Plattform liest dieselben Dateien (siehe [weitere-uhren.md](weitere-uhren.md)).
Du kannst Plan-Dateien auch von Hand schreiben, bequemer mit dem Assistenten bzw. als Kurzplan
([kurzplan.md](kurzplan.md)). Ein vollständiges Beispiel: [beispiel/plan_beispiel.json](../beispiel/plan_beispiel.json).

```json
{
 "_info": "freier Text",
 "zeitraum": ["2030-01-07", "2030-01-13"],
 "seitenpause": 15,
 "workouts": [
  {
   "name": "P1 W1 Oberkörper A",
   "sport": "kraft",
   "date": ["2030-01-07"],
   "description": "Text im Workout (max. 1000 Zeichen)",
   "warmup": "standard",
   "blocks": [
    {"name": "Klimmzug", "sets": 5, "reps": [5, 4, 4, 4, 4], "rest": 120,
     "note": "RIR 3", "garmin": "PULL_UP/NEUTRAL_GRIP_PULL_UP"},
    {"name": "Bulgarian Split Squat", "sets": 4, "reps": 8, "rest": 120, "sides": ["rechts", "links"],
     "kg": 20, "note": "2 × 10 kg · 8–12 je Seite", "garmin": "LUNGE/DUMBBELL_BULGARIAN_SPLIT_SQUAT"},
    {"name": "L-Sit", "sets": 6, "hold": 10, "rest": 60, "garmin": "CORE/L_SIT"}
   ],
   "cooldown": "Text für den Cool-down-Schritt"
  },
  {
   "name": "P1 W1 Ausdauer locker",
   "sport": "rad_indoor",
   "date": "2030-01-09",
   "warmup": {"text": "Einfahren locker", "time": 600, "puls": [110, 125]},
   "blocks": [{"name": "locker", "sets": 1, "hold": 1500, "puls": [110, 125]}]
  }
 ]
}
```

## Datei

| Feld | Bedeutung |
| --- | --- |
| `workouts` | Liste der Workouts (Pflicht) |
| `zeitraum` | `[von, bis]`: Nur in diesem Zeitraum fasst `garmin_upload.py --planen` Termine an. Ohne Angabe gilt erstes bis letztes Datum der Datei |
| `seitenpause` | Sekunden Pause zwischen den Seiten eines Blocks mit `sides` (je Block mit `side_rest` überschreibbar) |
| `_info`, `_hinweis` | freier Text, wird nicht ausgewertet |
| `_quelle` | Name der Kurzplan-Datei, aus der die Datei erzeugt wurde (Schutz vor Überschreiben, [kurzplan.md](kurzplan.md)) |

## Workout

| Feld | Bedeutung |
| --- | --- |
| `name` | Name in Garmin Connect (das Skript hängt ` ·S` an, um eigene Workouts zu erkennen). Muss über alle Plan-Dateien eindeutig sein. Gleicher Name in mehreren Dateien = dasselbe Workout (dann auch gleicher Inhalt) |
| `sport` | `kraft` (Standard), `yoga`, `cardio`, `rad_indoor` (Garmin-Sportart Radfahren; drinnen oder draußen wählt man beim Start auf der Uhr) |
| `date` | ein Datum `"JJJJ-MM-TT"` oder eine Liste. Ohne Datum nur in die Bibliothek (und nicht im Tagebuch). Termine werden an jedem Datum eingetragen, auch in der Vergangenheit |
| `description` | Beschreibung, höchstens 1000 Zeichen (Garmin kürzt) |
| `warmup` | `"standard"` = Aufwärmen aus `aufwaermen.json` (Oberkörper oder Unterkörper nach dem Namen), `"oberkoerper"`/`"unterkoerper"` erzwingt eins · `{"text", "time", "puls"?}` = Countdown in Sekunden, optional mit Puls-Ziel · Text = Schritt bis zur Runden-Taste |
| `rampe` | Aufwärmsätze der ersten Hauptübung (nur bei Standard-Aufwärmen): Liste von Wiederholungen `[1, 2]`, `{"hold": [5, 10]}` in Sekunden, `false` = keine. Ohne Angabe: Oberkörper 1 und 2 Wdh. (bei `hold`: ⅓ und ⅔ der Haltezeit), Unterkörper 1 leichter Satz (bei `hold`: volle Zeit). 60 s Pause zwischen den Aufwärmsätzen, vor Satz 1 die Satzpause, höchstens 120 s (bei `lap` die volle Pause) |
| `blocks` | Übungen in Reihenfolge (Pflicht) |
| `cooldown` | Text, Schritt bis zur Runden-Taste |
| `in_garmin` | `false` = steht im Plan und im Tagebuch, kommt aber nicht nach Garmin (vorhandene Termine im Zeitraum werden entfernt) |

## Block

Genau eins von `reps`, `hold`, `lap`.

| Feld | Bedeutung |
| --- | --- |
| `name` | Name auf der Uhr |
| `sets` | Sätze (praktisch Pflicht); bei 1 ohne Wiederholungsgruppe |
| `reps` | Wiederholungen; als Liste (`[5, 4, 4, 4, 4]`) eine Pyramide, dann muss `sets` der Länge entsprechen |
| `hold` | Sekunden (Countdown) |
| `lap` | `true` = Stoppuhr bis zur Runden-Taste; die Dauer jedes Versuchs wird gespeichert |
| `rest` | Pause nach jedem Satz in Sekunden. Bei `rad_indoor` ist sie „Erholung“ (locker weiterfahren) |
| `sides` | z. B. `["rechts", "links"]`: je Satz ein Schritt pro Seite. Die Werte sind frei und erscheinen nur auf der Uhr |
| `side_rest` | Pause zwischen den Seiten, überschreibt `seitenpause` |
| `note` | erscheint auf der Uhr hinter dem Namen (Schritt-Notiz, max. 500 Zeichen) |
| `kg` | Gewicht je Arbeitssatz in Garmins Gewichtsfeld (nicht bei Aufwärmsätzen) |
| `puls` | Puls-Ziel des Schritts `[unten, oben]` in Schlägen pro Minute, ganze Zahlen 40–220. Pausen bleiben ohne Ziel |
| `vor_hauptteil` | `true` = Block gehört vor den Hauptteil (z. B. Athletik); die Aufwärmsätze kommen danach |
| `garmin` | Katalogschlüssel `KATEGORIE/NAME` (suchen mit `garmin_upload.py --suche`). Über ihn kennen Uhr und Connect die Übung samt Muskelgruppen (Haupt- und Hilfsmuskeln, Muskelkarte). Fehlt er, ist der Schritt reiner Text ohne Muskelgruppen und ohne Zuordnung in der Aktivität (Satzliste, Statistik je Übung). Geprüft wird gegen `Exercises.json`, bei Yoga-Workouts gegen `Yoga.json`; Schlüssel aus Mobility/Pilates werden nicht angenommen |

Spannen wie „8–12“ schreibt man als unteren Wert in `reps` und die Spanne in `note`.

## aufwaermen.json

Blöcke im selben Format, je `oberkoerper` und `unterkoerper`. `"warmup": "standard"` wählt `oberkoerper`, wenn der
Workoutname „Oberkörper“, „TEST Zug“ oder „TEST Druck“ enthält, sonst `unterkoerper`. Ein Block mit
`"entfaellt_wenn": "Text"` fällt weg, wenn das Workout einen Block enthält, dessen Name diesen Text enthält.
Reihenfolge im Workout: Aufwärmen → Blöcke mit `vor_hauptteil` → Aufwärmsätze → Hauptteil → Cool-down.

**Aufwärmen als eigenes Workout:** Ein Workout mit `"nur_aufwaermen": true`, `"warmup": "oberkoerper"`/`"unterkoerper"`
und leeren `blocks` besteht nur aus diesem Aufwärmen. Das Kraft-Workout dazu trägt `"aufwaermen_extern": true` und
behält vom Aufwärmen nur Blöcke mit `"im_training": true` (z. B. eine Gleichgewichtsübung mit `entfaellt_wenn`)
und die Aufwärmsätze. `ics_zu_wochen.py` setzt beides, wenn `uebungen.json` → `regel_workouts` „Aufwärmen“ enthält.

## Was `garmin_upload.py` daraus macht

- Schritte vom Typ Aufwärmen, Intervall, Pause/Erholung, Cool-down, Wiederholungsgruppen für Sätze.
- Endbedingung: Wiederholungen, Zeit oder Runden-Taste.
- Puls-Ziel als Garmin-Zieltyp „Herzfrequenz“ mit eigenem Bereich (keine Zone).
- Termine Tag für Tag in der Reihenfolge der Datei. Garmin zeigt die Einträge eines Tages in der Reihenfolge des
  Einplanens.
- `erstellt.json` (im Datenordner) merkt sich ID, Termine und einen Hash des Inhalts je Workout, bei Kurzplänen auch
  die Herkunft (`quelle`). Nicht von Hand ändern.
