# Änderungen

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
