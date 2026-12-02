"""
Pfade, Einstellungen und "heute" für alle Skripte.

Einstellungen: einstellungen.json neben den Skripten (Vorlage: einstellungen.beispiel.json) oder die Datei aus der
Umgebungsvariable GARMIN_PLAN_EINSTELLUNGEN. Relative Pfade darin gelten relativ zur Einstellungsdatei, "~" ist erlaubt.

  daten     Plan-Dateien pN_w*.json, uebungen.json, aufwaermen.json, tagebuch.json, erstellt.json, testwerte.json
  kalender  ICS-Dateien der Phasen (phaseN_*.ics)
  tagebuch  Trainingstagebücher (CSV), garmin_taeglich.tsv, handstand_protokoll.csv, Charts/
  kataloge  Garmins Übungskataloge (Exercises.json, Yoga.json, …), Standard: daten
  log       Logdatei von garmin_tageswerte.py, Standard: ~/Library/Logs/garmin_tageswerte.log
  token     Ordner für die Garmin-Anmeldung, Standard: ~/.garminconnect-trainingsplan

Ohne Einstellungen läuft alles im Beispielmodus: gelesen wird aus beispiel/, geschrieben nur in ein Temp-Verzeichnis,
und Aktionen gegen das Garmin-Konto brauchen ausdrücklich --beispiel.

Umgebungsvariablen (für Tests):
  GARMIN_PLAN_BEISPIEL=1                  Beispielmodus erzwingen, auch wenn einstellungen.json existiert
  GARMIN_PLAN_HEUTE=JJJJ-MM-TT[THH:MM]   ersetzt das heutige Datum und die Uhrzeit
  GARMIN_PLAN_LOG=/pfad/datei.log        andere Logdatei
  GARMIN_TOKEN_DIR=/pfad                 anderer Token-Ordner (Garmin-Anmeldung)
"""
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path

CODE = Path(__file__).resolve().parent
BEISPIEL = CODE / "beispiel"


def _einstellungen():
    if os.environ.get("GARMIN_PLAN_BEISPIEL") == "1":
        return None, CODE / "einstellungen.json"
    env = os.environ.get("GARMIN_PLAN_EINSTELLUNGEN")
    datei = Path(env).expanduser() if env else CODE / "einstellungen.json"
    if not datei.exists():
        if env:
            sys.exit(f"Einstellungen nicht gefunden: {datei} (GARMIN_PLAN_EINSTELLUNGEN)")
        return None, datei
    return json.loads(datei.read_text(encoding="utf-8")), datei


EINSTELLUNGEN, EINSTELLUNGSDATEI = _einstellungen()
BEISPIELMODUS = EINSTELLUNGEN is None


def _pfad(schluessel, standard):
    wert = (EINSTELLUNGEN or {}).get(schluessel)
    if not wert:
        return standard
    p = Path(wert).expanduser()
    return p if p.is_absolute() else (EINSTELLUNGSDATEI.parent / p).resolve()


if BEISPIELMODUS:
    SCHREIBEN = Path(tempfile.gettempdir()) / "garmin-trainingsplan-beispiel"   # alles, was geschrieben wird
    DATEN = BEISPIEL
    KALENDER = BEISPIEL
    KATALOGE = BEISPIEL / "katalog_auszug"
    TAGEBUCH = SCHREIBEN / "tagebuch"
    ERSTELLT = SCHREIBEN / "erstellt.json"
    TESTWERTE = SCHREIBEN / "testwerte.json"
    LOG_STANDARD = SCHREIBEN / "garmin_tageswerte.log"
else:
    SCHREIBEN = None
    DATEN = _pfad("daten", None)
    if DATEN is None:
        sys.exit(f"{EINSTELLUNGSDATEI}: Eintrag 'daten' fehlt")
    KALENDER = _pfad("kalender", DATEN)
    KATALOGE = _pfad("kataloge", DATEN)
    TAGEBUCH = _pfad("tagebuch", DATEN)
    ERSTELLT = DATEN / "erstellt.json"
    TESTWERTE = DATEN / "testwerte.json"
    LOG_STANDARD = _pfad("log", Path.home() / "Library/Logs/garmin_tageswerte.log")

UEBUNGEN = DATEN / "uebungen.json"
AUFWAERMEN = DATEN / "aufwaermen.json"
TAGEBUCH_KONFIG = DATEN / "tagebuch.json"
LOGDATEI = Path(os.environ["GARMIN_PLAN_LOG"]).expanduser() if os.environ.get("GARMIN_PLAN_LOG") else LOG_STANDARD
TOKEN_DIR = Path(os.environ.get("GARMIN_TOKEN_DIR") or _pfad("token", Path.home() / ".garminconnect-trainingsplan"))

_hinweis_gezeigt = False


def hinweis():
    """Im Beispielmodus einmal deutlich auf stderr sagen, woher gelesen und wohin geschrieben wird."""
    global _hinweis_gezeigt
    if BEISPIELMODUS and not _hinweis_gezeigt:
        _hinweis_gezeigt = True
        print(f"BEISPIELMODUS: keine einstellungen.json gefunden ({EINSTELLUNGSDATEI}).\n"
              f"  Gelesen wird aus {BEISPIEL}, geschrieben nur nach {SCHREIBEN}.\n"
              f"  Für deine eigenen Daten: einstellungen.beispiel.json nach einstellungen.json kopieren und anpassen.",
              file=sys.stderr)
        SCHREIBEN.mkdir(parents=True, exist_ok=True)


def garmin_erlaubt(beispiel_flag):
    """Aktionen gegen das Garmin-Konto (Upload, Löschen, Abruf): im Beispielmodus nur mit --beispiel."""
    hinweis()
    if BEISPIELMODUS and not beispiel_flag:
        sys.exit("Abbruch: Beispielmodus ohne --beispiel. Ohne einstellungen.json greift kein Skript auf dein Garmin-Konto zu,\n"
                 "damit nie aus Versehen Beispieldaten hochgeladen oder in fremde Ordner geschrieben werden.\n"
                 "Entweder einstellungen.json anlegen oder ausdrücklich --beispiel angeben.")


def jetzt():
    """Jetzt, oder der Zeitpunkt aus GARMIN_PLAN_HEUTE (nur Datum: 12:00 Uhr)."""
    wert = os.environ.get("GARMIN_PLAN_HEUTE")
    if not wert:
        return datetime.datetime.now()
    return datetime.datetime.fromisoformat(wert if "T" in wert else wert + "T12:00")


def heute():
    return jetzt().date()


def lade_json(datei):
    return json.loads(Path(datei).read_text(encoding="utf-8"))
