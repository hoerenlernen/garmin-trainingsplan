#!/usr/bin/env python3
"""
Assistent: Trainingsplan im Terminal zusammenstellen. Fragt Tage, Wochen, Workouts und Übungen (Suche über
Garmins deutsche Übungsnamen), schreibt eine Kurzplan-Datei (.plan.txt, docs/kurzplan.md) und erzeugt auf Wunsch
die Wochen (kurzplan.py), mit Trockenlauf oder Upload.

  python3 assistent.py                         # neuer Plan
  python3 assistent.py --laden mein.plan.txt   # vorhandenen Plan erweitern
  python3 assistent.py --englisch              # Fragen und Datei auf Englisch

Mit dem Paket questionary (pip install questionary) gibt es Vorschläge beim Tippen; ohne geht es mit nummerierten
Trefferlisten.
"""
import argparse, datetime, re, subprocess, sys
from pathlib import Path

import pfade
import katalog
import kurzplan as kp_mod

T = {
    "de": {
        "titel": "Neuer Trainingsplan (Kurzplan). Leere Eingabe übernimmt den Vorschlag in [Klammern].",
        "tage": "Trainingstage (z. B. Mo,Mi,Fr)", "wochen": "Wie viele Wochen", "start": "Start (Montag, JJJJ-MM-TT)",
        "phase": "Plan-Nummer (Workouts heißen K<Nr> W<Woche> …)", "deload": "Deload (z. B. W4 -10%, leer = keiner)",
        "workout": "Name des Workouts (leer = fertig)", "wtage": "An welchen Tagen", "sport": "Sportart",
        "warmup": "Aufwärmen", "uebung": "Training / Übung suchen (leer = Workout fertig)",
        "treffer": "Treffer – Nummer wählen, 0 = neu suchen, t = als Text ohne Garmin-Übung",
        "keine": "Nichts gefunden. Anders schreiben oder 't' für reinen Text.",
        "dosis": "Dosierung (z. B. 3x10 @16kg P90 | +2,5kg/Woche)", "hilfe_dosis":
        "  3x10 · 3x8-12 · 3x45s · 3xStoppuhr · 5-4-4-4-4 · @16kg · @2x10kg · P90 · je Seite · Puls 110-125 · \"Notiz\"\n"
        "  Progression: | +2,5kg/Woche bis 30 · | +1 Wdh/Woche · | +5s/2 Wochen · | +1 Satz/Woche",
        "datei": "Speichern als", "erzeugen": "Wochen jetzt erzeugen und offline prüfen (Trockenlauf)?",
        "hochladen": "Hochladen und in den Garmin-Kalender eintragen?", "ja": "j", "fertig": "Gespeichert:",
        "muskeln": "Muskeln", "bestehend": "Geladen:", "wohin": "Übungen zu welchem Workout (Nummer, leer = neues)",
        "fehler": "Nicht verstanden:",
        "doppelt": "Ein Workout mit diesem Namen gibt es schon.", "ueberschreiben": "Datei gibt es schon. Überschreiben?",
        "abbruch": "Abgebrochen, nichts gespeichert.", "abbruch2": "Abgebrochen.", "unvollstaendig": "Plan unvollständig:",
        "ohne_namen": "Hinweis: keine Übungsnamen gefunden – python3 kataloge_laden.py lädt sie (Suche dann auf Deutsch).",
        "name_zeichen": "Name ohne | \" [ ] @ und nicht leer.", "zusatz": "Zusätze (@, P, Seite …) hinter die Dosis schreiben.",
        "kopie": "Beispielmodus: speichere die Änderung als Kopie",
    },
    "en": {
        "titel": "New training plan (short plan). Empty input accepts the suggestion in [brackets].",
        "tage": "Training days (e.g. Mon,Wed,Fri)", "wochen": "How many weeks", "start": "Start (Monday, YYYY-MM-DD)",
        "phase": "Plan number (workouts are named K<no> W<week> …)", "deload": "Deload (e.g. W4 -10%, empty = none)",
        "workout": "Workout name (empty = done)", "wtage": "On which days", "sport": "Sport",
        "warmup": "Warm-up", "uebung": "Exercise search (empty = workout done)",
        "treffer": "Matches – pick a number, 0 = search again, t = plain text without Garmin exercise",
        "keine": "Nothing found. Try other words or 't' for plain text.",
        "dosis": "Dose (e.g. 3x10 @16kg P90 | +2.5kg/week)", "hilfe_dosis":
        "  3x10 · 3x8-12 · 3x45s · 3xstopwatch · 5-4-4-4-4 · @16kg · @2x10kg · P90 · each side · HR 110-125 · \"note\"\n"
        "  Progression: | +2.5kg/week until 30 · | +1 rep/week · | +5s/2 weeks · | +1 set/week",
        "datei": "Save as", "erzeugen": "Create the weeks now and check offline (dry run)?",
        "hochladen": "Upload and schedule in the Garmin calendar?", "ja": "y", "fertig": "Saved:",
        "muskeln": "Muscles", "bestehend": "Loaded:", "wohin": "Add exercises to which workout (number, empty = new)",
        "fehler": "Not understood:",
        "doppelt": "A workout with this name already exists.", "ueberschreiben": "File exists. Overwrite?",
        "abbruch": "Cancelled, nothing saved.", "abbruch2": "Cancelled.", "unvollstaendig": "Plan incomplete:",
        "ohne_namen": "Note: no exercise names found – python3 kataloge_laden.py downloads them.",
        "name_zeichen": "Name without | \" [ ] @ and not empty.", "zusatz": "Write extras (@, rest, side …) after the dose.",
        "kopie": "Example mode: saving the change as a copy",
    },
}
SPORTARTEN = ["kraft", "yoga", "cardio", "rad_indoor"]
WARMUP = ["standard", "oberkoerper", "unterkoerper", "-"]


