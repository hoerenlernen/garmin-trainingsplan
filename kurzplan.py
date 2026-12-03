#!/usr/bin/env python3
"""
Kurzplan: Trainingsplan als Textdatei, eine Zeile je Übung → Plan-Dateien k<N>_w<W>.json (docs/kurzplan.md).

  Tage: Mo,Mi,Fr | Wochen: 6 | Start: 2030-01-07 | Phase: 1
  Deload: W4 -10%
  ## Kraft A (Mo,Fr)
  Aufwärmen: standard
  Goblet-Kniebeuge [SQUAT/GOBLET_SQUAT] 3x10 @16kg P90 | +2,5kg/Woche bis 24
  Liegestütze 3x8-12 P60 | +1 Wdh/Woche

  python3 kurzplan.py mein.plan.txt --vorschau      # Wochen, Werte, Muskelgruppen; schreibt nichts
  python3 kurzplan.py mein.plan.txt                 # k1_w1.json … in den Datenordner
  python3 kurzplan.py mein.plan.txt --trocken       # dazu Garmin-Trockenlauf je Woche (offline)
  python3 kurzplan.py mein.plan.txt --planen        # dazu hochladen und einplanen
  python3 kurzplan.py mein.plan.txt --eintragen     # Garmin-Schlüssel in die Datei schreiben (Normalform)

Englische Schlüsselwörter gehen genauso (Days, Weeks, Plan, reps, set, week, each side, rest, HR, Warm-up …).
Workouts heißen "K<N> W<W> <Name>": eigener Namensraum, getrennt von ICS-Phasen ("P<N> …").
"""
import argparse, datetime, json, math, re, sys
from dataclasses import dataclass, field
from pathlib import Path

import pfade

