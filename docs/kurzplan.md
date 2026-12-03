# Kurzplan und Assistent

*[English version](kurzplan.en.md)*

Ein **Kurzplan** ist ein Trainingsplan als Textdatei (`.plan.txt`): ein Kopf, je Workout eine Überschrift, je Übung
eine Zeile. `kurzplan.py` macht daraus die Plan-Dateien `k<N>_w<W>.json` (Format: [plan-format.md](plan-format.md)),
mit Progression und Deload über alle Wochen. Der **Assistent** (`assistent.py`) fragt alles im Terminal ab und
schreibt genau diese Datei.

```sh
python3 assistent.py                                  # neuer Plan, Schritt für Schritt
python3 assistent.py --laden mein.plan.txt            # Übungen zu einem vorhandenen Plan hinzufügen
python3 kurzplan.py mein.plan.txt --vorschau          # Werte je Woche und Muskelgruppen, schreibt nichts
python3 kurzplan.py mein.plan.txt --trocken           # k1_w1.json … erzeugen und offline prüfen
python3 kurzplan.py mein.plan.txt --planen            # dazu hochladen und einplanen
python3 kurzplan.py beispiel/kurzplan_beispiel.plan.txt --vorschau   # das Beispiel (Beispielmodus)
```

## Beispiel

```
Tage: Mo,Mi,Fr | Wochen: 6 | Start: 2030-01-07 | Phase: 1
Deload: W4 -10%

## Kraft A (Mo,Fr)
Aufwärmen: standard
Goblet-Kniebeuge [SQUAT/GOBLET_SQUAT] 3x10 @16kg P90 | +2,5kg/Woche bis 24
Liegestütze 3x8-12 P60 | +1 Wdh/Woche
Unterarmstütz 3x45s P30 | +5s/Woche
Bulgarische Split-Kniebeuge mit Kurzhanteln 3x8 @2x10kg P90 je Seite "langsam runter" | +1kg/2 Wochen

## Ausdauer locker (Mi) [cardio]
Locker 1x30min Puls 110-125
```

## Kopf und Deload

| Teil | Bedeutung |
| --- | --- |
| `Tage: Mo,Mi,Fr` | Trainingstage (`Mo Di Mi Do Fr Sa So`) |
| `Wochen: 6` | Anzahl Wochen |
| `Start: 2030-01-07` | Montag der ersten Woche |
| `Phase: 1` | Plan-Nummer: Workouts heißen `K1 W1 Kraft A`, Dateien `k1_w1.json` |
| `Seitenpause: 15s` | optional, Pause zwischen den Seiten (Standard 15 s) |
| `Runden: 2,5kg` | optional, Gewichtsschritt beim Abrunden im Deload (Standard 2,5 kg) |
| `Deload: W4 -10%` | in Woche 4 Werte der Vorwoche minus 10 % |
| `Deload: W4,W8 Sätze -1` | in diesen Wochen je Übung ein Satz weniger |

Deload in Prozent:
- **Gewicht:** Prozent abziehen, dann auf `Runden` abrunden.
- **Wiederholungen:** abrunden, mindestens 1.
- **Haltezeit:** auf 5 s abrunden, mindestens 5 s.
- **Stoppuhr:** bleibt.
- **Pyramide:** jede Stufe einzeln.

Deload gilt nur für Kraft-Workouts (Cardio, Rad und Yoga bleiben). Die Deload-Woche zählt nicht als
Progressionswoche: Danach geht es einen Schritt über der Woche vor dem Deload weiter (die Progression pausiert).

## Workouts

`## Name (Tage) [Sportart]`. Die Tage müssen im Kopf stehen. Gibt kein Workout Tage an, bekommt jedes Workout der
Reihe nach einen Kopf-Tag (dann gleich viele Workouts wie Tage). Sportart: `kraft` (Standard), `yoga`, `cardio`,
`rad_indoor`. Zwei Workouts am selben Tag kommen in der Reihenfolge der Datei in den Kalender.

Optionale Zeilen direkt unter der Überschrift:

| Zeile | Bedeutung |
| --- | --- |
| `Beschreibung: Text` | Text im Workout |
| `Aufwärmen: standard` | `standard`, `oberkoerper`, `unterkoerper` (aus `aufwaermen.json`), `10min Einfahren Puls 100-120` (Countdown) oder Text |
| `Rampe: 1-2` | Aufwärmsätze der ersten Übung: `1-2` Wdh., `5s-10s` Haltezeit, `aus` |
| `Cool-down: Text` | Schritt bis zur Runden-Taste |

## Übungszeilen

```
Name [KAT/NAME] Dosis Zusätze "Notiz" | Progression | Progression
```

| Teil | Beispiele | Wirkung |
| --- | --- | --- |
| Name | `Goblet-Kniebeuge` | Name auf der Uhr; über ihn wird die Garmin-Übung gesucht |
| `[KAT/NAME]` | `[SQUAT/GOBLET_SQUAT]` | Garmin-Schlüssel ausdrücklich (hat Vorrang) |
| Dosis | `3x10`, `3x8-12`, `3x45s`, `2x1:30`, `1x30min`, `3xStoppuhr`, `5-4-4-4-4` | Sätze × Wdh. (Spanne: unterer Wert, Spanne in die Notiz), Haltezeit, Stoppuhr, Pyramide |
| Gewicht | `@16kg`, `@2,5kg`, `@2x10kg`, `@Weste` | Gewicht (auch `@16 kg`); `2x10kg` = zwei Hanteln (Garmin bekommt 20 kg, Notiz „2 × 10 kg“); Text wie `@Weste` nur als Notiz |
| Pause | `P90`, `P2min` | Pause nach jedem Satz |
| Seiten | `je Seite`, `Seitenpause 20s` | je Satz rechts und links, Wdh. gelten je Seite |
| Puls | `Puls 110-125` | Puls-Ziel des Schritts |
| `vorab` | | Block vor die Aufwärmsätze (z. B. Athletik) |
| `"Notiz"` | `"langsam runter"` | erscheint auf der Uhr; darf `|` und `@` enthalten, `\"` für ein Anführungszeichen |