class Frager:
    """Eingaben: questionary, wenn vorhanden und im Terminal; sonst input() (auch für Tests mit Pipe)."""

    def __init__(self, sprache):
        self.s = sprache
        self.q = None
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                import questionary
                self.q = questionary
            except ImportError:
                pass

    def text(self, frage, vorschlag=""):
        if self.q:
            a = self.q.text(frage, default=str(vorschlag)).ask()
            if a is None:
                raise KeyboardInterrupt
            return a.strip()
        try:
            a = input(f"{frage}{f' [{vorschlag}]' if vorschlag != '' else ''}: ").strip()
        except EOFError:
            raise KeyboardInterrupt
        return a or str(vorschlag)

    def ja(self, frage, vorschlag=False):
        if self.q:
            a = self.q.confirm(frage, default=vorschlag).ask()
            if a is None:
                raise KeyboardInterrupt
            return a
        j = T[self.s]["ja"]
        a = self.text(f"{frage} ({j.upper() if vorschlag else j}/{'n' if vorschlag else 'N'})", "").casefold()
        return vorschlag if not a else a[0] in ("j", "y")

    def auswahl(self, frage, optionen, vorschlag=0):
        if self.q:
            a = self.q.select(frage, choices=optionen, default=optionen[vorschlag]).ask()
            if a is None:
                raise KeyboardInterrupt
            return optionen.index(a)
        print(f"{frage}: " + "  ".join(f"{i + 1}) {o}" for i, o in enumerate(optionen)))
        while True:
            a = self.text(frage, vorschlag + 1)
            if a.isdigit() and 1 <= int(a) <= len(optionen):
                return int(a) - 1


def uebung_waehlen(f, idx, katalog_name):
    """Eintrag, ("text", Name) oder None (fertig)."""
    t = T[f.s]
    if f.q and idx.mit_namen:
        wahl = {f"{e.anzeige(f.s)}  [{e.schluessel}]": e for e in idx.eintraege.values() if e.katalog == katalog_name}
        a = f.q.autocomplete(t["uebung"], choices=sorted(wahl), match_middle=True, ignore_case=True).ask()
        if a is None:
            raise KeyboardInterrupt
        if not a.strip():
            return None
        if a in wahl:
            return wahl[a]
        suche = a
    else:
        suche = f.text(t["uebung"], "")
        if not suche:
            return None
    while True:
        treffer = idx.finde(suche, 9, katalog_name)
        if not treffer:
            print(t["keine"])
        for i, e in enumerate(treffer, 1):
            print(f"  {i}) {e.anzeige(f.s):45} [{e.schluessel}]  {katalog.muskeln_text(e.muskeln['primaer'], f.s)}")
        a = f.text(t["treffer"], 1 if treffer else "t")
        if a.casefold() == "t":
            return ("text", suche)
        if a.isdigit() and 1 <= int(a) <= len(treffer):
            return treffer[int(a) - 1]
        if a == "0" or not a.isdigit():
            suche = f.text(t["uebung"], "") if a == "0" else a
            if not suche:
                return None