TAGE = {"de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}
TAG_ALIAS = {a.casefold(): i for sp in TAGE.values() for i, a in enumerate(sp)}
TAG_ALIAS.update({a.casefold(): i for i, a in enumerate(
    ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag",
     "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])})
SPORT = {"kraft": "kraft", "strength": "kraft", "yoga": "yoga", "cardio": "cardio", "rad_indoor": "rad_indoor",
         "cycling": "rad_indoor", "rad": "rad_indoor"}
SPORT_EN = {"kraft": "strength", "yoga": "yoga", "cardio": "cardio", "rad_indoor": "cycling"}
W = {  # Schlüsselwörter je Sprache (geschrieben wird der erste Eintrag)
    "de": {"tage": "Tage", "wochen": "Wochen", "phase": "Phase", "seitenpause": "Seitenpause", "runden": "Runden",
           "saetze": "Sätze", "warmup": "Aufwärmen", "cooldown": "Cool-down", "rampe": "Rampe", "beschreibung": "Beschreibung",
           "aus": "aus", "seite": "je Seite", "puls": "Puls", "vorab": "vorab", "stoppuhr": "Stoppuhr", "bis": "bis",
           "woche": "Woche", "wochen_pl": "Wochen", "wdh": "Wdh", "satz": "Satz", "seiten": ["rechts", "links"],
           "oberkoerper": "oberkoerper", "unterkoerper": "unterkoerper"},
    "en": {"tage": "Days", "wochen": "Weeks", "phase": "Plan", "seitenpause": "Side rest", "runden": "Rounding",
           "saetze": "sets", "warmup": "Warm-up", "cooldown": "Cool-down", "rampe": "Ramp", "beschreibung": "Description",
           "aus": "off", "seite": "each side", "puls": "HR", "vorab": "before", "stoppuhr": "stopwatch", "bis": "until",
           "woche": "week", "wochen_pl": "weeks", "wdh": "rep", "satz": "set", "seiten": ["right", "left"],
           "oberkoerper": "upper", "unterkoerper": "lower"},
}
DAUER = r"(?:\d+(?:[.,]\d+)?\s*(?:s|sek|sec|min)|\d+:\d\d)"
ZAHL = r"\d+(?:[.,]\d+)?"


class KurzplanFehler(Exception):
    def __init__(self, fehler):
        self.fehler = fehler
        super().__init__("\n".join(fehler))


@dataclass
class Progression:
    art: str                 # kg | wdh | s | satz
    wert: float
    alle_n: int = 1
    bis: float | None = None


@dataclass
class Deload:
    wochen: list
    prozent: float | None = None
    saetze_minus: int | None = None


@dataclass
class KUebung:
    name: str
    garmin: str | None = None
    sets: int = 1
    reps: int | None = None
    reps_liste: list | None = None
    reps_bis: int | None = None            # Obergrenze einer Spanne 8-12
    hold: int | None = None
    lap: bool = False
    rest: int | None = None
    seiten: bool = False
    side_rest: int | None = None
    kg: float | None = None                # je Hantel, wenn hanteln gesetzt
    hanteln: int | None = None
    last_text: str | None = None           # "@Weste" o. ä.: nur Notiz
    puls: list | None = None
    vorab: bool = False
    notiz: str | None = None
    progression: list = field(default_factory=list)
    zeile: int = field(default=0, compare=False)


@dataclass
class KWorkout:
    name: str
    sport: str = "kraft"
    tage: list | None = None
    beschreibung: str | None = None
    warmup: object = None
    rampe: object = None
    cooldown: str | None = None
    uebungen: list = field(default_factory=list)
    zeile: int = field(default=0, compare=False)


@dataclass
class Kurzplan:
    tage: list
    wochen: int
    start: datetime.date
    phase: int
    seitenpause: int = 15
    runden: float = 2.5
    deloads: list = field(default_factory=list)
    workouts: list = field(default_factory=list)
    sprache: str = "de"


# ---------------- Zahlen und Zeiten ----------------
def zahl(text):
    x = float(text.replace(",", "."))
    return int(x) if x == int(x) else x


def sekunden(text):
    t = text.strip().lower().replace(" ", "")
    if ":" in t:
        m, s = t.split(":")
        return int(m) * 60 + int(s)
    m = re.fullmatch(rf"({ZAHL})(s|sek|sec|min)?", t)
    if not m:
        raise ValueError(text)
    v = float(m.group(1).replace(",", "."))
    return int(round(v * 60)) if m.group(2) == "min" else int(round(v))


def fmt_zahl(x, sprache):
    if x is None:
        return ""
    x = round(float(x), 3)
    s = str(int(x)) if x == int(x) else f"{x:g}"
    return s.replace(".", ",") if sprache == "de" else s


def fmt_dauer(s):
    if s < 60:
        return f"{s}s"
    return f"{s // 60}min" if s % 60 == 0 else f"{s // 60}:{s % 60:02d}"


def fmt_pause(s):
    return f"P{s // 60}min" if s >= 120 and s % 60 == 0 else f"P{s}"


def tage_lesen(text, nr, fehler):
    out = []
    for t in re.split(r"[,\s]+", text.strip()):
        if not t:
            continue
        if t.casefold() not in TAG_ALIAS:
            fehler.append(f"Zeile {nr}: Tag '{t}' unbekannt (Mo … So / Mon … Sun)")
            continue
        out.append(TAG_ALIAS[t.casefold()])
    return sorted(set(out))


# ---------------- Parser ----------------
def parse(text, quelle="Kurzplan"):
    """Text → Kurzplan. Sammelt alle Fehler und wirft KurzplanFehler (mit Zeilennummern)."""
    fehler = []
    kp = None
    workout = None
    workouts = []
    deloads = []
    for nr, roh in enumerate(text.splitlines(), 1):
        z = roh.strip()
        if not z or z == "#" or z.startswith("# "):
            continue
        if kp is None:
            kp = _kopf(z, nr, fehler)
            if kp is None:
                return _fehler(fehler or [f"Zeile {nr}: Kopfzeile erwartet (Tage: … | Wochen: … | Start: … | Phase: …)"])
            continue
        m = re.match(r"(?i)deload\s*:\s*(.+)$", z)
        if m:
            d = _deload(m.group(1), nr, fehler)
            if d:
                deloads.append(d)
            continue
        if z.startswith("##"):
            workout = _workout_kopf(z[2:].strip(), nr, fehler)
            if workout:
                workouts.append(workout)
            continue
        if workout is None:
            fehler.append(f"Zeile {nr}: vor der ersten Übung fehlt eine Workout-Zeile '## Name'")
            continue
        if _option(workout, z, nr, fehler):
            continue
        u = uebung_lesen(z, nr, fehler)
        if u:
            workout.uebungen.append(u)
    if kp is None:
        return _fehler(["Datei ist leer"])
    kp.deloads, kp.workouts = deloads, workouts
    pruefen(kp, fehler)
    if fehler:
        return _fehler(fehler)
    return kp


def _fehler(f):
    raise KurzplanFehler(f)


def _kopf(z, nr, fehler):
    teile = {}
    sprache = None
    for t in z.split("|"):
        m = re.match(r"\s*([^:]+?)\s*:\s*(.*?)\s*$", t)
        if not m:
            fehler.append(f"Zeile {nr}: '{t.strip()}' im Kopf nicht verstanden")
            continue
        k = m.group(1).casefold()
        if sprache is None and k != "start":           # das erste Schlüsselwort bestimmt die Sprache der Datei
            sprache = "en" if k in ("days", "weeks", "plan", "side rest", "rounding") else "de"
        schluessel = {"tage": "tage", "days": "tage", "wochen": "wochen", "weeks": "wochen", "start": "start",
                      "phase": "phase", "plan": "phase", "seitenpause": "seitenpause", "side rest": "seitenpause",
                      "runden": "runden", "rounding": "runden"}.get(k)
        if not schluessel:
            fehler.append(f"Zeile {nr}: '{m.group(1)}' im Kopf unbekannt")
            continue
        teile[schluessel] = m.group(2)
    if not {"tage", "wochen", "start", "phase"} <= set(teile):
        fehler.append(f"Zeile {nr}: Kopf braucht Tage, Wochen, Start und Phase")
        return None
    try:
        start = datetime.date.fromisoformat(teile["start"])
    except ValueError:
        fehler.append(f"Zeile {nr}: Start '{teile['start']}' ist kein Datum JJJJ-MM-TT")
        return None
    if start.weekday() != 0:
        fehler.append(f"Zeile {nr}: Start {start} ist kein Montag")
    try:
        kp = Kurzplan(tage=tage_lesen(teile["tage"], nr, fehler), wochen=int(teile["wochen"]), start=start,
                      phase=int(teile["phase"]), sprache=sprache or "de")
        if "seitenpause" in teile:
            kp.seitenpause = sekunden(teile["seitenpause"])
        if "runden" in teile:
            kp.runden = zahl(re.sub(r"\s*kg$", "", teile["runden"]))
    except ValueError as e:
        fehler.append(f"Zeile {nr}: Zahl erwartet ({e})")
        return None
    if kp.wochen < 1:
        fehler.append(f"Zeile {nr}: Wochen muss mindestens 1 sein")
    if kp.phase < 1:
        fehler.append(f"Zeile {nr}: Phase/Plan muss mindestens 1 sein")
    return kp


def _deload(text, nr, fehler):
    m = re.fullmatch(r"(?i)\s*(W\d+(?:\s*,\s*W?\d+)*)\s+(?:(-\s*" + ZAHL + r")\s*%|(?:sätze|saetze|sets)\s*-\s*(\d+))\s*", text)
    if not m:
        fehler.append(f"Zeile {nr}: Deload nicht verstanden – z. B. 'Deload: W4 -10%' oder 'Deload: W4,W8 Sätze -1'")
        return None
    wochen = [int(x) for x in re.findall(r"\d+", m.group(1))]
    if m.group(2):
        return Deload(wochen, prozent=abs(zahl(m.group(2).replace(" ", ""))))
    return Deload(wochen, saetze_minus=int(m.group(3)))


def _workout_kopf(text, nr, fehler):
    m = re.fullmatch(r"(.+?)\s*(?:\(([^)]*)\))?\s*(?:\[([^\]]+)\])?", text)
    name = m.group(1).strip() if m else text
    w = KWorkout(name=name, zeile=nr)
    if m and m.group(2):
        w.tage = tage_lesen(m.group(2), nr, fehler)
    if m and m.group(3):
        s = SPORT.get(m.group(3).strip().casefold())
        if not s:
            fehler.append(f"Zeile {nr}: Sportart '{m.group(3)}' unbekannt ({', '.join(sorted(set(SPORT)))})")
        else:
            w.sport = s
    return w


def _option(w, z, nr, fehler):
    m = re.match(r"(?i)(aufwärmen|aufwaermen|warm-up|warmup|cool-down|cooldown|rampe|ramp|beschreibung|description)\s*:\s*(.*)$", z)
    if not m:
        return False
    k, v = m.group(1).casefold(), m.group(2).strip()
    if k in ("aufwärmen", "aufwaermen", "warm-up", "warmup"):
        a = {"standard": "standard", "oberkoerper": "oberkoerper", "oberkörper": "oberkoerper", "upper": "oberkoerper",
             "unterkoerper": "unterkoerper", "unterkörper": "unterkoerper", "lower": "unterkoerper"}.get(v.casefold())
        if a:
            w.warmup = a
        else:
            t = re.fullmatch(rf"({DAUER})\s+(.+?)(?:\s+(?:Puls|HR)\s+(\d+)\s*[-–]\s*(\d+))?", v, re.I)
            if t:
                w.warmup = {"text": t.group(2), "time": sekunden(t.group(1))}
                if t.group(3):
                    w.warmup["puls"] = [int(t.group(3)), int(t.group(4))]
            else:
                w.warmup = v
    elif k in ("cool-down", "cooldown"):
        w.cooldown = v
    elif k in ("beschreibung", "description"):
        w.beschreibung = v
    else:
        if v.casefold() in ("aus", "off", "nein", "no"):
            w.rampe = False
        elif re.fullmatch(rf"{DAUER}(?:\s*-\s*{DAUER})*", v, re.I):
            w.rampe = {"hold": [sekunden(x) for x in v.split("-")]}
        elif re.fullmatch(r"\d+(?:\s*-\s*\d+)*", v):
            w.rampe = [int(x) for x in v.split("-")]
        else:
            fehler.append(f"Zeile {nr}: Rampe '{v}' nicht verstanden (aus | 1-2 | 5s-10s)")
    return True


ZUSAETZE = [
    ("vorab", r"\s+(?:vorab|before)$"),
    ("puls", r"\s+(?:Puls|HR)\s+(\d+)\s*[-–]\s*(\d+)$"),
    ("side_rest", rf"\s+(?:Seitenpause|side\s+rest)\s+({DAUER}|\d+)$"),
    ("seiten", r"\s+(?:je\s+Seite|each\s+side|per\s+side)$"),
    ("rest", rf"\s+(?:P\s*|rest\s+)({DAUER}|\d+)$"),
    ("last", r"\s+@(\S+)$"),
]
DOSIS = [
    ("spanne", r"\s+(\d+)\s*[x×]\s*(\d+)\s*[-–]\s*(\d+)$"),
    ("lap", r"\s+(\d+)\s*[x×]\s*(?:Stoppuhr|stopwatch)$"),
    ("hold", rf"\s+(\d+)\s*[x×]\s*({DAUER})$"),
    ("reps", r"\s+(\d+)\s*[x×]\s*(\d+)(?:\s*(?:Wdh|reps?))?$"),
    ("pyramide", r"\s+(\d+(?:\s*-\s*\d+)+)$"),
]
PROG = re.compile(rf"(?i)\+\s*({ZAHL})\s*(kg|wdh|reps?|s|sek|satz|sätze|saetze|sets?)\s*/\s*(?:(\d+)\s*)?"
                  rf"(?:woche|wochen|weeks?)(?:\s+(?:bis|until|to)\s+({ZAHL})\s*(kg|s|wdh|reps?|sätze|saetze|sets?)?)?")


def uebung_lesen(z, nr, fehler):
    """Eine Übungszeile. Reihenfolge: Notiz "…" heraus, an | trennen, Zusätze von rechts, Dosis, Name."""
    notizen = []

    def notiz(m):
        notizen.append(m.group(1).replace('\\"', '"'))
        return " "
    rest = re.sub(r'"((?:\\.|[^"\\])*)"', notiz, z)
    teile = [t.strip() for t in rest.split("|")]
    haupt, progs = teile[0], teile[1:]
    u = KUebung(name="", zeile=nr, notiz=" · ".join(n.strip() for n in notizen if n.strip()) or None)
    m = re.search(r"\s*\[([A-Za-z0-9_]+/[A-Za-z0-9_]+)\]", haupt)
    if m:
        u.garmin = m.group(1).upper()
        haupt = haupt[:m.start()] + haupt[m.end():]
    haupt = " " + " ".join(haupt.split())
    haupt = re.sub(rf"@\s*(?:(\d+)\s*[x×]\s*)?({ZAHL})\s*kg\b", lambda m: "@" + (m.group(1) + "x" if m.group(1) else "") + m.group(2) + "kg",
                   haupt, flags=re.I)
    gefunden = True
    while gefunden:
        gefunden = False
        for art, muster in ZUSAETZE:
            m = re.search(muster, haupt, re.I)
            if not m:
                continue
            gefunden = True
            haupt = haupt[:m.start()]
            try:
                if art == "vorab":
                    u.vorab = True
                elif art == "puls":
                    u.puls = [int(m.group(1)), int(m.group(2))]
                elif art == "side_rest":
                    u.side_rest = sekunden(m.group(1))
                elif art == "seiten":
                    u.seiten = True
                elif art == "rest":
                    u.rest = sekunden(m.group(1))
                elif art == "last":
                    if (f := _last(u, m.group(1))):
                        fehler.append(f"Zeile {nr}: {f}")
            except ValueError:
                fehler.append(f"Zeile {nr}: '{m.group(0).strip()}' nicht verstanden")
    for art, muster in DOSIS:
        m = re.search(muster, haupt, re.I)
        if not m:
            continue
        haupt = haupt[:m.start()]
        if art == "spanne":
            u.sets, u.reps, u.reps_bis = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if u.reps_bis <= u.reps:
                fehler.append(f"Zeile {nr}: Spanne {u.reps}-{u.reps_bis}: obere Zahl muss größer sein")
        elif art == "lap":
            u.sets, u.lap = int(m.group(1)), True
        elif art == "hold":
            u.sets, u.hold = int(m.group(1)), sekunden(m.group(2))
        elif art == "reps":
            u.sets, u.reps = int(m.group(1)), int(m.group(2))
        else:
            u.reps_liste = [int(x) for x in re.split(r"\s*-\s*", m.group(1))]
            u.sets = len(u.reps_liste)
        break
    else:
        fehler.append(f"Zeile {nr}: Dosis fehlt oder unverständlich – z. B. '3x10', '3x8-12', '3x45s', '3xStoppuhr', '5-4-4-4-4'")
        return None
    u.name = haupt.strip().rstrip(":").strip()
    if not u.name:
        fehler.append(f"Zeile {nr}: Übungsname fehlt")
    elif (m := re.search(r"(?i)(?:^|\s)(@\S*|P\d\S*|rest\s+\d|(?:Puls|HR)\s+\d|je\s+Seite|each\s+side|per\s+side|vorab|before|"
                         r"Seitenpause|side\s+rest|\[|\]|\||\")", u.name)):
        fehler.append(f"Zeile {nr}: '{m.group(1)}' steht im Namen – Zusätze (@, P, Seite, Puls …) gehören hinter die Dosis")
    for p in progs:
        m = PROG.fullmatch(p)
        if not m:
            fehler.append(f"Zeile {nr}: Progression '{p}' nicht verstanden – z. B. '+2,5kg/Woche', '+1 Wdh/Woche bis 12', '+5s/2 Wochen'")
            continue
        art = {"kg": "kg", "wdh": "wdh", "rep": "wdh", "reps": "wdh", "s": "s", "sek": "s"}.get(m.group(2).casefold(), "satz")
        einheit_bis = {"kg": "kg", "s": "s", "wdh": "wdh", "rep": "wdh", "reps": "wdh"}.get((m.group(5) or "").casefold(),
                                                                                          "satz" if m.group(5) else art)
        if einheit_bis != art:
            fehler.append(f"Zeile {nr}: '{p}': Einheit hinter 'bis' passt nicht zur Progression")
        bis = zahl(m.group(4)) if m.group(4) else None
        if bis is not None and art in ("wdh", "satz") and bis != int(bis):
            fehler.append(f"Zeile {nr}: '{p}': Wiederholungen und Sätze nur ganzzahlig")
        u.progression.append(Progression(art, zahl(m.group(1)), int(m.group(3) or 1), bis))
    return u


def _last(u, text):
    m = re.fullmatch(rf"(?:(\d+)\s*[x×]\s*)?({ZAHL})\s*kg", text, re.I)
    if m:
        u.hanteln = int(m.group(1)) if m.group(1) else None
        u.kg = zahl(m.group(2))
    elif re.match(r"[-+]?\d", text):
        return f"Gewicht '@{text}' nicht verstanden – z. B. @16kg, @2,5kg, @2x10kg"
    else:
        u.last_text = text
    return None


def pruefen(kp, fehler):
    namen = set()
    explizit = [w for w in kp.workouts if w.tage is not None]
    if explizit and len(explizit) != len(kp.workouts):
        fehler.append("Entweder alle Workouts mit Tagen '## Name (Mo,Fr)' oder keins (dann je Kopf-Tag ein Workout)")
    if not explizit and kp.workouts and len(kp.workouts) != len(kp.tage):
        fehler.append(f"{len(kp.workouts)} Workouts, aber {len(kp.tage)} Tage im Kopf: Tage am Workout angeben, z. B. '## Kraft A (Mo,Fr)'")
    for w in kp.workouts:
        if w.name in namen:
            fehler.append(f"Zeile {w.zeile}: Workout '{w.name}' doppelt")
        namen.add(w.name)
        for t in w.tage or []:
            if t not in kp.tage:
                fehler.append(f"Zeile {w.zeile}: Tag {TAGE[kp.sprache][t]} steht nicht in den Tagen im Kopf")
        if not w.uebungen:
            fehler.append(f"Zeile {w.zeile}: Workout '{w.name}' ohne Übungen")
        for u in w.uebungen:
            z = f"Zeile {u.zeile}: "
            if u.sets < 1 or (u.reps is not None and u.reps < 1) or (u.hold is not None and u.hold < 1) \
                    or any(r < 1 for r in u.reps_liste or []):
                fehler.append(z + "Sätze, Wiederholungen und Zeiten müssen mindestens 1 sein")
            if (u.rest is not None and u.rest < 1) or (u.side_rest is not None and u.side_rest < 1):
                fehler.append(z + "Pause mindestens 1 s (oder weglassen)")
            if u.kg is not None and u.kg <= 0 or (u.hanteln is not None and u.hanteln < 1):
                fehler.append(z + "Gewicht muss größer 0 sein")
            for p in u.progression:
                start = {"kg": u.kg, "wdh": u.reps if u.reps is not None else min(u.reps_liste or [0]),
                         "s": u.hold, "satz": u.sets}[p.art]
                if p.alle_n < 1 or p.wert <= 0:
                    fehler.append(z + "Progression: Schritt und Wochen müssen größer 0 sein")
                elif p.bis is not None and start is not None and p.bis < start:
                    fehler.append(z + f"Progression 'bis {fmt_zahl(p.bis, kp.sprache)}' liegt unter dem Startwert")
            if u.puls and not (40 <= u.puls[0] < u.puls[1] <= 220):
                fehler.append(f"Zeile {u.zeile}: Puls {u.puls[0]}-{u.puls[1]} außerhalb 40–220 oder unten ≥ oben")
            for p in u.progression:
                if u.lap:
                    fehler.append(f"Zeile {u.zeile}: Stoppuhr-Übung ohne Progression")
                elif p.art == "kg" and u.kg is None:
                    fehler.append(f"Zeile {u.zeile}: +kg ohne Gewicht (@…kg)")
                elif p.art == "s" and u.hold is None:
                    fehler.append(f"Zeile {u.zeile}: +s nur bei Haltezeit (3x45s)")
                elif p.art == "wdh" and u.reps is None and u.reps_liste is None:
                    fehler.append(f"Zeile {u.zeile}: +Wdh nur bei Wiederholungen")
    for d in kp.deloads:
        for n in d.wochen:
            if not 1 <= n <= kp.wochen:
                fehler.append(f"Deload W{n}: nur {kp.wochen} Wochen")
        if d.prozent is not None and not 0 < d.prozent < 100:
            fehler.append(f"Deload -{d.prozent}%: zwischen 0 und 100 %")
        if d.saetze_minus is not None and d.saetze_minus < 1:
            fehler.append("Deload: Sätze -N mit N ≥ 1")


# ---------------- Serializer (Normalform) ----------------
def schreibe(kp):
    s, w = kp.sprache, W[kp.sprache]
    kopf = [f"{w['tage']}: {','.join(TAGE[s][t] for t in kp.tage)}", f"{w['wochen']}: {kp.wochen}",
            f"Start: {kp.start.isoformat()}", f"{w['phase']}: {kp.phase}"]
    if kp.seitenpause != 15:
        kopf.append(f"{w['seitenpause']}: {fmt_dauer(kp.seitenpause)}")
    if kp.runden != 2.5:
        kopf.append(f"{w['runden']}: {fmt_zahl(kp.runden, s)}kg")
    out = [" | ".join(kopf)]
    for d in kp.deloads:
        wo = ",".join(f"W{n}" for n in d.wochen)
        out.append(f"Deload: {wo} -{fmt_zahl(d.prozent, s)}%" if d.prozent is not None else f"Deload: {wo} {w['saetze']} -{d.saetze_minus}")
    for wk in kp.workouts:
        out.append("")
        kopf = f"## {wk.name}"
        if wk.tage is not None:
            kopf += f" ({','.join(TAGE[s][t] for t in wk.tage)})"
        if wk.sport != "kraft":
            kopf += f" [{wk.sport if s == 'de' else SPORT_EN[wk.sport]}]"
        out.append(kopf)
        if wk.beschreibung:
            out.append(f"{w['beschreibung']}: {wk.beschreibung}")
        if wk.warmup is not None:
            out.append(f"{w['warmup']}: {_warmup_text(wk.warmup, s)}")
        if wk.rampe is not None:
            out.append(f"{w['rampe']}: {_rampe_text(wk.rampe, s)}")
        if wk.cooldown:
            out.append(f"{w['cooldown']}: {wk.cooldown}")
        out += [uebung_text(u, s) for u in wk.uebungen]
    return "\n".join(out) + "\n"


def _warmup_text(v, s):
    if isinstance(v, dict):
        t = f"{fmt_dauer(v['time'])} {v['text']}"
        return t + (f" {W[s]['puls']} {v['puls'][0]}-{v['puls'][1]}" if v.get("puls") else "")
    if v in ("oberkoerper", "unterkoerper"):
        return W[s][v]
    return v


def _rampe_text(v, s):
    if v is False:
        return W[s]["aus"]
    if isinstance(v, dict):
        return "-".join(fmt_dauer(x) for x in v["hold"])
    return "-".join(str(x) for x in v)


def dosis_text(u, s, sets=None, reps=None, hold=None):
    sets = u.sets if sets is None else sets
    if u.reps_liste is not None:
        return "-".join(str(x) for x in (reps if reps is not None else u.reps_liste))
    if u.lap:
        return f"{sets}x{W[s]['stoppuhr']}"
    if u.hold is not None:
        return f"{sets}x{fmt_dauer(hold if hold is not None else u.hold)}"
    r = reps if reps is not None else u.reps
    return f"{sets}x{r}-{u.reps_bis}" if u.reps_bis and reps is None else f"{sets}x{r}"


def last_text(u, s, kg=None):
    kg = u.kg if kg is None else kg
    if kg is not None:
        return f"@{u.hanteln}x{fmt_zahl(kg, s)}kg" if u.hanteln else f"@{fmt_zahl(kg, s)}kg"
    return f"@{u.last_text}" if u.last_text else ""


def uebung_text(u, s):
    w = W[s]
    teile = [u.name + (":" if re.search(r"\d\s*$", u.name) else "")]
    if u.garmin:
        teile.append(f"[{u.garmin}]")
    teile.append(dosis_text(u, s))
    if last_text(u, s):
        teile.append(last_text(u, s))
    if u.rest is not None:
        teile.append(fmt_pause(u.rest))
    if u.seiten:
        teile.append(w["seite"])
    if u.side_rest is not None:
        teile.append(f"{w['seitenpause']} {fmt_dauer(u.side_rest)}")
    if u.puls:
        teile.append(f"{w['puls']} {u.puls[0]}-{u.puls[1]}")
    if u.vorab:
        teile.append(w["vorab"])
    if u.notiz:
        teile.append('"' + u.notiz.replace('"', '\\"') + '"')
    z = " ".join(teile)
    for p in u.progression:
        einheit = {"kg": "kg", "s": "s", "wdh": f" {w['wdh']}", "satz": f" {w['satz']}"}[p.art]
        pro = f"/{w['woche']}" if p.alle_n == 1 else f"/{p.alle_n} {w['wochen_pl']}"
        z += f" | +{fmt_zahl(p.wert, s)}{einheit}{pro}" + (f" {w['bis']} {fmt_zahl(p.bis, s)}" if p.bis is not None else "")
    return z


# ---------------- Namen auflösen ----------------
def aufloesen(kp, idx):
    """Garmin-Schlüssel ergänzen (Kraft/Yoga). Liefert (neu_eingetragen, warnungen); mehrdeutig → KurzplanFehler."""
    import katalog as katalog_mod
    fehler, warn, neu = [], [], []
    for w in kp.workouts:
        if w.sport not in ("kraft", "yoga"):
            continue
        katalog = "Yoga" if w.sport == "yoga" else "Exercises"
        for u in w.uebungen:
            if u.garmin:
                if idx.get(u.garmin, katalog) is None:
                    fehler.append(f"Zeile {u.zeile}: [{u.garmin}] gibt es nicht im Katalog {katalog}")
                continue
            e, kand = idx.aufloesen(u.name, katalog)
            if e:
                u.garmin = e.schluessel
                genau = katalog_mod.normiere(u.name) in [katalog_mod.normiere(x) for x in e.namen()]
                neu.append(f"Zeile {u.zeile}: {u.name} → {e.anzeige(kp.sprache)} [{e.schluessel}]"
                           + ("" if genau else "  (nur Wortanfang – prüfen!)"))
            elif kand:
                fehler.append(f"Zeile {u.zeile}: '{u.name}' ist mehrdeutig: " + "; ".join(
                    f"{k.anzeige(kp.sprache)} [{k.schluessel}]" for k in kand) + " – genauer schreiben oder [KAT/NAME] angeben")
            else:
                warn.append(f"Zeile {u.zeile}: '{u.name}' nicht im Katalog – wird reiner Textschritt (ohne Muskelgruppen)")
    if fehler:
        raise KurzplanFehler(fehler)
    return neu, warn


# ---------------- Generator ----------------
def abrunden(x, schritt):
    return math.floor(x / schritt + 1e-9) * schritt


def schritte(kp, n, p):
    """Anzahl Progressionsschritte in Woche n (Deload-Wochen zählen nicht, eine Deload-Woche nimmt die Vorwoche)."""
    deload = {w for d in kp.deloads for w in d.wochen}
    bezug = n - 1 if n in deload else n
    return len([w for w in range(1, bezug) if w not in deload]) // p.alle_n


def werte(kp, u, n, deload=True):
    """sets, reps|reps_liste, hold, kg (je Hantel bzw. gesamt) der Woche n. deload=False: ohne Deload (Cardio)."""
    v = {"sets": u.sets, "reps": u.reps, "reps_liste": list(u.reps_liste) if u.reps_liste else None, "hold": u.hold, "kg": u.kg}
    for p in u.progression:
        k = schritte(kp, n, p)
        if p.art == "kg":
            v["kg"] = u.kg + k * p.wert
            if p.bis is not None:
                v["kg"] = min(v["kg"], p.bis)
        elif p.art == "wdh":
            grenze = p.bis if p.bis is not None else u.reps_bis
            if v["reps_liste"]:
                v["reps_liste"] = [int(min(r + k * p.wert, grenze) if grenze else r + k * p.wert) for r in u.reps_liste]
            else:
                v["reps"] = int(min(u.reps + k * p.wert, grenze) if grenze else u.reps + k * p.wert)
        elif p.art == "s":
            v["hold"] = int(min(u.hold + k * p.wert, p.bis) if p.bis is not None else u.hold + k * p.wert)
        else:
            v["sets"] = int(min(u.sets + k * p.wert, p.bis) if p.bis is not None else u.sets + k * p.wert)
    for d in kp.deloads if deload else []:
        if n not in d.wochen:
            continue
        if d.prozent is not None:
            f = 1 - d.prozent / 100
            if v["kg"] is not None:
                v["kg"] = abrunden(v["kg"] * f, kp.runden)
            if v["reps_liste"]:
                v["reps_liste"] = [max(1, math.floor(r * f)) for r in v["reps_liste"]]
            elif v["reps"] is not None:
                v["reps"] = max(1, math.floor(v["reps"] * f))
            if v["hold"] is not None:
                v["hold"] = max(5, int(abrunden(v["hold"] * f, 5)))
        else:
            if v["reps_liste"]:
                v["reps_liste"] = v["reps_liste"][:max(1, len(v["reps_liste"]) - d.saetze_minus)]
            v["sets"] = max(1, v["sets"] - d.saetze_minus)
    if v["reps_liste"]:
        v["sets"] = len(v["reps_liste"])
    return v


def tage_von(kp, wk):
    if wk.tage is not None:
        return wk.tage
    return [kp.tage[kp.workouts.index(wk)]]


def block(kp, u, n, sport="kraft"):
    s = kp.sprache
    v = werte(kp, u, n, sport == "kraft")
    b = {"name": u.name, "sets": v["sets"]}
    if v["reps_liste"]:
        b["reps"] = v["reps_liste"]
    elif u.lap:
        b["lap"] = True
    elif u.hold is not None:
        b["hold"] = v["hold"]
    else:
        b["reps"] = v["reps"]
    if u.rest is not None:
        b["rest"] = u.rest
    if u.seiten:
        b["sides"] = list(W[s]["seiten"])
    if u.side_rest is not None:
        b["side_rest"] = u.side_rest
    notiz = []
    if v["kg"] is not None:
        gesamt = v["kg"] * (u.hanteln or 1)
        b["kg"] = int(gesamt) if gesamt == int(gesamt) else round(gesamt, 2)
        if u.hanteln:
            notiz.append(f"{u.hanteln} × {fmt_zahl(v['kg'], s)} kg")
    elif u.last_text:
        notiz.append(u.last_text)
    if u.reps_bis and not u.reps_liste:
        notiz.append(f"{u.reps}–{u.reps_bis}")
    if u.notiz:
        notiz.append(u.notiz)
    if u.puls:
        b["puls"] = list(u.puls)
    if u.vorab:
        b["vor_hauptteil"] = True
    if notiz:
        b["note"] = " · ".join(notiz)
    if u.garmin:
        b["garmin"] = u.garmin
    return b


def woche(kp, n, quelle, beispiel=False):
    """Plan-JSON der Woche n. quelle = Pfad der Kurzplan-Datei (Herkunft, Schutz vor fremden Namen)."""
    mo = kp.start + datetime.timedelta(days=7 * (n - 1))
    so = mo + datetime.timedelta(days=6)
    ws = []
    for wk in kp.workouts:
        daten = [(mo + datetime.timedelta(days=t)).isoformat() for t in tage_von(kp, wk)]
        w = {"name": f"K{kp.phase} W{n} {wk.name}"}
        if wk.sport != "kraft":
            w["sport"] = wk.sport
        w["date"] = daten[0] if len(daten) == 1 else daten
        if wk.beschreibung:
            w["description"] = wk.beschreibung
        if wk.warmup is not None:
            w["warmup"] = wk.warmup
        if wk.rampe is not None:
            w["rampe"] = wk.rampe
        w["blocks"] = [block(kp, u, n, wk.sport) for u in wk.uebungen]
        if wk.cooldown:
            w["cooldown"] = wk.cooldown
        ws.append(w)
    plan = {}
    if beispiel:
        plan["_hinweis"] = "Beispiel – erzeugt aus einem Beispiel-Kurzplan, kein Trainingsplan für dich."
    deload = any(n in d.wochen for d in kp.deloads)
    plan["_info"] = (f"K{kp.phase} Woche {n}{' (Deload)' if deload else ''} ({mo:%d.%m.}–{so:%d.%m.%Y}), erzeugt von kurzplan.py "
                     f"aus {Path(quelle).name}. Nicht von Hand ändern, sondern die Kurzplan-Datei anpassen und neu erzeugen.")
    plan["_quelle"] = quelle
    plan["zeitraum"] = [mo.isoformat(), so.isoformat()]
    plan["seitenpause"] = kp.seitenpause
    plan["workouts"] = ws
    return plan


# ---------------- Vorschau ----------------
def vorschau(kp, idx=None, aus=print):
    s = kp.sprache
    deload = {w for d in kp.deloads for w in d.wochen}
    ende = kp.start + datetime.timedelta(days=7 * kp.wochen - 1)
    aus(f"K{kp.phase}: {kp.wochen} Wochen, {kp.start:%d.%m.%Y}–{ende:%d.%m.%Y}, "
        f"{','.join(TAGE[s][t] for t in kp.tage)}" + (f", Deload {','.join(f'W{n}' for n in sorted(deload))}" if deload else ""))
    for wk in kp.workouts:
        aus(f"\n## {wk.name}  ({','.join(TAGE[s][t] for t in tage_von(kp, wk))}{', ' + wk.sport if wk.sport != 'kraft' else ''})")
        kopf = "  " + " " * 34 + "".join(f"{'W' + str(n) + ('*' if n in deload else ''):>12}" for n in range(1, kp.wochen + 1))
        aus(kopf)
        for u in wk.uebungen:
            zellen = []
            for n in range(1, kp.wochen + 1):
                v = werte(kp, u, n, wk.sport == "kraft")
                z = dosis_text(u, s, v["sets"], v["reps_liste"] if v["reps_liste"] else v["reps"], v["hold"])
                if v["kg"] is not None:
                    z += f"@{fmt_zahl(v['kg'], s)}"
                zellen.append(f"{z:>12}")
            name = u.name if len(u.name) <= 32 else u.name[:31] + "…"
            aus(f"  {name:32}  " + "".join(zellen) + ("" if u.garmin else "   (Text)"))
    if idx is None:
        return
    import katalog
    aus("\nMuskelgruppen je Woche (Arbeitssätze; Hauptmuskel / Hilfsmuskel getrennt, Aufwärmen zählt nicht):")
    for n in sorted({1, kp.wochen} | ({min(deload)} if deload else set())):
        haupt, hilf = {}, {}
        for wk in kp.workouts:
            mal = len(tage_von(kp, wk))
            for u in wk.uebungen:
                e = idx.get(u.garmin, "Yoga" if wk.sport == "yoga" else "Exercises") if u.garmin else None
                if not e:
                    continue
                saetze = werte(kp, u, n, wk.sport == "kraft")["sets"] * mal
                for m in e.muskeln["primaer"]:
                    haupt[m] = haupt.get(m, 0) + saetze
                for m in e.muskeln["sekundaer"]:
                    hilf[m] = hilf.get(m, 0) + saetze
        aus(f"  W{n}{'*' if n in deload else ''}  Haupt: " + ", ".join(
            f"{katalog.muskeln_text([m], s)} {x}" for m, x in sorted(haupt.items(), key=lambda t: -t[1])))
        if hilf:
            aus("       Hilfs: " + ", ".join(f"{katalog.muskeln_text([m], s)} {x}" for m, x in sorted(hilf.items(), key=lambda t: -t[1])))


# ---------------- Dateien und Kollisionen ----------------
def zielordner(arg):
    if arg:
        return Path(arg)
    return pfade.SCHREIBEN / "plaene" if pfade.BEISPIELMODUS else pfade.DATEN


def kollisionen(kp, ziel, quelle, log_datei, uebernehmen=False):
    """Harter Abbruch, wenn Namen oder Dateien dieses Kurzplans schon einem anderen Plan gehören (andere Datei bzw.
    anderer Pfad). uebernehmen=True: ausdrücklich gewollt, z. B. nach Umbenennen der Datei."""
    if uebernehmen:
        return
    fehler = []
    for f in sorted(ziel.glob(f"k{kp.phase}_w*.json")):
        if not re.fullmatch(rf"k{kp.phase}_w\d+\.json", f.name):
            continue
        try:
            q = json.loads(f.read_text(encoding="utf-8")).get("_quelle")
        except (ValueError, OSError):
            q = None
        if q != quelle:
            fehler.append(f"{f.name} stammt aus '{q or 'unbekannt'}', nicht aus {quelle} – andere Plan-Nummer wählen "
                          "(Phase: …); nach Umbenennen der eigenen Datei: --uebernehmen")
    if log_datei.exists():
        namen = {f"K{kp.phase} W{n} {wk.name} ·S" for n in range(1, kp.wochen + 1) for wk in kp.workouts}
        for e in json.loads(log_datei.read_text(encoding="utf-8")):
            if e["name"] in namen and e.get("quelle") != quelle:
                fehler.append(f"Workout '{e['name']}' gibt es schon in Garmin (aus '{e.get('quelle') or 'anderem Plan'}') – "
                              "andere Plan-Nummer wählen; nach Umbenennen der eigenen Datei: --uebernehmen")
    if fehler:
        raise KurzplanFehler(fehler)


def uhr_warnung(kp):
    """~24 Plätze auf der Uhr: Warnung, wenn in 4 Wochen mehr als 20 verschiedene Workouts geplant sind."""
    je_woche = len(kp.workouts)
    n = je_woche * min(4, kp.wochen)
    if n > 20:
        return f"{n} verschiedene Workouts in 4 Wochen – manche Uhren speichern nur etwa 24 (docs/grenzen.md)."
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.split("\n")[2:]))
    ap.add_argument("datei", help="Kurzplan (.plan.txt)")
    ap.add_argument("--vorschau", action="store_true", help="nur anzeigen, nichts schreiben")
    ap.add_argument("--ziel", help="Ordner für k<N>_w<W>.json (Standard: Datenordner)")
    ap.add_argument("--ueberschreiben", action="store_true", help="vorhandene Wochen-Dateien dieses Kurzplans ersetzen")
    ap.add_argument("--eintragen", action="store_true", help="ergänzte Garmin-Schlüssel in die Kurzplan-Datei schreiben")
    ap.add_argument("--trocken", action="store_true", help="nach dem Erzeugen Garmin-Trockenlauf je Woche")
    ap.add_argument("--planen", action="store_true", help="nach dem Erzeugen hochladen und einplanen")
    ap.add_argument("--wochen", help="nur diese Wochen, z. B. 1,2")
    ap.add_argument("--uebernehmen", action="store_true",
                    help="Dateien/Workouts dieser Plan-Nummer aus einer anderen Kurzplan-Datei übernehmen (z. B. nach Umbenennen)")
    ap.add_argument("--beispiel", action="store_true", help="im Beispielmodus trotzdem mit dem Garmin-Konto arbeiten")
    a = ap.parse_args()
    pfade.hinweis()
    datei = Path(a.datei)
    quelle = str(datei.resolve())
    beispiel = pfade.BEISPIEL in datei.resolve().parents
    try:
        kp = parse(datei.read_text(encoding="utf-8"), quelle)
        import katalog
        idx = katalog.Index()
        neu, warn = aufloesen(kp, idx)
    except KurzplanFehler as e:
        sys.exit(f"{datei.name}: Fehler\n  " + "\n  ".join(e.fehler))
    for x in warn:
        print("Hinweis:", x)
    if (w := uhr_warnung(kp)):
        print("Hinweis:", w)
    if a.vorschau:
        vorschau(kp, idx)
        return
    for x in neu:
        print("Zugeordnet:", x)
    if neu and a.eintragen:
        if pfade.BEISPIELMODUS and beispiel:
            sys.exit("Beispielmodus: beispiel/ bleibt unverändert – Datei erst kopieren, dann --eintragen.")
        datei.write_text(schreibe(kp), encoding="utf-8")
        print(f"{datei.name}: Schlüssel eingetragen ({len(neu)})")
    elif neu:
        print("--eintragen schreibt die Schlüssel in die Datei (Normalform, Kommentare entfallen).")
    ziel = zielordner(a.ziel)
    wochen = list(range(1, kp.wochen + 1))
    if a.wochen:
        try:
            wochen = sorted({int(x) for x in a.wochen.split(",") if x.strip()})
        except ValueError:
            sys.exit(f"--wochen: Zahlen mit Komma, z. B. 1,2 – nicht '{a.wochen}'")
        if not wochen or not all(1 <= n <= kp.wochen for n in wochen):
            sys.exit(f"--wochen: nur 1 bis {kp.wochen}")
    try:
        kollisionen(kp, ziel, quelle, pfade.ERSTELLT, a.uebernehmen)
    except KurzplanFehler as e:
        sys.exit("Abbruch, nichts geschrieben:\n  " + "\n  ".join(e.fehler))
    vorhanden = [n for n in wochen if (ziel / f"k{kp.phase}_w{n}.json").exists()]
    if vorhanden and not a.ueberschreiben:
        sys.exit(f"Gibt es schon in {ziel}: " + ", ".join(f"k{kp.phase}_w{n}.json" for n in vorhanden)
                 + " – mit --ueberschreiben ersetzen.")
    ziel.mkdir(parents=True, exist_ok=True)
    dateien = []
    for n in wochen:
        f = ziel / f"k{kp.phase}_w{n}.json"
        f.write_text(json.dumps(woche(kp, n, quelle, beispiel), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        dateien.append(f)
        print(f"{f.name}: {len(kp.workouts)} Workouts")
    print(f"→ {ziel}")
    if not (a.trocken or a.planen):
        print(f"Weiter: python3 kurzplan.py {a.datei} --trocken   bzw.   --planen")
        return
    import garmin_upload as gu
    for f in dateien:
        print(f"\n=== {f.name} ===")
        plan = json.loads(f.read_text(encoding="utf-8"))
        weg, payloads, zeitraum = gu.vorbereiten(plan, f)
        if a.trocken:
            gu.trocken_schreiben(payloads, f)
        else:
            gu.hochladen(weg, payloads, zeitraum, planen=True, beispiel=a.beispiel, quelle=quelle)


if __name__ == "__main__":
    main()
