# Einrichtung

## 1. Python und Abhängigkeiten

Python 3.12 oder neuer (`garminconnect` 0.3.20 verlangt 3.12; die Offline-Tests allein laufen auch mit 3.9).

```sh
git clone https://github.com/hoerenlernen/garmin-trainingsplan.git
cd garmin-trainingsplan
python3 -m venv .venv
. .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt   # garminconnect, matplotlib (Wochen-Chart von garmin_tageswerte.py)
pip install questionary           # optional: Vorschläge beim Tippen im Assistenten
python3 -m unittest discover -s tests
```

Unter Windows heißt der Befehl meist `py` statt `python3`. Umgebungsvariablen setzt man dort mit
`$env:NAME = "wert"` (PowerShell) bzw. `set NAME=wert` (cmd).

## 2. Beispielmodus

Ohne `einstellungen.json` läuft alles im **Beispielmodus**:

- gelesen wird aus `beispiel/`,
- geschrieben nur in ein Temp-Verzeichnis `<tmp>/garmin-trainingsplan-beispiel/`: Plan-Dateien nach `plaene/`,
  Tagebücher nach `tagebuch/`, die Trockenlauf-Ansicht `*.garmin.json` direkt in den Ordner. Die Skripte geben den
  Ordner am Ende aus. `<tmp>` ist `$TMPDIR` (macOS), sonst meist `/tmp`.
- Aktionen gegen dein Garmin-Konto (Hochladen, Löschen, Abrufen) brechen ab, außer du gibst ausdrücklich `--beispiel` an.

So kannst du alles ansehen, ohne dass aus Versehen Beispiel-Workouts in deinem Konto landen. Jedes Skript sagt auf
stderr, dass es im Beispielmodus läuft.

**Wichtig:** Sobald es eine `einstellungen.json` gibt, arbeiten auch die Beispielbefehle mit **deinen** Ordnern
(z. B. schreibt `ics_zu_wochen.py beispiel/phase1_beispiel.ics` dann in deinen Datenordner). Das Beispiel später noch
einmal ansehen: `GARMIN_PLAN_BEISPIEL=1` davorsetzen.

```sh
GARMIN_PLAN_BEISPIEL=1 python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ueberschreiben
```

Normale Ausgaben im Beispiel, keine Fehler:
- `Hinweis: P1 W1: zwei verschiedene 'P1 W1 Ausdauer locker' – zweites heißt '… (Sa)'`
- `… 3 × 10 erreicht? → nein (nicht interaktiv, nicht gespeichert)` (Phase 2 ohne Terminal)

## 3. Eigene Einstellungen und Datenordner

```sh
cp einstellungen.beispiel.json einstellungen.json
```

| Schlüssel | Inhalt | Standard |
| --- | --- | --- |
| `daten` | Plan-Dateien `pN_w*.json`, `uebungen.json`, `aufwaermen.json`, `tagebuch.json`, `erstellt.json`, `testwerte.json` | Pflicht |
| `kalender` | ICS-Dateien der Phasen | `daten` |
| `tagebuch` | Tagebücher (CSV), `garmin_taeglich.tsv`, `handstand_protokoll.csv`, `Charts/` | `daten` |
| `kataloge` | Garmins Übungskataloge | `daten` |
| `log` | Log von `garmin_tageswerte.py` | `~/Library/Logs/garmin_tageswerte.log` (macOS; unter Linux/Windows setzen) |
| `token` | Ordner für die Garmin-Anmeldung | `~/.garminconnect-trainingsplan` |

Relative Pfade gelten relativ zu `einstellungen.json`, `~` ist erlaubt. Die Datei steht in `.gitignore`. Statt neben
den Skripten kann sie auch woanders liegen: `GARMIN_PLAN_EINSTELLUNGEN=/pfad/einstellungen.json`.

Lege deine Daten **außerhalb** des Repos ab. Was im Datenordner liegen muss, hängt davon ab, was du nutzt:

| Du willst … | Pflicht im Datenordner bzw. Katalog-Ordner |
| --- | --- |
| Plan-Dateien von Hand schreiben und hochladen | Kataloge (Schritt 4); `aufwaermen.json` nur, wenn ein Workout `"warmup": "standard"` nutzt |
| Pläne mit Assistent oder Kurzplan | Kataloge; `aufwaermen.json` nur bei `Aufwärmen: standard` |
| Pläne aus einer ICS erzeugen | dazu `uebungen.json` (Vorlage `beispiel/uebungen.json`), meist auch `aufwaermen.json` |
| Tagebücher anlegen oder Nachtwerte holen | dazu `tagebuch.json` (Vorlage `beispiel/tagebuch.json`) |