def naechster_montag(heute):
    return heute + datetime.timedelta(days=(7 - heute.weekday()) % 7 or 7)


def freie_nummer(ordner):
    """Kleinste Plan-Nummer ohne k<N>_w*.json im Ordner und ohne K<N>-Workouts in erstellt.json."""
    belegt = {int(m.group(1)) for p in Path(ordner).glob("k*_w*.json") if (m := re.match(r"k(\d+)_w\d+\.json$", p.name))}
    if pfade.ERSTELLT.exists():
        import json
        belegt |= {int(m.group(1)) for e in json.loads(pfade.ERSTELLT.read_text(encoding="utf-8"))
                   if (m := re.match(r"K(\d+) W\d+ ", e.get("name", "")))}
    return next(n for n in range(1, 1000) if n not in belegt)


def sauberer_name(name):
    """Name für die Kurzplan-Zeile: ohne Zeichen, die die Schreibweise braucht."""
    return " ".join(name.replace('"', "").replace("|", "/").replace("[", "(").replace("]", ")").replace("@", "").split())


def kopf_fragen(f, ordner):
    t, s = T[f.s], f.s
    fehler = []
    while True:
        tage = kp_mod.tage_lesen(f.text(t["tage"], ",".join(kp_mod.TAGE[s][i] for i in (0, 2, 4))), 0, fehler)
        if tage and not fehler:
            break
        print(t["fehler"], "; ".join(fehler))
        fehler.clear()
    wochen = int(_zahl_fragen(f, t["wochen"], 6))
    while True:
        try:
            start = datetime.date.fromisoformat(f.text(t["start"], naechster_montag(pfade.heute()).isoformat()))
            if start.weekday() == 0:
                break
        except ValueError:
            pass
        print(t["fehler"], t["start"])
    phase = int(_zahl_fragen(f, t["phase"], freie_nummer(ordner)))
    kp = kp_mod.Kurzplan(tage=tage, wochen=wochen, start=start, phase=phase, sprache=s)
    while True:
        d = f.text(t["deload"], "")
        if not d or d == "-":
            break
        x = kp_mod._deload(d, 0, fehler)
        if x and all(1 <= n <= wochen for n in x.wochen):
            kp.deloads.append(x)
            break
        print(t["fehler"], d)
        fehler.clear()
    return kp


def _zahl_fragen(f, frage, vorschlag):
    while True:
        a = f.text(frage, vorschlag)
        if a.isdigit() and int(a) >= 1:
            return a
        print(T[f.s]["fehler"], a)


def workout_fragen(f, kp):
    t, s = T[f.s], f.s
    while True:
        name = sauberer_name(f.text(t["workout"], ""))
        if not name:
            return None
        if name not in {w.name for w in kp.workouts}:
            break
        print(t["doppelt"])
    vorschlag = ",".join(kp_mod.TAGE[s][i] for i in kp.tage)
    while True:
        fehler = []
        tage = kp_mod.tage_lesen(f.text(t["wtage"], vorschlag), 0, fehler)
        if tage and not fehler and set(tage) <= set(kp.tage):
            break
        print(t["fehler"], "; ".join(fehler) or vorschlag)
    sport = SPORTARTEN[f.auswahl(t["sport"], SPORTARTEN, 0)]
    w = kp_mod.KWorkout(name=name, sport=sport, tage=tage)
    if sport in ("kraft", "yoga"):
        wu = WARMUP[f.auswahl(t["warmup"], WARMUP, 0 if sport == "kraft" else 3)]
        w.warmup = None if wu == "-" else wu
    return w


