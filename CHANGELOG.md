# Änderungen

## 1.0.0

Erste öffentliche Fassung.

- `garmin_upload.py`: Plan-JSON → Garmin Connect (Workouts, Kalender, Aktualisieren statt Dubletten, Neu-Einplanen bei
  geändertem Inhalt, Puls-Ziele, Gewicht je Satz, Pyramiden, Stoppuhr-Versuche, Seiten).
- `ics_zu_wochen.py`: ICS einer Phase → Plan-Dateien je Woche, mit Testwerten und Bedingungen.
- `tagebuch.py`: Wochen-Tagebuch (CSV) für jede Phase, gesteuert über `tagebuch.json`.
- `garmin_tageswerte.py`: Nachtwerte, Körperwerte und Regel-Hinweise ins Tagebuch, TSV und Wochen-Chart.
- `handstand_auswertung.py`, `wochen_vergleich.py`, `kataloge_laden.py`.
- Einstellungen und Beispielmodus (`pfade.py`), Beispiel in `beispiel/`, Offline-Tests, `werkzeuge/privat_pruefen.py`.