Die Vorlagen aus `beispiel/` kopierst du in deinen Datenordner und passt sie an. Fehlt eine Pflichtdatei, sagt das
Skript, welche. Den Einstieg zeigt [erster-plan.md](erster-plan.md).

## 4. Garmins Übungskataloge

```sh
python3 kataloge_laden.py             # in den Katalog-Ordner aus einstellungen.json
python3 kataloge_laden.py --ziel ORDNER   # woandershin (im Beispielmodus Pflicht)
```

Lädt `Exercises.json`, `Yoga.json`, `Mobility.json` und `Pilates.json` von `connect.garmin.com/web-data/exercises/`
und Garmins Übungsnamen auf Deutsch und Englisch (`exercise_types_de.properties`, `exercise_types.properties` von
`connect.garmin.com/web-translations/exercise_types/`), alles öffentlich und ohne Anmeldung. Mit den Namen sucht der
Assistent auf Deutsch; die Kataloge liefern die Muskelgruppen für die Vorschau. **Pflicht vor dem ersten `--trocken` mit eigenen Daten:** `garmin_upload.py` prüft
jeden Übungsschlüssel (`KATEGORIE/NAME`) gegen `Exercises.json` (bei `"sport": "yoga"` gegen `Yoga.json`) und bricht
sonst mit „Katalog fehlt“ ab. `python3 garmin_upload.py --suche SQUAT` durchsucht alle vier Kataloge. Schlüssel aus
Mobility und Pilates werden zwar gefunden, im Plan aber nicht angenommen.

## 5. Anmeldung bei Garmin

Beim ersten Upload fragt das Skript nach E-Mail, Passwort und (falls aktiv) dem MFA-Code. Statt der Abfrage gehen
auch `GARMIN_EMAIL` und `GARMIN_PASSWORD` (Achtung: landen in Shell-History und Prozessumgebung, siehe
[SECURITY.md](../SECURITY.md)). Danach liegen Tokens im Token-Ordner, und weitere Läufe brauchen kein Passwort.
Laufen die Tokens ab, fragt das Skript erneut. Das Passwort wird nicht gespeichert.

## 6. Täglicher Lauf (optional)

`garmin_tageswerte.py` holt die Nachtwerte und trägt sie ins Tagebuch ein.

### macOS (launchd)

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
4. Erfolg in den **Logs** prüfen, nicht am Exit-Code. Es gibt zwei:
   - `garmin_tageswerte.log` (Schlüssel `log`): was das Skript getan hat, auch seine Fehler.
   - `LOGORDNER/garmin_tageswerte.err.log` (aus der plist): Fehler, bevor das Skript überhaupt läuft, z. B. eine
     kaputte `einstellungen.json`, fehlende `tagebuch.json` oder fehlende Ordnerrechte. Dafür gibt es keine Mitteilung.

   Liegen deine Daten unter `~/Documents`, braucht der Python-Interpreter eine Freigabe in Systemeinstellungen →
   Datenschutz & Sicherheit → Dateien und Ordner (bzw. Festplattenvollzugriff). Ohne sie scheitert der Lauf leise.
   Nach einem Python-Update die Freigabe prüfen.

Fehler im Lauf (z. B. abgelaufene Tokens) meldet das Skript als macOS-Mitteilung und mit Exit-Code 1. Mit
`--nicht-interaktiv` fragt es dabei nie nach einem Passwort. Dann einmal von Hand ausführen.

### Linux (cron oder systemd-Timer)

Ohne Mitteilung, Fehler stehen nur im Log. Schlüssel `log` in `einstellungen.json` setzen, z. B.
`~/.local/state/garmin_tageswerte.log`. Beispiel für cron (täglich 09:30):

```
30 9 * * * cd /pfad/garmin-trainingsplan && .venv/bin/python3 garmin_tageswerte.py --nicht-interaktiv 2>> ~/.local/state/garmin_tageswerte.err.log
```

Unter Windows geht dasselbe mit der Aufgabenplanung.

## 7. Datenschutz beim Mitmachen

Wer eigene Änderungen veröffentlichen will, kann vor jedem Commit nach persönlichen Daten suchen lassen:
`werkzeuge/privat_pruefen.py` prüft gegen eine eigene Sperrliste (die nicht ins Repo gehört), auf Wunsch als
pre-commit-Hook. Anleitung im Kopf der Datei. Mehr in [CONTRIBUTING.md](../CONTRIBUTING.md).
