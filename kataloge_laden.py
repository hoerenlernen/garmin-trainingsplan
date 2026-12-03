#!/usr/bin/env python3
"""
Garmins Übungskataloge laden (Exercises, Yoga, Mobility, Pilates) – die Namen, die Garmin Connect für Übungen kennt.
  python3 kataloge_laden.py                  # in den Katalog-Ordner aus einstellungen.json ("kataloge", sonst "daten")
  python3 kataloge_laden.py --ziel ORDNER    # anderswohin, z. B. im Beispielmodus
Quelle: https://connect.garmin.com/web-data/exercises/<Name>.json (öffentlich, ohne Anmeldung). Die Kataloge gehören
Garmin und liegen deshalb nicht im Repo. garmin_upload.py prüft jeden Schlüssel "KATEGORIE/NAME" gegen diese Dateien.
Dazu Garmins Übungsnamen auf Deutsch und Englisch (web-translations/exercise_types/…properties) für die Suche
(katalog.py, assistent.py, garmin_upload.py --suche). Fehlen sie, geht alles weiter, nur ohne Namenssuche.
"""
import argparse, json, sys, urllib.request
from pathlib import Path

import pfade

URL = "https://connect.garmin.com/web-data/exercises/{}.json"
URL_NAMEN = "https://connect.garmin.com/web-translations/exercise_types/{}.properties"
NAMENSDATEIEN = ["exercise_types_de", "exercise_types"]
NAMEN = ["Exercises", "Yoga", "Mobility", "Pilates"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--ziel", help="Ordner für die Kataloge")
    a = ap.parse_args()
    if a.ziel:
        ziel = Path(a.ziel)
    elif pfade.BEISPIELMODUS:
        sys.exit("Beispielmodus: Bitte --ziel ORDNER angeben (oder einstellungen.json anlegen). "
                 "beispiel/katalog_auszug bleibt unverändert.")
    else:
        ziel = pfade.KATALOGE
    ziel.mkdir(parents=True, exist_ok=True)
    for name in NAMEN:
        req = urllib.request.Request(URL.format(name), headers={"User-Agent": "garmin-trainingsplan"})
        with urllib.request.urlopen(req, timeout=60) as r:
            daten = r.read()
        anzahl = sum(len(c.get("exercises", {})) for c in json.loads(daten)["categories"].values())
        (ziel / f"{name}.json").write_bytes(daten)
        print(f"{name}.json: {anzahl} Übungen → {ziel}")
    for name in NAMENSDATEIEN:
        req = urllib.request.Request(URL_NAMEN.format(name), headers={"User-Agent": "garmin-trainingsplan"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                daten = r.read()
        except OSError as e:
            print(f"Warnung: {name}.properties nicht geladen ({e}) – Suche nur über Schlüssel.", file=sys.stderr)
            continue
        (ziel / f"{name}.properties").write_bytes(daten)
        print(f"{name}.properties: {daten.count(b'=')} Namen → {ziel}")


if __name__ == "__main__":
    main()
