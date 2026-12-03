#!/usr/bin/env python3
"""
Trainingstagebuch (CSV) je Woche einer Phase aus den Plan-Dateien pN_w<n>.json.
  python3 tagebuch.py --phase 1 1 2 3 4      # Wochen 1–4 von Phase 1
  python3 tagebuch.py --phase 2 1 --ziel /tmp/test
Trainingszeilen je Tag = Garmin-Kalender (Reihenfolge der Plan-Datei), dazu Ruhetag, Maße + Fotos, feste Zusatzzeilen
(z. B. Standortbestimmung), Zeilen am Tag bestimmter Workouts (z. B. Referenz- oder Testwerte), Tagescheck,
automatische Werte (garmin_tageswerte.py) und sonntags der Wochencheck.
Was in welcher Woche steht, regelt tagebuch.json im Datenordner (Vorlage: beispiel/tagebuch.json).
Vorhandene Tagebücher werden nicht überschrieben. Format: UTF-8 mit BOM, ';', LF.
Ausführliche Anleitung: docs/tagebuch.md
"""
import argparse, csv, datetime, io, json, re, sys
from pathlib import Path

import pfade

if not pfade.TAGEBUCH_KONFIG.exists() and not pfade.BEISPIELMODUS:
    sys.exit(f"tagebuch.json fehlt: {pfade.TAGEBUCH_KONFIG} – Vorlage beispiel/tagebuch.json kopieren und anpassen "
             "(docs/tagebuch.md).")
KONFIG = json.loads((pfade.TAGEBUCH_KONFIG if pfade.TAGEBUCH_KONFIG.exists()
                     else pfade.BEISPIEL / "tagebuch.json").read_text(encoding="utf-8"))
KOPF = ["Datum", "Tag", "Bereich", "Feld", "Soll", "Ist", "Skala / Einheit", "Notiz"]
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
JNN = "ja / teilweise / nein"
# Reihenfolge je Tag: erst alles von Hand (Training, Test, Maße, Tagescheck, sonntags Wochencheck), darunter die
# automatischen Werte (garmin_tageswerte.py). ordnen() stellt diese Ordnung in jedem Tagebuch her.
TAGESCHECK = [tuple(x) for x in KONFIG["tagescheck"]]
SCHLAF_FELD = KONFIG.get("schlaf_feld", "Schlaf")
AUTO, AUTO_WOCHE = "Automatisch", "Woche automatisch"          # Bereich der automatischen Zeilen
AUTO_ROLLEN = ["gewicht", "koerper", "ruhepuls", "hrv", "schlaf", "weitere"]
AUTO_FELD = {r: KONFIG["automatisch"][r][0] for r in AUTO_ROLLEN}
AUTOMATISCH = [tuple(KONFIG["automatisch"][r]) for r in AUTO_ROLLEN]
KFA_ZIEL = KONFIG.get("kfa_ziel")
# Wochenwerte, die garmin_tageswerte.py bei Bedarf anlegt ("Gewicht 7-Tage-Mittel/Veränderung" legt der Generator an,
# Soll je nach Phase).
WOCHE_ROLLEN = ["kfa", "fett", "muskel", "ruhepuls", "hrv", "schlaf", "intensitaet", "chart"]
GARMIN_WOCHENCHECK = [(f, s.replace("{kfa_ziel}", str(KFA_ZIEL)), e)
                      for f, s, e in (KONFIG["garmin_wochencheck"][r] for r in WOCHE_ROLLEN)]
WOCHE_AUTO_FELDER = ["Gewicht 7-Tage-Mittel", "Gewicht Veränderung zur Vorwoche"] + [f for f, _, _ in GARMIN_WOCHENCHECK]
WOCHE_HAND_FELDER = KONFIG["wochencheck_reihenfolge"]       # Präfixe; Unbekanntes kommt vor die Freitextfelder
FREITEXT_AB = KONFIG.get("freitext_ab", "Was lief gut")
BEREICH_RANG = {"Training": 0, "Test": 1, "Maße": 2, "Tagescheck": 3, "Wochencheck": 4, AUTO: 5, AUTO_WOCHE: 6}


