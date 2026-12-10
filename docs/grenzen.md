# Grenzen und Eigenheiten

*[English version](limitations.en.md)*

## Inoffizielle Schnittstelle

Garmin bietet für private Nutzer keine offizielle API zum Anlegen von Workouts. Die Skripte nutzen die
Open-Source-Bibliothek [garminconnect](https://github.com/cyberjunky/python-garminconnect), die die Web-Schnittstelle
von Garmin Connect anspricht. Folgen:

- Garmin kann sie jederzeit ändern, dann scheitern Login oder Upload, bis die Bibliothek nachzieht. Die Version ist in
  `requirements.txt` festgelegt. Bei Problemen zuerst eine neuere Version von `garminconnect` versuchen.
- Zu viele Anfragen in kurzer Zeit können eine Sperre auslösen (HTTP 429). Die Skripte fragen nur das Nötige ab.
- Die Anmeldung läuft mit deinem Garmin-Konto. Tokens liegen lokal im Token-Ordner, das Passwort wird nicht gespeichert.

## Was die Uhr kann

- **Kalender und „Meine Trainings“ sind getrennt.** Die Uhr lädt geplante Trainings für etwa die nächsten 4 Wochen in
  einen eigenen Kalenderbereich. „Meine Trainings“ (gespeicherte Workouts) hat je nach Modell nur etwa 24 Plätze, der
  Kalender braucht diese Plätze nicht.
- **Geänderte Workouts** holt die Uhr nur über einen **neuen Termin** nach, ein Update in Connect allein reicht nicht.
  `garmin_upload.py --planen` setzt die Termine dafür selbst neu.
- **Reihenfolge am Tag** = Reihenfolge des Einplanens. Das Skript plant Tag für Tag in der Reihenfolge der Plan-Datei.
- **Puls-Ziele steuern keinen Smart-Trainer.** Für den ERG-Modus (Watt-Vorgabe) bräuchte es Watt-Ziele, die das
  Plan-Format noch nicht hat. Puls-Ziele erzeugen Hinweise auf der Uhr, den Widerstand stellt man selbst ein.
- **Keine Indoor-Rad-Sportart für Workouts:** Garmin kennt für Workouts nur „Radfahren“. Drinnen oder draußen wählt
  man beim Start auf der Uhr.
- **Wiederholungen zählen:** Bei Übungen mit Körpergewicht zählt die Uhr Wiederholungen oft ungenau. Werte aus dem
  Training nicht ungeprüft auswerten.
- **Textlängen:** Beschreibung höchstens 1000 Zeichen, Schritt-Notiz 500 (der Konverter warnt, Garmin kürzt).
- **Muskelgruppen:** Schritte mit Katalogschlüssel (`garmin`) tragen Garmins Haupt- und Hilfsmuskeln, die Connect und
  (je nach Modell) die Uhr als Muskelkarte zeigen. Schritte ohne Schlüssel sind reiner Text.

## Der ICS-Konverter ist auf ein Plan-Schema zugeschnitten

`ics_zu_wochen.py` entstand für einen bestimmten Plan und setzt dessen Aufbau um. Wer einen anders aufgebauten Plan
hat, nimmt besser den Assistenten bzw. einen Kurzplan ([kurzplan.md](kurzplan.md)), schreibt Plan-Dateien von Hand
([erster-plan.md](erster-plan.md)) oder passt `uebungen.json` an.

| Annahme | Anpassen |
| --- | --- |
| Termin-Titel `P<Phase> W<Woche> <Name> \| … \| <Dauer>`, eine Phase je Datei | nicht abschaltbar |
| Beschreibung in Abschnitten mit festen Kopfzeilen und Dosierungen wie `4 × 8–12` | nicht abschaltbar, Schreibweise in [ics-format.md](ics-format.md) |
| Nach jedem Krafttag ein eigenes Workout „Yin Cool Down“, Kraft-Workouts ohne Cool-down-Schritt | `"Yin Cool Down"` aus `regel_workouts` entfernen: dann kein Extra-Workout, Kraft-Workouts behalten ihren Cool-down |
| Ein Beschwerde-Block (z. B. Reha) wird aus dem Training gelöst und eigenes Workout | nur aktiv, wenn die ICS solche Blöcke enthält; Wörter in `beschwerde` |
| Ausdauer-Termine je Wochentag (`Mi`, `Sa`) mit Texten aus `ausdauer` | Einträge in `ausdauer` anpassen |
| Feste Reihenfolge am Tag: Handstand, Gehen, Yoga, Aufwärmen, Kraft, Beschwerde-Block, Yin Cool Down, Ausdauer, Yin | nicht abschaltbar |
| Aufwärmen im Kraft-Workout | `"Aufwärmen"` in `regel_workouts` eintragen: eigenes Workout vor dem Kraft-Workout |
| Testwerte: ausgewertet werden nur `klimmzug_max`, `lsit_max` und die Beschwerde | andere Testwerte werden nur gespeichert |
| Aufwärmen „Oberkörper“/„Unterkörper“ nach deutschen Wörtern im Workout-Namen | `"warmup": "oberkoerper"`/`"unterkoerper"` in der Plan-Datei |

## Was die Skripte nicht tun

- Sie prüfen nicht, ob ein Plan für dich sinnvoll oder sicher ist.
- Der Konverter versteht nur die beschriebene ICS-Schreibweise ([ics-format.md](ics-format.md)), keinen beliebigen Text.
- Den Tageszustand (z. B. Schmerz heute) entscheiden sie nie. Solche Bedingungen stehen vorn in der Notiz.
- Mitteilungen bei Fehlern im täglichen Lauf gibt es nur auf macOS. Auf anderen Systemen steht der Fehler nur im Log.
- `--aufraeumen` und `--loeschen` löschen Workouts in deinem Garmin-Konto. `--aufraeumen` erst mit `--trocken`;
  `--loeschen` hat keinen Trockenlauf und entfernt sofort alles, was in `erstellt.json` steht.
