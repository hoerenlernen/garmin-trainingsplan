# Beispiel: kein Trainingsplan für dich

Alles in diesem Ordner ist ein **gekürzter, bereinigter Auszug** aus einem Plan, der für **eine** Person geschrieben
wurde: mit ihren Werten, Einschränkungen und Zielen. Er zeigt die Formate und dient als Testgrundlage.
**Trainiere nicht danach.** Erstelle deinen eigenen Plan, am besten mit Trainer, Physiotherapeutin oder Arzt.

| Datei | Inhalt |
| --- | --- |
| `phase1_beispiel.ics`, `phase2_beispiel.ics` | Je Woche 1 und 2 einer Phase plus INFO-Termin, Jahr 2030. Jede Beschreibung beginnt mit „BEISPIEL – …“ |
| `uebungen.json` | Zuordnung ICS → Plan-Format für diese ICS (Übungen, Termin-Arten, Regeln) |
| `aufwaermen.json` | Standard-Aufwärmen für Ober- und Unterkörper |
| `tagebuch.json` | Tagebuch-Konfiguration mit erfundenen Werten |
| `plan_beispiel.json` | Plan-Datei für Woche 1, erzeugt aus `phase1_beispiel.ics` (die Tests prüfen, dass sie dazu passt) |
| `kurzplan_beispiel.plan.txt` | Kurzplan (Schreibweise für Assistent und `kurzplan.py`), erfundene Werte |
| `katalog_auszug/` | winziger Auszug aus Garmins Übungskatalogen (Schlüssel und Muskelgruppen) und Übungsnamen (`*.properties`), nur was das Beispiel braucht, für Tests ohne Netz. Quelle: `connect.garmin.com/web-data/exercises/` und `/web-translations/exercise_types/`; die Daten gehören Garmin |

Ausprobieren, ohne etwas in ein Konto zu laden (ohne `einstellungen.json` läuft alles im Beispielmodus):

```sh
python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ueberschreiben
python3 ics_zu_wochen.py beispiel/phase2_beispiel.ics --ueberschreiben --ohne-testwerte
python3 tagebuch.py --phase 1 1
python3 garmin_upload.py beispiel/plan_beispiel.json --trocken
python3 kurzplan.py beispiel/kurzplan_beispiel.plan.txt --vorschau
```

Die Ausgaben landen in `<tmp>/garmin-trainingsplan-beispiel/` (`plaene/`, `tagebuch/`), die Skripte nennen den Ordner.
Normal und kein Fehler: `Hinweis: P1 W1: zwei verschiedene 'P1 W1 Ausdauer locker' – zweites heißt '… (Sa)'` und in
Phase 2 `… 3 × 10 erreicht? → nein (nicht interaktiv, nicht gespeichert)`. Gibt es schon eine `einstellungen.json`,
`GARMIN_PLAN_BEISPIEL=1` davorsetzen, sonst schreiben die Befehle in deine eigenen Ordner.

Pulsbereiche, Gewichte und Wiederholungen hier sind Beispielwerte. Sie passen zu niemandem automatisch.