def ordnen(zeilen):
    """Zeilen (ohne Kopf) in die feste Ordnung bringen; automatische Felder bekommen ihren Bereich. Werte bleiben."""
    auto_tag = [f for f, _ in AUTOMATISCH]
    hand_tag = [f for f, _ in TAGESCHECK]
    freitext = WOCHE_HAND_FELDER.index(FREITEXT_AB) - 0.5 if FREITEXT_AB in WOCHE_HAND_FELDER else len(WOCHE_HAND_FELDER)

    def rang(liste, feld, unbekannt):
        return next((i for i, x in enumerate(liste) if feld.startswith(x)), unbekannt)

    def schluessel(nz):
        n, z = nz
        if z[2] == "Tagescheck" and z[3] in auto_tag:
            z[2] = AUTO
        if z[2] == "Wochencheck" and z[3] in WOCHE_AUTO_FELDER:
            z[2] = AUTO_WOCHE
        feld = {"Tagescheck": lambda: rang(hand_tag, z[3], len(hand_tag)),
                "Wochencheck": lambda: rang(WOCHE_HAND_FELDER, z[3], freitext),
                AUTO: lambda: rang(auto_tag, z[3], len(auto_tag)),
                AUTO_WOCHE: lambda: rang(WOCHE_AUTO_FELDER, z[3], len(WOCHE_AUTO_FELDER))}.get(z[2], lambda: 0)()
        return (datetime.datetime.strptime(z[0], "%d.%m.%Y").date(), BEREICH_RANG.get(z[2], 2.5), feld, n)
    return [z for _, z in sorted(enumerate(zeilen), key=schluessel)]


def kennung(phase):
    """'1' → ('p', '1', 'phase1'): ICS-Phase · 'K1' → ('k', '1', 'k1'): Kurzplan (kurzplan.py, eigener Namensraum)."""
    m = re.fullmatch(r"([Kk]?)(\d+)", str(phase))
    if not m:
        sys.exit(f"--phase: Zahl (ICS-Phase) oder K<Zahl> (Kurzplan) erwartet, nicht '{phase}'")
    nr = str(int(m.group(2)))
    return ("k", nr, f"k{nr}") if m.group(1) else ("p", nr, f"phase{nr}")


def phase_konfig(phase):
    art, nr, _ = kennung(phase)
    if art == "k":                          # Kurzpläne: phasen["K1"] optional
        return KONFIG.get("phasen", {}).get(f"K{nr}", {})
    p = KONFIG.get("phasen", {}).get(nr)
    if p is None:
        sys.exit(f"tagebuch.json: keine Einträge für Phase {phase} ('phasen' → \"{phase}\")")
    return p


def feld(w):
    """'P1 W3 Oberkörper A' bzw. gemeinsame Namen 'P1 Skill Handstand (W3–W5)' -> 'Skill Handstand'."""
    name = re.sub(r" \(W\d+(?:–W\d+)?(?:, W\d+(?:–W\d+)?)*\)$", "", re.sub(r"^[PK]\d+ (?:W\d+ )?", "", w["name"]))
    return f"Kraft {name}" if name.startswith(tuple(KONFIG.get("kraft_praefixe", []))) else name


def soll(w, tag):
    name = w["name"]
    for r in KONFIG.get("training_soll", []):
        if r["enthaelt"] in name:
            if w.get("in_garmin") is False and "soll_nicht_in_garmin" in r:
                return r["soll_nicht_in_garmin"]
            return r.get("soll_wochentag", {}).get(str(tag.weekday()), r["soll"])
    st = KONFIG.get("training_soll_standard", {})
    if w.get("in_garmin") is False:
        return (st.get("nicht_in_garmin_yoga", "laut Plan (nicht in Garmin)") if w.get("sport") == "yoga"
                else st.get("nicht_in_garmin", "laut Plan (nicht in Garmin)"))
    return st.get("sonst", "laut Kalender")


def stufe(eintrag, sonntag, n):
    """Soll eines Wochencheck-Eintrags: fester Text, Sondertext für Woche n oder Stufe nach Datum (Sonntag der Woche)."""
    if str(n) in eintrag.get("soll_woche", {}):
        return eintrag["soll_woche"][str(n)]
    if "stufen" in eintrag:
        gilt = [s for s in eintrag["stufen"] if s["ab"] is None or datetime.date.fromisoformat(s["ab"]) <= sonntag]
        return gilt[-1]["soll"] if gilt else ""
    return eintrag.get("soll", "")