Die Zusätze stehen **hinter** der Dosis; `Kniebeuge @16kg 3x10` ist ein Fehler. Ein Name, der auf eine Ziffer
endet, braucht einen Doppelpunkt vor der Dosis: `90/90 Wechsel: 2x6`. Werte müssen mindestens 1 sein, `bis` darf
nicht unter dem Startwert liegen. Kommentare: Zeilen, die mit `# ` beginnen.

### Progression

| Schreibweise | Wirkung |
| --- | --- |
| `+2,5kg/Woche` | jede Woche 2,5 kg mehr (bei `@2x10kg` **je Hantel**) |
| `+2,5kg/Woche bis 30` | höchstens 30 kg (bei Hanteln je Hantel) |
| `+1 Wdh/Woche` | jede Woche eine Wiederholung mehr; bei einer Spanne `8-12` endet sie bei 12 |
| `+5s/Woche` | Haltezeit |
| `+1 Satz/2 Wochen` | alle zwei Wochen ein Satz mehr |

### Garmin-Übung finden

So ordnet `kurzplan.py` (und der Assistent) einen Namen zu:
1. `[KAT/NAME]`, wenn angegeben.
2. Genauer Name (Groß-/Kleinschreibung, Umlaute, Bindestriche egal) aus Garmins deutschen oder englischen
   Übungsnamen oder aus `uebungen.json`.
3. Ein eindeutiges Teilwort („pistol“).
4. Sonst Fehler „mehrdeutig“ mit Vorschlägen, oder (kein Treffer) ein reiner Textschritt ohne Muskelgruppen.

Garmins Namen lädt `python3 kataloge_laden.py`. Suchen: `python3 katalog.py kniebeuge` oder
`python3 garmin_upload.py --suche kniebeuge`. `--eintragen` schreibt gefundene Schlüssel in die Datei, dann bleibt
die Zuordnung fest.

## Vorschau und Muskelgruppen

`--vorschau` zeigt je Übung die Werte jeder Woche (`*` = Deload) und je Woche die Arbeitssätze pro Muskelgruppe,
Haupt- und Hilfsmuskeln getrennt (aus Garmins Katalog). Ein Satz „je Seite“ zählt einmal, Aufwärmen zählt nicht.

## Namensraum K und Schutz vor Überschreiben

Kurzpläne heißen `K<N> W<W> …`, ICS-Phasen `P<N> W<W> …`. Beide stören sich nicht.
- **Abbruch bei Fremdnamen:** `kurzplan.py` bricht ab, bevor es etwas schreibt, wenn eine `k<N>_w*.json` oder ein
  Workout mit gleichem Namen in Garmin (`erstellt.json`) aus einer **anderen** Kurzplan-Datei stammt. Die Herkunft
  ist der vollständige Pfad der Datei (`_quelle` bzw. `quelle`). Dann eine andere Plan-Nummer wählen. Wer die
  eigene Datei verschoben oder umbenannt hat: `--uebernehmen`.
- **Gleiche Datei:** braucht `--ueberschreiben`. `--wochen 1,2` erzeugt nur diese Wochen.
- **Tagebuch:** `python3 tagebuch.py --phase K1 1 2` (Einträge unter `phasen` → `"K1"` sind optional).
- **Aufräumen:** `garmin_upload.py --aufraeumen k1_w*[0-9].json --trocken` löscht nur Workouts derselben
  Kurzplan-Datei und nur aus den Wochen, deren Dateien übergeben sind.

## Assistent

Der Assistent fragt:
1. Tage, Wochen, Start, Plan-Nummer, Deload
2. je Workout Name, Tage, Sportart, Aufwärmen
3. je Übung Suche, Auswahl aus Treffern (mit Muskelgruppen), Dosierung in der Schreibweise oben

Jede Eingabe wird sofort geprüft. Danach zeigt er die Vorschau, speichert die `.plan.txt` und bietet an, die
Wochen zu erzeugen und offline zu prüfen, dann hochzuladen. Mit `pip install questionary` gibt es Vorschläge beim
Tippen, ohne geht es mit nummerierten Listen. Abbrechen mit Strg+C.

## Englisch

Alle Schlüsselwörter gehen auch englisch: `Days: Mon,Wed,Fri | Weeks: 6 | Start: … | Plan: 1`, `Deload: W4 sets -1`,
`Warm-up: upper|lower|standard`, `Ramp: off`, `Description:`, `each side`, `Side rest`, `HR 110-125`, `rest 90`,
`stopwatch`, `before`, `+1 rep/week until 12`, `+1 set/2 weeks`, Sportart `strength`/`cycling`. Das erste
Kopf-Schlüsselwort bestimmt die Sprache, in der die Datei wieder geschrieben wird.

## Normalform

`--eintragen` und der Assistent schreiben die Datei in einer festen Form:
- Kopf-Tage in Wochenreihenfolge
- Dezimalkomma (englisch: Punkt)
- `x` statt `×`
- Zusätze in der Reihenfolge `@`, `P`, Seite, Seitenpause, Puls, vorab, Notiz

Kommentare (`# …`) bleiben dabei nicht erhalten.
