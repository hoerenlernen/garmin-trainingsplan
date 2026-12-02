# Einrichtung

## 1. Python und Abhängigkeiten

Python 3.12 oder neuer (`garminconnect` 0.3.20 verlangt 3.12; die Offline-Tests allein laufen auch mit 3.9).

```sh
git clone https://github.com/hoerenlernen/garmin-trainingsplan.git
cd garmin-trainingsplan
python3 -m venv .venv
. .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt   # garminconnect, matplotlib (nur für den Wochen-Chart)
python3 -m unittest discover -s tests
```

## 2. Beispielmodus

Ohne `einstellungen.json` läuft alles im **Beispielmodus**:

- gelesen wird aus `beispiel/`,
- geschrieben nur in ein Temp-Verzeichnis (`<tmp>/garmin-trainingsplan-beispiel`),
- Aktionen gegen dein Garmin-Konto (Hochladen, Löschen, Abrufen) brechen ab, außer du gibst ausdrücklich `--beispiel` an.

So kannst du alles ansehen, ohne dass aus Versehen Beispiel-Workouts in deinem Konto landen. Jedes Skript sagt auf
stderr, dass es im Beispielmodus läuft.

## 3. Eigene Einstellungen

```sh
cp einstellungen.beispiel.json einstellungen.json
```

| Schlüssel | Inhalt | Standard |
| --- | --- | --- |
| `daten` | Plan-Dateien `pN_w*.json`, `uebungen.json`, `aufwaermen.json`, `tagebuch.json`, `erstellt.json`, `testwerte.json` | Pflicht |
| `kalender` | ICS-Dateien der Phasen | `daten` |
| `tagebuch` | Tagebücher (CSV), `garmin_taeglich.tsv`, `handstand_protokoll.csv`, `Charts/` | `daten` |
| `kataloge` | Garmins Übungskataloge | `daten` |
| `log` | Log von `garmin_tageswerte.py` | `~/Library/Logs/garmin_tageswerte.log` |
| `token` | Ordner für die Garmin-Anmeldung | `~/.garminconnect-trainingsplan` |

Relative Pfade gelten relativ zu `einstellungen.json`, `~` ist erlaubt. Die Datei steht in `.gitignore`. Statt neben
den Skripten kann sie auch woanders liegen: `GARMIN_PLAN_EINSTELLUNGEN=/pfad/einstellungen.json`.

Lege deine Daten **außerhalb** des Repos ab. Für den Anfang kannst du `beispiel/uebungen.json`,
`beispiel/aufwaermen.json` und `beispiel/tagebuch.json` in deinen Datenordner kopieren und anpassen.

## 4. Garmins Übungskataloge

```sh
python3 kataloge_laden.py
```

Lädt `Exercises.json`, `Yoga.json`, `Mobility.json` und `Pilates.json` von `connect.garmin.com/web-data/exercises/`
in den Katalog-Ordner. `garmin_upload.py` prüft jeden Übungsschlüssel (`KATEGORIE/NAME`) dagegen;
`python3 garmin_upload.py --suche SQUAT` durchsucht sie.

## 5. Anmeldung bei Garmin

Beim ersten Upload fragt das Skript nach E-Mail, Passwort und (falls aktiv) dem MFA-Code. Statt der Abfrage gehen
auch `GARMIN_EMAIL` und `GARMIN_PASSWORD`. Danach liegen Tokens im Token-Ordner, und weitere Läufe brauchen kein
Passwort. Laufen die Tokens ab, fragt das Skript erneut. Das Passwort wird nicht gespeichert.

## 6. Täglicher Lauf (macOS, optional)

`garmin_tageswerte.py` holt die Nachtwerte und trägt sie ins Tagebuch ein. Täglich per launchd:

1. `launchd/garmin-tageswerte.plist.vorlage` nach `~/Library/LaunchAgents/<LABEL>.plist` kopieren und die
   Platzhalter ersetzen:
   - `PYTHON`: Interpreter mit `garminconnect`, z. B. `/Users/du/…/garmin-trainingsplan/.venv/bin/python3`
   - `REPO`: Ordner dieses Repos
   - `LOGORDNER`: z. B. `/Users/du/Library/Logs`
   - `LABEL`: z. B. `de.deinname.garmin-tageswerte`
2. Einmal von Hand `python3 garmin_tageswerte.py` ausführen (Login mit MFA, Tokens).
3. Laden und einmal anstoßen:
   ```sh
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/<LABEL>.plist
   launchctl kickstart -k gui/$(id -u)/<LABEL>
   ```
4. Erfolg im **Log** prüfen, nicht am Exit-Code: Ohne Zugriff auf den Ordner scheitert ein launchd-Lauf leise.
   Liegen deine Daten unter `~/Documents`, braucht der Python-Interpreter dafür eine Freigabe in
   Systemeinstellungen → Datenschutz & Sicherheit → Dateien und Ordner (bzw. Festplattenvollzugriff). Nach einem
   Python-Update die Freigabe prüfen.

Fehler (z. B. abgelaufene Tokens) meldet das Skript mit `--nicht-interaktiv` als macOS-Mitteilung und Exit-Code 1.
Dann einmal von Hand ausführen. Auf Linux geht dasselbe per cron oder systemd-Timer, dort ohne Mitteilung, nur Log.

## 7. Datenschutz beim Mitmachen

Wer eigene Änderungen veröffentlichen will, kann vor jedem Commit nach persönlichen Daten suchen lassen:
`werkzeuge/privat_pruefen.py` prüft gegen eine eigene Sperrliste (die nicht ins Repo gehört), auf Wunsch als
pre-commit-Hook. Anleitung im Kopf der Datei.
