# Änderungen

## Unveröffentlicht

- **Aufwärmen als eigenes Workout** (optional, `regel_workouts["Aufwärmen"]` in `uebungen.json`): Der Konverter legt
  je Krafttag „Aufwärmen Oberkörper/Unterkörper“ vor dem Kraft-Workout an; im Kraft-Workout bleiben Aufwärmsätze und
  Blöcke mit `"im_training": true`. Plan-Felder `nur_aufwaermen`, `aufwaermen_extern`. Ohne Eintrag unverändert.

## 1.1.0

- **Assistent** (`assistent.py`): Plan im Terminal zusammenstellen, Übungssuche über Garmins deutsche Namen,
  Prüfung jeder Eingabe, Vorschau, danach Erzeugen, Trockenlauf oder Upload. Optional `questionary`.
- **Kurzplan** (`kurzplan.py`, `docs/kurzplan.md`): Plan als Textdatei, eine Zeile je Übung, deutsch oder englisch,
  Progression (+kg/+Wdh/+s/+Satz, bis) und Deload (-%, Sätze -N), Vorschau mit Muskelgruppen je Woche.
  Eigener Namensraum `K<N> W<W>` mit hartem Abbruch, wenn Namen einem anderen Plan gehören (Herkunft = Pfad der
  Datei, `--uebernehmen` nach Umbenennen). `--aufraeumen` löscht bei Kurzplänen nur Workouts derselben Datei und der
  übergebenen Wochen.
- **Übungsnamen und Muskelgruppen** (`katalog.py`): `kataloge_laden.py` lädt Garmins deutsche und englische
  Übungsnamen; `garmin_upload.py --suche` findet auch darüber.
- `garmin_upload.py`: Prüfen, Vorbereiten, Trockenlauf und Hochladen als Funktionen (Verhalten unverändert);
  `erstellt.json` vermerkt bei Kurzplänen die Herkunft (`quelle`). Plan-Dateien kennen `_quelle`.
- `tagebuch.py --phase K<N>` für Kurzpläne.
- `werkzeuge/pre-push`: Datenschutz-Prüfung der ganzen History vor jedem Push.

## 1.0.1

- Doku: erster eigener Plan, Fehlerbehebung (de/en), Grenzen (en), Weitere Uhren (en, mit Schrittfolge),
  Referenz für `uebungen.json`, `tagebuch.json` und `testwerte.json`, CONTRIBUTING, SECURITY, Muskelgruppen.
- `ics_zu_wochen.py`: `"Yin Cool Down"` in `regel_workouts` ist optional; klare Meldung, wenn `uebungen.json`
  fehlt; vorhandene Dateien werden getrennt von fehlenden Workouts gemeldet; Ausgabeordner wird genannt.
- `tagebuch.py`: mit eigenen Einstellungen ist `tagebuch.json` Pflicht (vorher still das Beispiel); Workouts ohne
  Datum werden übersprungen; Ausgabeordner wird genannt.
- `garmin_tageswerte.py`: ohne matplotlib nur den Chart überspringen statt abzubrechen.
- `garmin_upload.py`: `--suche` meldet „nichts gefunden“; Docstring zu `--aufraeumen` korrigiert.

## 1.0.0

Erste öffentliche Fassung.

- `garmin_upload.py`: Plan-JSON → Garmin Connect (Workouts, Kalender, Aktualisieren statt Dubletten, Neu-Einplanen bei
  geändertem Inhalt, Puls-Ziele, Gewicht je Satz, Pyramiden, Stoppuhr-Versuche, Seiten).
- `ics_zu_wochen.py`: ICS einer Phase → Plan-Dateien je Woche, mit Testwerten und Bedingungen.
- `tagebuch.py`: Wochen-Tagebuch (CSV) für jede Phase, gesteuert über `tagebuch.json`.
- `garmin_tageswerte.py`: Nachtwerte, Körperwerte und Regel-Hinweise ins Tagebuch, TSV und Wochen-Chart.
- `handstand_auswertung.py`, `wochen_vergleich.py`, `kataloge_laden.py`.
- Einstellungen und Beispielmodus (`pfade.py`), Beispiel in `beispiel/`, Offline-Tests, `werkzeuge/privat_pruefen.py`.