def zeilen(phase, n, plan_ordner=None):
    pk = phase_konfig(phase)
    ordner = plan_ordner or (pfade.SCHREIBEN / "plaene" if pfade.BEISPIELMODUS else pfade.DATEN)
    art, nr, _ = kennung(phase)
    datei = ordner / f"{art}{nr}_w{n}.json"
    if not datei.exists():
        sys.exit(f"Plan-Datei fehlt: {datei} – erst ics_zu_wochen.py laufen lassen oder --plaene angeben.")
    plan = json.loads(datei.read_text(encoding="utf-8"))
    daten = lambda w: [w["date"]] if isinstance(w.get("date"), str) else w.get("date") or []   # ohne Datum: nicht im Tagebuch
    tage = sorted({d for w in plan["workouts"] for d in daten(w)})
    if not tage:
        sys.exit(f"{datei.name}: kein Workout mit Datum – nichts fürs Tagebuch.")
    mo = datetime.date.fromisoformat(tage[0])
    mo -= datetime.timedelta(days=mo.weekday())
    masse = KONFIG.get("masse")
    out = []
    for i in range(7):
        tag = mo + datetime.timedelta(days=i)
        d, t = tag.strftime("%d.%m.%Y"), TAGE[i]
        z = lambda *f: out.append([d, t, *f])
        if i == 6 and masse and n in pk.get("masse_wochen", []):
            for m in masse["felder"]:
                z("Maße", m, masse["soll"], "", masse["einheit"], "")
            if masse.get("foto"):
                z("Maße", masse["foto"][0], masse["foto"][1], "", masse["foto"][2], "")
        if i == 6 and KONFIG.get("ruhetag"):
            z("Training", KONFIG["ruhetag"][0], KONFIG["ruhetag"][1], "", JNN, "")
        for w in plan["workouts"]:
            if tag.isoformat() in daten(w):
                z("Training", feld(w), soll(w, tag), "", JNN, "")
        for x in pk.get("tageszeilen", []):
            if x["woche"] == n and x["tag"] == i:
                z(x["bereich"], x["feld"], x["soll"], "", x["einheit"], "")
        for gruppe in pk.get("workout_zeilen", []):
            if gruppe.get("woche") not in (None, n):
                continue
            for w in plan["workouts"]:
                if tag.isoformat() not in daten(w):
                    continue
                for schluessel, messungen in gruppe["muster"].items():
                    if schluessel in w["name"]:
                        for f, s, e in messungen:
                            z("Test", f, s, "", e, "")
        for f, e in TAGESCHECK:
            z("Tagescheck", f, "", "", e, "")
        for f, e in AUTOMATISCH:
            z(AUTO, f, "", "", e, "")
    so = mo + datetime.timedelta(days=6)
    d = so.strftime("%d.%m.%Y")
    w = lambda *f: out.append([d, "Sonntag", "Wochencheck", *f])
    for x in pk.get("wochencheck", []):
        if x.get("garmin_wochencheck"):
            for f, s, e in GARMIN_WOCHENCHECK:
                w(f, s, "", e, "")
        else:
            w(x["feld"], stufe(x, so, n), "", x["einheit"], "")
    return mo, ordnen(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("wochen", nargs="+", type=int, help="Wochennummern der Phase")
    ap.add_argument("--phase", required=True, help="Phase N (liest pN_w<n>.json) oder K<N> für einen Kurzplan (kN_w<n>.json)")
    ap.add_argument("--ziel", help="Ordner für die Tagebücher (Standard: Tagebuch-Ordner aus den Einstellungen)")
    ap.add_argument("--plaene", help="Ordner mit den Plan-Dateien (Standard: Datenordner, im Beispielmodus die Ausgabe von ics_zu_wochen.py)")
    a = ap.parse_args()
    pfade.hinweis()
    ziel = Path(a.ziel) if a.ziel else pfade.TAGEBUCH
    ziel.mkdir(parents=True, exist_ok=True)
    for n in a.wochen:
        mo, rows = zeilen(a.phase, n, Path(a.plaene) if a.plaene else None)
        jahr, kw, _ = mo.isocalendar()
        datei = ziel / f"trainingstagebuch_{jahr}-KW{kw:02d}_{kennung(a.phase)[2]}-woche{n}.csv"
        if datei.exists():
            print(f"{datei.name}: gibt es schon, nicht überschrieben")
            continue
        buf = io.StringIO()
        csv.writer(buf, delimiter=";", lineterminator="\n").writerows([KOPF] + rows)
        datei.write_text(buf.getvalue(), encoding="utf-8-sig")
        print(f"{datei.name}: {len(rows)} Zeilen")
    print(f"→ {ziel}")


if __name__ == "__main__":
    main()