def uebungen_fragen(f, w, idx):
    t = T[f.s]
    katalog_name = "Yoga" if w.sport == "yoga" else "Exercises"
    print(t["hilfe_dosis"])
    while True:
        if w.sport in ("kraft", "yoga"):
            e = uebung_waehlen(f, idx, katalog_name)
            if e is None:
                return
            name, key = (e[1], None) if isinstance(e, tuple) else (e.anzeige(f.s), e.schluessel)
            name = sauberer_name(name)
        else:
            name, key = sauberer_name(f.text(t["uebung"], "")), None
            if not name:
                return
        while True:
            fehler = []
            u = kp_mod.uebung_lesen(f"{name}: {f.text(t['dosis'], '3x10')}", 0, fehler)
            if u and not fehler and u.name != name:
                fehler = [t["zusatz"]]
            if u and not fehler:
                u.name, u.garmin = name, key
                pr = []
                kp_mod.pruefen(kp_mod.Kurzplan(tage=[0], wochen=99, start=datetime.date(2030, 1, 7), phase=1,
                                               workouts=[kp_mod.KWorkout(name="x", tage=[0], uebungen=[u])]), pr)
                if not pr:
                    w.uebungen.append(u)
                    print("  + " + kp_mod.uebung_text(u, f.s))
                    break
                fehler = pr
            print(t["fehler"], "; ".join(x.replace("Zeile 0: ", "") for x in fehler))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.split("\n")[2:]))
    ap.add_argument("--laden", help="vorhandene Kurzplan-Datei erweitern")
    ap.add_argument("--englisch", action="store_true", help="Fragen und Datei auf Englisch")
    ap.add_argument("--beispiel", action="store_true", help="im Beispielmodus trotzdem hochladen dürfen")
    a = ap.parse_args()
    pfade.hinweis()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ordner = pfade.SCHREIBEN / "plaene" if pfade.BEISPIELMODUS else pfade.DATEN
    idx = katalog.Index()
    gespeichert = False
    try:
        if a.laden:
            datei = Path(a.laden)
            kp = kp_mod.parse(datei.read_text(encoding="utf-8"), datei.name)
            f = Frager(kp.sprache)
            print(T[f.s]["bestehend"], datei)
            for w in kp.workouts:               # Tage ausdrücklich, damit neue Workouts eigene Tage haben dürfen
                w.tage = kp_mod.tage_von(kp, w)
            if pfade.BEISPIELMODUS and pfade.BEISPIEL in datei.resolve().parents:
                datei = pfade.SCHREIBEN / datei.name
                print(T[f.s]["kopie"], datei)
            for i, w in enumerate(kp.workouts, 1):
                print(f"  {i}) {w.name} ({len(w.uebungen)})")
            nr = f.text(T[f.s]["wohin"], "")
            if nr.isdigit() and 1 <= int(nr) <= len(kp.workouts):
                uebungen_fragen(f, kp.workouts[int(nr) - 1], idx)
        else:
            f = Frager("en" if a.englisch else "de")
            print(T[f.s]["titel"])
            if not idx.mit_namen:
                print(T[f.s]["ohne_namen"])
            kp = kopf_fragen(f, ordner)
            datei = None
        while True:
            w = workout_fragen(f, kp)
            if w is None:
                break
            uebungen_fragen(f, w, idx)
            if w.uebungen:
                kp.workouts.append(w)
        fehler = []
        kp_mod.pruefen(kp, fehler)
        if fehler:
            sys.exit(T[f.s]["unvollstaendig"] + "\n  " + "\n  ".join(fehler))
        print()
        kp_mod.vorschau(kp, idx)
        if datei is None:
            ordner.mkdir(parents=True, exist_ok=True)
            vorschlag = ordner / f"k{kp.phase}.plan.txt"
            while True:
                datei = Path(f.text(T[f.s]["datei"], vorschlag))
                if not datei.exists() or f.ja(T[f.s]["ueberschreiben"], False):
                    break
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_text(kp_mod.schreibe(kp), encoding="utf-8")
        gespeichert = True
        print(T[f.s]["fertig"], datei)
        if f.ja(T[f.s]["erzeugen"], True):
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("kurzplan.py")), str(datei), "--ueberschreiben", "--trocken"])
            if r.returncode == 0 and f.ja(T[f.s]["hochladen"], False):
                subprocess.run([sys.executable, str(Path(__file__).with_name("kurzplan.py")), str(datei), "--ueberschreiben",
                                "--planen"] + (["--beispiel"] if a.beispiel else []))
    except KeyboardInterrupt:
        print("\n" + T["en" if a.englisch else "de"]["abbruch2" if gespeichert else "abbruch"])
        sys.exit(1)
    except kp_mod.KurzplanFehler as e:
        sys.exit("\n".join(e.fehler))


if __name__ == "__main__":
    main()
