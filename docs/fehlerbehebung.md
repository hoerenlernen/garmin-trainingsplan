# Fehlerbehebung

*[English version](troubleshooting.en.md)*

## Anmeldung

| Problem | Lösung |
| --- | --- |
| Erster Login fragt nach MFA-Code | Code aus der Garmin-Mail bzw. Authenticator-App eingeben. Danach liegen Tokens im Token-Ordner, weitere Läufe brauchen kein Passwort. |
| `Garmin-Token ungültig oder abgelaufen … einmal von Hand ausführen` bzw. `keine Garmin-Tokens …` | Kommt aus `--nicht-interaktiv` (launchd/cron). Das Skript einmal im Terminal ohne diese Option starten, es fragt dann nach Passwort und MFA. |
| HTTP 429 / „Too Many Requests“ | Garmin bremst zu viele Anfragen. Eine Weile (Stunden) warten, nicht in einer Schleife neu starten. |
| Login scheitert plötzlich, obwohl er lief | Garmin hat vermutlich die Anmeldung geändert. Neuere Version von `garminconnect` versuchen (`pip install -U garminconnect`), siehe [grenzen.md](grenzen.md). |
| Komplett neu anmelden | Token-Ordner (`~/.garminconnect-trainingsplan` bzw. `token`) löschen, dann einmal von Hand ausführen. |

## Uhr und Kalender

| Problem | Lösung |
| --- | --- |
| Uhr zeigt die alte Fassung eines geänderten Workouts | Die Uhr lädt Änderungen nur über einen **neuen Termin**. Immer mit `--planen` hochladen; das Skript setzt die betroffenen Termine ab heute neu. Notfalls `--planen --neu-planen`. |
| Workout doppelt in Connect nach Umbenennen | Ein neuer Name ist ein neues Workout. Danach `garmin_upload.py --aufraeumen <alle Dateien der Phase> --trocken` ansehen, dann ohne `--trocken`. |
| Auf der Uhr fehlen Workouts unter „Meine Trainings“ | „Meine Trainings“ hat je nach Modell nur etwa 24 Plätze, der Kalenderbereich ist davon getrennt. Workouts, die nicht auf die Uhr müssen, mit `"in_garmin": false` markieren; gleiche Workouts über Wochen gleich benennen (eins statt vieler). |
| Reihenfolge am Tag stimmt nicht | Garmin zeigt die Reihenfolge des Einplanens. Reihenfolge in der Plan-Datei ändern und `--planen --neu-planen`. |
| Termine in der Vergangenheit | Neue Termine werden an jedem Datum eingetragen, auch in der Vergangenheit. Neu gesetzt wegen geänderten Inhalts werden nur Termine ab heute. |

## Meldungen der Skripte

| Meldung | Bedeutung |
| --- | --- |
| `BEISPIELMODUS …` (stderr) | Keine `einstellungen.json` gefunden, es wird nur das Beispiel gelesen. Siehe [einrichtung.md](einrichtung.md#2-beispielmodus). |
| `Abbruch: Beispielmodus ohne --beispiel …` | Im Beispielmodus greift kein Skript ohne `--beispiel` auf dein Konto zu. Für eigene Daten `einstellungen.json` anlegen. |
| `Einstellungen nicht gefunden: …` / `Eintrag 'daten' fehlt` | `GARMIN_PLAN_EINSTELLUNGEN` zeigt ins Leere bzw. `daten` fehlt in der Datei. |
| `Katalog fehlt: …` | `python3 kataloge_laden.py` ausführen ([einrichtung.md](einrichtung.md#4-garmins-übungskataloge)). |
| `… gibt es nicht im Katalog` | Schlüssel falsch geschrieben oder aus Mobility/Pilates. Mit `--suche` den richtigen finden. |
| `Plan-Datei fehlerhaft: …` | Liste der Feldfehler (z. B. `reps` und `hold` zugleich, Pyramide passt nicht zu `sets`, `warmup 'standard'` ohne `aufwaermen.json`, Puls nicht `[unten, oben]` als ganze Zahlen 40–220). |
| `Nichts gefunden für '…'` | `--suche` ohne Treffer. Im Beispielmodus gibt es nur einen kleinen Katalogauszug. |
| `uebungen.json fehlt` / `tagebuch.json fehlt` | Vorlage aus `beispiel/` in den Datenordner kopieren und anpassen. |
| `'…' ist mehrdeutig: …` (Kurzplan) | Mehrere Garmin-Übungen passen. Genauer schreiben (Vorschlag übernehmen) oder `[KAT/NAME]` angeben. |
| `… nicht im Katalog – wird reiner Textschritt` | Kein Treffer: Der Schritt kommt ohne Garmin-Übung und ohne Muskelgruppen auf die Uhr. `python3 katalog.py BEGRIFF` sucht. |
| `Abbruch, nichts geschrieben: … stammt aus …` / `… gibt es schon in Garmin` | Ein anderer Kurzplan nutzt dieselbe Plan-Nummer. Im Kopf eine andere `Phase:` wählen. |
| `Zeile N: …` (Kurzplan) | Die Zeile passt nicht zur Schreibweise in [kurzplan.md](kurzplan.md). |
| `Termin-Art unbekannt (uebungen.json 'termine')` | Der Konverter kennt den Termin-Namen nicht: Eintrag in `termine` ergänzen ([ics-format.md](ics-format.md)). |
| `… Meldungen (diese Workouts fehlen)` | Der Konverter hat Zeilen nicht verstanden; diese Workouts fehlen in der Ausgabe. Zeilen anpassen oder `uebungen.json` ergänzen. |
| `… Dateien gibt es schon …, nicht überschrieben` | Mit `--ueberschreiben` ersetzen. |
| `tagebuch.json: keine Einträge für Phase N` | In `tagebuch.json` unter `phasen` einen Block für diese Phase anlegen. |
| `unerwarteter Kopf oder Trennzeichen – nicht angefasst` | Ein Tagebuch wurde mit anderem Trennzeichen oder Kopf gespeichert. Als CSV mit `;` und UTF-8 speichern. |
| `matplotlib fehlt: Wochen-Chart übersprungen` | `pip install -r requirements.txt`. Tagebuch und TSV werden trotzdem geschrieben. |

## Exit-Codes

| Skript | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `garmin_upload.py` | ok | Plan-, Katalog- oder Anmeldefehler | falscher Aufruf (argparse) |
| `ics_zu_wochen.py` | ok | Abbruch (z. B. Rückfrage mit „nein“ beantwortet, `uebungen.json` fehlerhaft) | Meldungen: Workouts fehlen oder Dateien nicht überschrieben |
| `tagebuch.py` | ok | Plan-Datei, Phase oder `tagebuch.json` fehlt | falscher Aufruf |
| `garmin_tageswerte.py` | ok | jeder Fehler (steht im Log, auf macOS auch als Mitteilung) | falscher Aufruf |
| `wochen_vergleich.py` | keine Abweichung | Abweichungen | falscher Aufruf |

## Täglicher Lauf (launchd)

Erst `garmin_tageswerte.log`, dann `garmin_tageswerte.err.log` ansehen. Fehler, bevor das Skript läuft (kaputte
Einstellungen, fehlende Ordnerrechte unter `~/Documents`), stehen nur im `err.log`. Details:
[einrichtung.md](einrichtung.md#6-täglicher-lauf-optional).
