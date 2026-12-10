#!/usr/bin/env python3
"""
ICS einer Phase (Kalender/phaseN_*.ics) -> Wochen-Plandateien pN_w1.json … für garmin_upload.py.

  python3 ics_zu_wochen.py beispiel/phase1_beispiel.ics --ziel /tmp/p1     # Beispiel (ohne einstellungen.json)
  python3 ics_zu_wochen.py phase2_meinplan.ics                # Datei im Kalender-Ordner (einstellungen.json)
  python3 ics_zu_wochen.py phase1_meinplan.ics --start 2030-01-14   # ganze Phase auf einen anderen Montag
  python3 ics_zu_wochen.py … --ueberschreiben     # vorhandene pN_w*.json ersetzen (sonst Abbruch)

Alles, was sich von Woche zu Woche ändert, kommt aus der ICS (Sätze, Wiederholungen, Pyramiden, Haltezeiten,
Pausen, RIR, Gewichte, Deload, Tests, neue Blöcke). Was die ICS nicht kennt (Garmin-Schlüssel, Kurzname, lap,
vor_hauptteil, Standardnotiz, Reihenfolge der Termine, Yin Cool Down), steht in uebungen.json – je Übung bzw.
Termin-Art ein Eintrag, ohne Wochenwerte.

Regeln (docs/ics-format.md): Beschwerde-Block (Name in uebungen.json "beschwerde", z. B. "Reha-Block") aus dem
Training gelöst (eigenes Workout, nach dem Training bzw. allein), Yin Cool Down nach jedem Krafttag, Aufwärmen "standard" mit rampe, Reihenfolge am Tag laut REIHE.
Nicht in Garmin: INFO, Ruhetag, Wochencheck, Maße + Fotos.

Unbekannte Zeilen oder Übungen: keine Vermutung. Das Workout wird nicht geschrieben, die Meldung erscheint am Ende
(Datum, Termin, Zeile), Fehlercode 2.

Testwerte (ab Phase 2): Der Konverter liest die Test-Zeilen aus dem Tagebuch der letzten Testwoche
(trainingstagebuch_*_phase<N-1>-woche*.csv, die letzte mit TEST-Zeilen), fragt jeden Wert ab und speichert ihn in testwerte.json. Pyramiden
mit "hier angenommen X" werden verschoben: neu = ICS + (halbe Maximalzahl – X/2). Ohne testwerte.json gelten die
Annahmen der ICS. Bedingungen aus der ICS ("wenn der letzte Test ≥ 14 …", "NUR wenn … <Beschwerde> ≤ 2/10") werden
geprüft; was sich dadurch ändert, wird gezeigt und erst nach Rückfrage geschrieben.
Ausführliche Anleitung: docs/ics-format.md und docs/skripte.md
"""
import argparse, copy, csv, datetime, json, math, re, sys
from pathlib import Path

import pfade

HIER = Path(__file__).resolve().parent
UEBUNGEN = pfade.UEBUNGEN
TESTWERTE = pfade.TESTWERTE
TAGEBUCH_ORDNER = pfade.TAGEBUCH
# Beschwerde-Block (z. B. Reha für eine Sehne): Wörter aus uebungen.json "beschwerde", hier neutrale Vorgaben.
# wort: steht in der ICS in Bedingungen ("UND der <wort> ≤ 2/10 ist", "NUR wenn <wort> 8 Wochen ≤ 1/10 …"),
# block: Name des Blocks bzw. Termins, tagebuch_feld: Tagebuch-Zeile mit dem Morgenwert 0–10,
# tageszustand: Text vorn in der Notiz, wenn ein Block nur bei ruhiger Beschwerde läuft.
BESCHWERDE = {"wort": "Schmerz", "block": "Reha-Block", "tagebuch_feld": "Schmerz morgens",
              "tageszustand": "nur bei geringem Schmerz"}
COOLDOWN_ANZEIGE = "Yin Cool Down"
BEISPIEL_ICS = False   # ICS mit "BEISPIEL …"-Zeilen: Plan-Dateien bekommen einen _hinweis     # uebungen.json "cooldown_anzeige": Text in "Danach: …, dann <hier>."
TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
REIHE = ["handstand", "gehen", "yoga", "aufwaermen", "kraft", "beschwerde", "yin_cd", "ausdauer", "yin"]   # Reihenfolge am Tag
OBERKOERPER = ("Oberkörper", "TEST Zug", "TEST Druck")   # wie garmin_upload.OBERKOERPER: Aufwärmen oberkoerper
AUFWAERM_NAME = {"oberkoerper": "Oberkörper", "unterkoerper": "Unterkörper"}   # eigenes Aufwärm-Workout (regel_workouts)
LAP_STANDARD_PAUSE = 180    # Standortbestimmung/Test ohne Pausenangabe
EINFAHREN_STANDARD = 600    # "40 min locker, darin …" ohne eigene Einfahrzeit


class Unbekannt(Exception):
    pass


# ---------------- ICS lesen ----------------
def termine(pfad):
    text = re.sub(r"\r?\n[ \t]", "", Path(pfad).read_text(encoding="utf-8"))
    un = lambda s: re.sub(r"\\([,;\\nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), s)
    out = []
    for ev in text.split("BEGIN:VEVENT")[1:]:
        feld = lambda k: (re.search(rf"\n{k}[^:\n]*:(.*)", ev) or [None, ""])[1].strip()
        out.append({"start": datetime.datetime.strptime(feld("DTSTART")[:15], "%Y%m%dT%H%M%S"),
                    "summary": un(feld("SUMMARY")), "zeilen": un(feld("DESCRIPTION")).split("\n")})
    return sorted(out, key=lambda e: e["start"])


# ---------------- Zahlen und Texte ----------------
def sekunden(wert, einheit):
    return int(round(float(wert.replace(",", ".")) * (60 if einheit == "min" else 1)))


def pause(text):
    m = re.search(r"Pause (\d+)(?:–(\d+))? (min|s)\b", text)
    if not m:
        return None
    lo = sekunden(m.group(1), m.group(3))
    return (lo + sekunden(m.group(2), m.group(3))) // 2 if m.group(2) else lo


def kurz(t):
    """Notiztext für die Uhr: '3 × 12' -> '3×12', Satzzeichen am Rand weg."""
    t = re.sub(r"(\d) × (\d)", r"\1×\2", t).strip(" ,.;:–")
    if t.startswith("(") and t.endswith(")") and t.count("(") == 1:
        t = t[1:-1]
    return t


def teile(*xs):
    out = []
    for x in xs:
        for t in ([x] if isinstance(x, str) else x or []):
            t = kurz(t or "")
            if t and t not in out:
                out.append(t)
    return out


# ---------------- Zuordnung ----------------
class Zuordnung:
    def __init__(self, pfad):
        if not Path(pfad).exists():
            sys.exit(f"uebungen.json fehlt: {pfad} – Vorlage beispiel/uebungen.json in den Datenordner kopieren "
                     "und anpassen (docs/ics-format.md).")
        self.d = json.loads(Path(pfad).read_text(encoding="utf-8"))
        self.uebungen = self.d["uebungen"]

    def termin(self, name):
        for t in self.d["termine"]:
            if re.search(t["muster"], name):
                return t
        return None

    def uebung(self, text, abschnitt):
        """Längster passender ICS-Name; Einträge mit 'abschnitt' gelten nur dort."""
        best = None
        for u in self.uebungen:
            if u.get("abschnitt") and abschnitt not in u["abschnitt"]:
                continue
            for a in u["ics"]:
                if text.startswith(a) and (not best or len(a) > len(best[1])):
                    best = (u, a)
        return best


# ---------------- Dosierung ----------------
DOSIS = [
    ("pyramide", r"(\d+) Sätze: (\d+(?:-\d+)+)(?: \(([^)]*)\))?"),
    ("kurz", r"(\d+) kurze Sätze à (\d+)(?:–(\d+))? s"),
    ("statt", r"(\d+) Sätze statt (\d+)"),
    ("saetze", r"(\d+) × (\d+(?:,\d+)?)(?:–(\d+(?:,\d+)?))?(?: (s|min)\b)?(?! kg)"),
    ("versuche", r"(\d+) Versuche?(?! auf Zeit)"),
    ("zeitversuch", r"1 Versuch auf Zeit"),
    ("satz_reserve", r"1 Satz mit 1 Wiederholung Reserve"),
]
GEWICHT = [r"mit (Weste (?:\d+ Blöcke \(≈ \d+(?:,\d+)? kg\)|voll \(\d+ Blöcke\) \+ (?:\d+ × )?\d+(?:,\d+)? kg Hanteln))",
           r"mit (Weste \+\d+(?:,\d+)?(?: bis \d+(?:,\d+)?)?) kg", r"mit (\d+ × \d+(?:,\d+)?|\d+(?:,\d+)?(?:–\d+(?:,\d+)?)?) kg",
           r"^,? ?(\d+(?:,\d+)?) kg(?=:)", r"mit (Weste)\b"]


def dosis(rest):
    """Dosierung aus dem Text hinter dem Übungsnamen. Liefert dict und den übrigen Text (Zusatz)."""
    d = {}
    for muster in GEWICHT:
        m = re.search(muster, rest)
        if m:
            d["gewicht"] = m.group(1).replace(" × ", "×") + ("" if m.group(1) == "Weste" or "Blöcke" in m.group(1) else " kg")
            rest = rest[:m.start()] + rest[m.end():]
            break
    m = re.search(r"\bauf (\d+(?:–\d+)?) cm\b", rest)
    if m:
        d["hoehe"] = f"{m.group(1)} cm"
        rest = rest[:m.start()] + rest[m.end():]
    if re.search(r"Gewicht wie letzte Woche", rest):
        d["wie_vorwoche"] = True
        rest = re.sub(r",? ?Gewicht wie letzte Woche", "", rest)
    for art, muster in DOSIS:
        m = re.search(muster, rest)
        if not m:
            continue
        g = m.groups()
        if art == "pyramide":
            d.update(sets=int(g[0]), reps=[int(x) for x in g[1].split("-")], annahme_text=g[2])
        elif art == "kurz":
            d.update(sets=int(g[0]), hold=int(g[1]), spanne=f"{g[1]}–{g[2]} s" if g[2] else None, kurz=True)
        elif art == "statt":
            d.update(sets=int(g[0]), statt=int(g[1]))
        elif art == "saetze":
            if g[3]:
                d.update(sets=int(g[0]), hold=sekunden(g[1], g[3]), spanne=f"{g[1]}–{g[2]} {g[3]}" if g[2] else None)
            else:
                d.update(sets=int(g[0]), reps=int(g[1]), spanne=f"{g[1]}–{g[2]}" if g[2] else None)
        elif art == "versuche":
            d.update(sets=int(g[0]), versuche=True)
        elif art in ("zeitversuch", "satz_reserve"):
            d.update(sets=1, lap=True)
        rest = rest[:m.start()] + " " + rest[m.end():]
        break
    if re.search(r"\bje Seite\b", rest):
        d["je_seite"] = True
        rest = re.sub(r",? ?\bje Seite\b", "", rest)
    zusatz = [kurz(x) for x in re.split(r" – |; |: |\. ", rest) if kurz(x)]
    return d, zusatz


def block(u, alias, text, intens, folgezeilen, abschnitt, meldung):
    """Ein Block im Plan-Format aus einer Übungszeile."""
    rest = text[len(alias):]
    d, zusatz = dosis(rest)
    b = {"name": u["name"], "sets": d.get("sets", u.get("sets", 1))}
    art = u.get("art")
    if d.get("lap") or art == "lap" or (d.get("versuche") and u.get("versuche") != "reps"):
        b["lap"] = True
    elif "hold" in d:
        b["hold"] = d["hold"]
    elif "reps" in d:
        b["reps"] = d["reps"]
    elif d.get("versuche") and u.get("versuche") == "reps":
        b.update(sets=1, reps=d["sets"])
    elif "statt" in d or d.get("wie_vorwoche"):
        b["_vorwoche"] = True
    elif "hold" in u or "reps" in u:
        b.update({k: u[k] for k in ("hold", "reps") if k in u})
    else:
        meldung(f"keine Dosierung erkannt: {text}")
    if u.get("rest") is not None:
        b["rest"] = u["rest"]
    if intens.get("pause") is not None:
        b["rest"] = intens["pause"]
    if u.get("sides") and (d.get("je_seite") or u.get("immer_seiten")):
        b["sides"] = u["sides"]
    if u.get("side_rest") is not None:
        b["side_rest"] = u["side_rest"]
    gewicht = d.get("gewicht")          # Gewicht und Höhe stehen in der Notiz, nie im Übungsnamen
    vorn = []
    if isinstance(d.get("reps"), list):
        annahme = d.get("annahme_text") or ""
        vorn.append("-".join(map(str, d["reps"])))
        vorn.append(re.sub(r", hier angenommen (\d+)", r" (angenommen \1)", annahme))
    spanne = d.get("spanne")
    erste = ", ".join(x for x in [spanne] + zusatz[:1] if x)
    b["note"] = " · ".join(teile([x for x in (gewicht, d.get("hoehe")) if x], u.get("note_vorn"), vorn,
                                 erste, zusatz[1:], intens.get("text"), folgezeilen, u.get("note")))
    if not b["note"]:
        del b["note"]
    if u.get("garmin"):
        b["garmin"] = u["garmin"]
    if u.get("vor_hauptteil") or abschnitt in ("athletik", "springseil"):
        b["vor_hauptteil"] = True
    if d.get("annahme_text"):
        m = re.search(r"hier angenommen (\d+)", d["annahme_text"])
        if m:
            b["_annahme"] = int(m.group(1))
    b["_uebung"] = u["name"]
    b["_gewicht"] = gewicht
    b["_wie_vorwoche"] = d.get("statt") or d.get("wie_vorwoche")
    if u.get("rampe"):
        b["_rampe"] = u["rampe"]
    return b


def zerlege_zeile(text):
    """'Name – Dosis | RIR 2 | Pause 2 min' -> (Text vor dem ersten '|', {'text': Intensität, 'pause': s})."""
    stuecke = text.split(" | ")
    intens = {"text": [], "pause": None}
    for s in stuecke[1:]:
        p = pause(s)
        if p is not None and s.startswith("Pause"):
            intens["pause"] = p
        else:
            intens["text"].append(s)
    return stuecke[0], intens


# ---------------- Termin -> Workout ----------------
KOPF = [  # (Muster, Abschnitt) – Zeilen, die einen Abschnitt beginnen
    (r"^Aufwärmen\b.*:$", "aufwaermen"),
    (r"^Hauptteil:$", "haupt"),
    (r"^ATHLETIK-BLOCK\b.*:$", "athletik"),
    (r"^Block \d+ min:$", "block"),
    (r"^Tests\b.*:$", "test"),
    (r"TESTS \(.*\):$", "funktionstest"),
    (r"^Regeln:$", "regeln"),
    (r"^STANDORTBESTIMMUNG vor dem Hauptteil:$", "standort"),
    (r"^Danach [\d–]+ min Armbalancen\b.*:$", "armbalancen"),
    (None, "beschwerde"),        # "[A) |Danach: ]<block> (ca. N min):" – Muster aus BESCHWERDE, siehe kopf_muster()
]


def kopf_muster():
    blk = re.escape(BESCHWERDE["block"])
    return [(p if p else rf"^(?:[A-Z]\) |Danach: )?{blk} \(ca\. \d+ min\):$", a) for p, a in KOPF]
IGNORIEREN = [r"^Garmin: ", r"^BEISPIEL\b", r"^$"]   # BEISPIEL: Hinweiszeile der Beispiel-ICS


def termin_zu_workout(ev, z, phase, woche, meldungen, vorwoche):
    m = re.match(r"P(\d+) W(\d+) (.+?)(?: \| (.+))?$", ev["summary"])
    name = m.group(3)
    kopf_extra = [x.strip() for x in (m.group(4) or "").split(" | ")]
    dauer = next((x for x in kopf_extra if x.endswith("min")), "")
    ort = f"{ev['start']:%d.%m.%Y} {ev['summary']}"
    fehler = []
    meldung = lambda t: fehler.append(f"{ort}: {t}")
    t = z.termin(name)
    if t is None:
        meldungen.append(f"{ort}: Termin-Art unbekannt (uebungen.json 'termine')")
        return None
    if t["kategorie"] == "nicht_in_garmin":
        return None
    w = {"name": f"P{phase} W{woche} {name}"}
    if t.get("in_garmin") is False:
        w["in_garmin"] = False
    if t.get("sport"):
        w["sport"] = t["sport"]
    beschreibung, bloecke, beschwerde, warm_eintraege = [], [], [], []
    warmup = None
    cooldown = None
    abschnitt = None
    deload_versuche = set()       # Abschnitte mit "halbe Versuchszahl"
    bedingungen = []
    test_pause = None
    zeilen = ev["zeilen"]
    i = 0
    while i < len(zeilen):
        zeile = zeilen[i].rstrip()
        folge = []
        while i + 1 < len(zeilen) and zeilen[i + 1].startswith("   "):
            folge.append(zeilen[i + 1].strip())
            i += 1
        i += 1
        if any(re.search(p, zeile) for p in IGNORIEREN):
            if zeile == "":
                abschnitt = None if abschnitt in ("regeln",) else abschnitt
            continue
        kopf = next((a for p, a in kopf_muster() if re.search(p, zeile)), None)
        if kopf:
            abschnitt = kopf
            if kopf == "funktionstest":
                beschreibung.append(zeile.rstrip(":") + ".")
                wm = re.search(r"gleiches (\d+)-min-Aufwärmen", zeile)
                if wm:
                    warmup = {"text": wm.group(0), "time": sekunden(wm.group(1), "min")}
            if kopf == "test":
                tp = re.search(r"(\d+) min(?: Pause)? zwischen den Tests", zeile)
                test_pause = sekunden(tp.group(1), "min") if tp else None
            continue
        m2 = re.match(r"^Aufwärmen (\d+) min:? (.+?)\.?$", zeile)
        if m2:                                       # Handstand: "Aufwärmen 3 min: Handgelenksroutine"
            warmup = {"text": m2.group(2), "time": sekunden(m2.group(1), "min")}
            abschnitt = None
            continue
        m2 = re.match(r"^STANDORTBESTIMMUNG vor dem Hauptteil: (.+)$", zeile)
        if m2:
            zeile, abschnitt = "- " + m2.group(1), "standort"
        m2 = re.match(rf"^Danach leicht: (.+?), ({re.escape(BESCHWERDE['block'])} \(ca\. \d+ min\):)$", zeile)
        if m2:
            for teil in m2.group(1).split(", "):
                b = uebungszeile(teil, "danach", [], z, meldung)
                if b:
                    b["note"] = " · ".join(teile(b.get("note"), "leicht"))
                    bloecke.append(b)
            abschnitt = "beschwerde"
            continue
        m2 = re.match(r"^Danach L-Sit: (.+)$", zeile)
        if m2:
            b = uebungszeile("L-Sit " + m2.group(1), "danach", folge, z, meldung)
            if b:
                bloecke.append(b)
            continue
        m2 = re.match(r"^Springseil: (.+)$", zeile)
        if m2:
            b = uebungszeile("Springseil " + m2.group(1), "springseil", folge, z, meldung)
            if b:
                bloecke.append(b)
            continue
        m2 = re.match(r"^Cool-Down (\d+) min: (.+)$", zeile)
        if m2:
            cooldown = f"{m2.group(1)} min: " + " · ".join(kurz(x) for x in m2.group(2).split(", "))
            continue
        if re.match(r"^DELOAD: .*halbe Versuchszahl", zeile):
            ziel = re.search(r"(\w+) nur halbe Versuchszahl", zeile)
            deload_versuche.add(ziel.group(1).lower() if ziel and ziel.group(1) != "DELOAD" else abschnitt)
            beschreibung.append(zeile)
            continue
        item = re.match(r"^(?:([A-Z])\)|(\d+)\)|-) (.+)$", zeile)
        if item and abschnitt not in ("regeln",):
            text = item.group(3)
            if abschnitt == "aufwaermen":
                if any(text.startswith(a) for a in z.d["aufwaermen_ics"]):
                    warm_eintraege.append(text)
                    continue
                b = uebungszeile(text, "aufwaermen", folge, z, meldung)
                if b:
                    b["vor_hauptteil"] = True
                    bloecke.append(b)
                continue
            ab = abschnitt or "frei"
            if ab == "block" and item.group(2) is None:
                ab = "frei"
            b = uebungszeile(text, ab, folge, z, meldung, bedingungen)
            if b:
                if ab == "test" and "rest" not in b:
                    b["rest"] = test_pause if test_pause is not None else LAP_STANDARD_PAUSE
                if ab == "standort" and "rest" not in b:
                    b["rest"] = LAP_STANDARD_PAUSE
                (beschwerde if ab == "beschwerde" else bloecke).append(b)
                b["_abschnitt"] = ab
            continue
        if abschnitt == "regeln" and item:
            beschreibung.append(item.group(3))
            continue
        if abschnitt == "standort" and re.match(r"^\d+ min Pause, dann Hauptteil\.$", zeile):
            st = [b for b in bloecke if b.get("_abschnitt") == "standort"]
            if st:
                st[-1]["rest"] = sekunden(re.match(r"^(\d+)", zeile).group(1), "min")
            continue
        # freie Zeilen: Yoga/Cardio-Hauptblock oder Beschreibung
        frei = freie_zeile(zeile, name, dauer, z, t, meldung, bloecke)
        if frei is not None:
            beschreibung.extend(frei)
        abschnitt = None if abschnitt in ("aufwaermen", "standort") else abschnitt
    tests = [b for b in bloecke if b.get("_abschnitt") == "test"]
    if tests and test_pause is not None:      # Pause nur zwischen den Tests
        tests[-1].pop("rest", None)
    # Deload: halbe Versuchszahl in den genannten Abschnitten
    for b in bloecke:
        ab = b.get("_abschnitt")
        if ab in deload_versuche:
            if "reps" in b and b.get("_versuche_reps"):
                b["reps"] = math.ceil(b["reps"] / 2)
            else:
                b["sets"] = math.ceil(b["sets"] / 2)
    for b in bloecke + beschwerde:     # "wie letzte Woche"
        if "_uebung" not in b:
            continue
        if b.get("_vorwoche") or b.get("_wie_vorwoche") or not b.get("_gewicht"):
            alt = vorwoche.get(b["_uebung"])
            if b.get("_vorwoche"):
                if not alt:
                    meldung(f"'{b['name']}' verweist auf die Vorwoche, dort gibt es die Übung nicht")
                    continue
                b.update({k: alt[k] for k in ("reps", "hold") if k in alt})
                b.pop("_vorwoche")
            if not b.get("_gewicht") and alt and alt.get("_gewicht"):     # Gewicht der Vorwoche übernehmen
                b["note"] = " · ".join(teile(alt["_gewicht"], b.get("note")))
                b["_gewicht"] = alt["_gewicht"]
    if not [b for b in bloecke if "_warmup" not in b and "_ausfahren" not in b and "_gesamt" not in b] \
            and not beschwerde and t.get("bloecke") != "cardio":
        if not fehler:
            meldung("keine Übung erkannt")
    rest = {"kategorie": t["kategorie"], "tag": ev["start"].date(), "zeit": ev["start"].time(), "beschwerde": beschwerde,
            "krafttag": bool(warm_eintraege), "bedingungen": bedingungen, "ort": ort, "termin": t}
    if fehler:
        meldungen.extend(fehler)
        # Beschwerde-Block ist ein eigenes Workout: er bleibt, auch wenn das Training selbst nicht geschrieben wird
        ok_ell = bool(beschwerde) and all("_vorwoche" not in b for b in beschwerde)
        return {**rest, "w": None, "beschwerde": beschwerde if ok_ell else []}
    if warm_eintraege:
        warmup = "standard"
    if warmup:
        w["warmup"] = warmup
    if beschreibung:
        w["description"] = satz(beschreibung)
    w["blocks"] = bloecke
    rampe = next((b.get("_rampe") for b in bloecke if not b.get("vor_hauptteil")), None)
    if rampe and warmup == "standard" and next(b for b in bloecke if not b.get("vor_hauptteil")).get("lap"):
        w["rampe"] = rampe
    if cooldown:
        w["cooldown"] = cooldown
    return {**rest, "w": w}


def satz(zeilen):
    """Zeilen zu Fließtext: jede Zeile endet mit Satzzeichen."""
    return " ".join(z if z[-1] in ".!?:" else z + "." for z in (x.strip() for x in zeilen) if z)


def z_eintrag(z, name):
    return next((u for u in z.uebungen if u["name"] == name), {})


PHASENSTAND = {"phase": None, "interaktiv": False, "antworten": {}}    # in main() gesetzt; Antworten in testwerte.json


def stufe_erreicht(frage_text):
    """Phasenstand (z. B. 'Pike-Liegestütz hoch 3 × 10 erreicht?') – einmal je Phase fragen, Antwort merken."""
    feld = f"Stufe erreicht: {frage_text}"
    if feld in PHASENSTAND["antworten"]:
        return PHASENSTAND["antworten"][feld]
    alle = json.loads(TESTWERTE.read_text(encoding="utf-8")) if TESTWERTE.exists() else {}
    werte = alle.get(str(PHASENSTAND["phase"]), {})
    if feld in werte:
        ja = werte[feld]
    elif not PHASENSTAND["interaktiv"]:
        print(f"  {frage_text} erreicht? → nein (nicht interaktiv, nicht gespeichert)")
        ja = False
    else:
        ja = input(f"  {frage_text} schon erreicht? [n/J] ").strip().lower() in ("j", "ja")
        alle.setdefault(str(PHASENSTAND["phase"]), {})[feld] = ja
        TESTWERTE.write_text(json.dumps(alle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    PHASENSTAND["antworten"][feld] = ja
    return ja


def uebungszeile(text, abschnitt, folge, z, meldung, bedingungen=None):
    """Eine Übungszeile -> Block. Vorsätze, die Bedingungen sind (keine Übungen), werden vorher gelöst:
    'NUR WENN FREIGEGEBEN – X' (Freigabe prüft main() beim Erzeugen; '– entfällt' = weglassen),
    'Optional: X' bzw. 'Ab <Stand>: X' (optionaler Block, Bedingung vorn in der Notiz),
    'X, ab <Stufe>: Y – a bzw. b' (Phasenstand: erreicht → Y, sonst X mit Hinweis auf Y),
    Tageszustand wie '(nur bei geringem Schmerz)': Block bleibt, Bedingung vorn in die Notiz."""
    vorn, optional, freigabe = [], False, False
    m = re.match(r"^NUR WENN FREIGEGEBEN – (.+)$", text)
    if m:
        if re.search(r" – entfällt\b", m.group(1)):
            return None                                   # Deload: Block entfällt, keine Meldung
        text, freigabe = m.group(1), True
    m = re.match(r"^Optional: (.+)$", text)
    if m:
        text, optional = m.group(1), True
    m = re.match(r"^Ab ([^:]+): (.+)$", text)
    if m:
        text, optional = m.group(2), True
        vorn.append("ab " + m.group(1))
    for muster, hinweis in z.d.get("tageszustand", {}).items():
        if muster in text:
            text = re.sub(r" ?\(?" + re.escape(muster) + r"\)?", "", text)
            vorn.append(hinweis)
    kern, intens = zerlege_zeile(text)
    stufe = re.match(r"^(.+?), ab (\d+ × \d+): (.+?) – (.+)$", kern)
    if stufe:
        d1, _, d2 = stufe.group(4).partition(" bzw. ")
        d2 = d2 or d1
        if stufe_erreicht(f"{stufe.group(1)} {stufe.group(2)}"):
            kern = f"{stufe.group(3)} – {d2}"
        else:
            kern = f"{stufe.group(1)} – {d1}"
            vorn.append(kurz(f"ab {stufe.group(2)}: {stufe.group(3)} {d2}"))
    treffer = z.uebung(kern, abschnitt)
    if not treffer:
        meldung(f"Übung unbekannt (Abschnitt {abschnitt}): {text}")
        return None
    u, alias = treffer
    folge_text = []
    for f in folge:
        bm = re.match(r"^Falls die (.+?) laufen: nur (\d+) Sätze$", f)
        if bm and bedingungen is not None:
            bedingungen.append({"art": "falls_termin", "termin": bm.group(1), "sets": int(bm.group(2)), "uebung": u["name"]})
            continue
        folge_text.append(f)
    kern_bed = re.match(r"^(.*?), wenn der letzte Test ≥ (\d+) ergab – sonst (.+)$", kern)
    if kern_bed:
        if bedingungen is None:
            meldung(f"Bedingung hier nicht auswertbar: {text}")
            return None
        b_ja = block(u, alias, kern_bed.group(1), intens, folge_text, abschnitt, meldung)
        b_nein = block(u, alias, alias + " – " + kern_bed.group(3), intens, folge_text, abschnitt, meldung)
        bedingungen.append({"art": "test_schwelle", "schwelle": int(kern_bed.group(2)), "ja": b_ja, "nein": b_nein})
        b_ja["_bedingt"] = len(bedingungen) - 1
        return b_ja
    b = block(u, alias, kern, intens, folge_text, abschnitt, meldung)
    if u.get("versuche") == "reps":
        b["_versuche_reps"] = True
    if optional:
        b["name"] += " (optional)"
    if freigabe:
        b["_freigabe"] = True
    if vorn:
        b["note"] = " · ".join(teile(vorn, b.get("note")))
    return b


def freie_zeile(zeile, name, dauer, z, t, meldung, bloecke):
    """Zeilen außerhalb der Abschnitte: Yoga-/Cardio-Hauptblock, sonst Teil der Beschreibung."""
    art = t.get("bloecke")
    if art == "yoga":
        m = re.match(r"^(?:Freiwillig\. )?(Down Dog: \w+(?: \w+)*?) (\d+)(?:–(\d+))? min[.,]? ?(.*)$", zeile)
        if m:
            treffer = z.uebung(m.group(1), "yoga")
            if not treffer:
                meldung(f"Yoga-Block unbekannt: {zeile}")
                return []
            u = treffer[0]
            spanne = f"{m.group(2)}–{m.group(3)} min" if m.group(3) else f"{m.group(2)} min"
            b = {"name": u["name"], "sets": 1, "hold": sekunden(m.group(2), "min"), "_uebung": u["name"],
                 "_abschnitt": "yoga", "_spanne": spanne, "_notiz": teile(m.group(4))}
            bloecke.append(b)
            return [zeile]
        if bloecke and bloecke[-1].get("_abschnitt") == "yoga" and len(bloecke) == 1 and "_fokus" not in bloecke[0] \
                and zeile.startswith("Fokus "):
            bloecke[0]["_fokus"] = kurz(zeile)
            return [zeile]
        m = re.match(r"^(.+?) ([A-ZÄÖÜ]\w+(?: \w+)*) (\d+) × (\d+) s, (.+)$", zeile)
        return [zeile]
    if art == "cardio":
        return cardio_zeile(zeile, dauer, z, meldung, bloecke)
    m = re.match(r"^Leitern: (\d+(?:-\d+)+), (\d+) Durchgänge\. (\d+)(?:–(\d+))? s Pause zwischen den Leitern(?:, (.+?))?\.?$", zeile)
    if m:                                        # "Leitern: 1-2-3, 3 Durchgänge. 60–90 s Pause zwischen den Leitern"
        treffer = z.uebung(name, "leiter")
        if not treffer:
            meldung(f"Leiter ohne Übung (uebungen.json, abschnitt leiter): {zeile}")
            return []
        u = treffer[0]
        stufen, n = [int(x) for x in m.group(1).split("-")], int(m.group(2))
        lo, hi = int(m.group(3)), int(m.group(4) or m.group(3))
        b = {"name": u["name"], "sets": n * len(stufen), "reps": stufen * n, "rest": (lo + hi) // 2,
             "note": " · ".join(teile(f"{m.group(1)}, {n} Durchgänge", f"Pause {m.group(3)}{'–' + m.group(4) if m.group(4) else ''} s "
                                      "zwischen den Leitern, zwischen den Stufen kürzer (Runden-Taste)", m.group(5), u.get("note"))),
             "_uebung": u["name"], "_abschnitt": "leiter"}
        if u.get("garmin"):
            b["garmin"] = u["garmin"]
        bloecke.append(b)
        return []
    return [zeile]


def cardio_zeile(zeile, dauer, z, meldung, bloecke):
    """Ausdauer: Einfahren, Intervalle, Ausfahren, Dauerblock – Reihenfolge wie im Text."""
    gefunden = False
    m = re.search(r"Einfahren (\d+) min", zeile) or re.search(r"Ein- und Ausfahren je (\d+) min", zeile)
    if m:
        bloecke.append({"_warmup": sekunden(m.group(1), "min")})
        if "Ein- und Ausfahren" in m.group(0):
            bloecke.append({"_ausfahren": sekunden(m.group(1), "min")})
        gefunden = True
    for m in re.finditer(r"(\d+) × (\d+) (min|s) (hart|zügig|maximal)(?: \(([^)]*)\))?[^,\d]*?,? (?:mit )?(\d+) (min|s) locker", zeile):
        treffer = z.uebung(m.group(4), "cardio")
        if not treffer:
            meldung(f"Intervall unbekannt: {zeile}")
            return []
        u = treffer[0]
        name = u["name"] + (f", {m.group(5)}" if m.group(5) and u.get("klammer_in_name") else "")
        b = {"name": name, "sets": int(m.group(1)), "hold": sekunden(m.group(2), m.group(3)),
             "rest": sekunden(m.group(6), m.group(7)), "_abschnitt": "cardio", "_uebung": u["name"]}
        notiz = teile(m.group(5) if u.get("klammer_in_note") else None, u.get("note"))   # "(RPE 6–7)" in die Notiz
        if notiz:
            b["note"] = " · ".join(notiz)
        bloecke.insert(len([x for x in bloecke if "_warmup" in x]), b) if any("_ausfahren" in x for x in bloecke) else bloecke.append(b)
        gefunden = True
    m = re.search(r"Ausfahren (\d+) min", zeile)
    if m and "Ein- und Ausfahren" not in zeile:
        bloecke.append({"_ausfahren": sekunden(m.group(1), "min")})
        gefunden = True
    m = re.search(r"Anschließend (\d+) min locker", zeile)
    if m:
        bloecke.append({"_ausfahren": sekunden(m.group(1), "min"), "_name": "locker"})
        gefunden = True
    m = re.search(r"(\d+) min bei festem Puls ([\d–]+)", zeile)
    if m:
        bloecke.append({"name": f"Referenz Puls {m.group(2)}", "sets": 1, "hold": sekunden(m.group(1), "min"),
                        "_abschnitt": "cardio", "_uebung": "Referenz"})
        gefunden = True
    m = re.match(r"^(\d+) min locker, darin ", zeile)
    if m:
        bloecke.append({"_gesamt": sekunden(m.group(1), "min")})
    return [zeile]


def cardio_fertig(w, dauer, z, meldung):
    """Platzhalter in echte Blöcke umsetzen; ohne Intervalle ein Dauerblock aus Text oder Titel."""
    roh = w["blocks"]
    gesamt = next((x["_gesamt"] for x in roh if "_gesamt" in x), None)
    intervalle = [x for x in roh if "name" in x]
    warm = next((x["_warmup"] for x in roh if "_warmup" in x), None)
    aus = [x for x in roh if "_ausfahren" in x]
    text = " ".join([w.get("description", "")])
    if gesamt and intervalle:
        warm = warm or EINFAHREN_STANDARD
        belegt = warm + sum(b["sets"] * (b["hold"] + b.get("rest", 0)) for b in intervalle)
        aus = [{"_ausfahren": gesamt - belegt}]
    out = list(intervalle)
    puls = re.search(r"Puls ([\d–]+)", text)
    for a in aus:
        b = {"name": a.get("_name") or z.d["cardio"]["ausfahren"], "sets": 1, "hold": a["_ausfahren"]}
        out.append(b)
    if not out:
        u = z.uebung(w["name"].split(" ", 2)[2], "cardio_termin")
        if not u:
            meldung(f"Ausdauer-Block unbekannt: {w['name']}")
            return
        u = u[0]
        m = re.search(r"(\d+)(?:–(\d+))? min", text) or re.search(r"(\d+)(?:[–-](\d+))?(?: \([^)]*\))? min", dauer)
        if not m:
            meldung(f"Dauer nicht erkannt: {w['name']}")
            return
        spanne = f"{m.group(1)}–{m.group(2)} min" if m.group(2) else f"{m.group(1)} min"
        b = {"name": u["name"], "sets": 1, "hold": sekunden(m.group(1), "min"),
             "note": " · ".join(teile(spanne, f"Puls {puls.group(1)}" if puls and u.get("puls") else None, u.get("note")))}
        out = [b]
    if warm:
        w["warmup"] = {"text": z.d["cardio"]["einfahren"], "time": warm}
        # warmup vor die Blöcke: Reihenfolge der Schlüssel wie in Plan-Dateien
    w["blocks"] = out


def ausdauer_tag(w, tag, z, meldung):
    """Ausdauer je Wochentag (uebungen.json "ausdauer"): Mi = Rad auf dem Trainer mit Puls-Zielen je Schritt,
    Sa = Varianten in der Beschreibung. Puls-Bereiche aus dem ICS-Text, sonst die Standardwerte (uebungen.json "ausdauer")."""
    cfg = z.d["ausdauer"].get(TAGE[tag.weekday()])
    if not cfg:
        return
    text = w.get("description", "")
    w["description"] = " ".join(x for x in [cfg.get("vorn"), text, cfg.get("hinten")] if x)
    if len(w["description"]) > 1000:
        meldung(f"Beschreibung länger als 1000 Zeichen: {w['name']}")
    if "sport" not in cfg:
        return
    w["sport"] = cfg["sport"]
    std = z.d["ausdauer"]["puls"]

    def bereich(m, art):
        return [int(x) for x in (m.groups() if m else std[art].split("–"))]
    locker = bereich(re.search(r"(?<!festem )Puls (\d+)–(\d+)", text), "locker")
    hart = bereich(re.search(r"etwa (\d+)–(\d+) Schläge", text), "hart")
    if not w.get("warmup") and any(b.get("_uebung") == "Referenz" for b in w["blocks"]):
        # Referenz-Test: immer mit Einfahren (gleiches Protokoll wie die Basis-Referenz), gemessen werden nur die 30 min
        w["warmup"] = {"text": z.d["cardio"]["einfahren"], "time": z.d["ausdauer"]["referenz_einfahren"]}
    if isinstance(w.get("warmup"), dict):
        w["warmup"]["puls"] = locker
    for b in w["blocks"]:
        u = b.get("_uebung", "")
        if u == "Referenz":
            b["puls"] = [int(x) for x in re.search(r"(\d+)–(\d+)", b["name"]).groups()]
            b["note"] = " · ".join(teile(b.get("note"), z.d["ausdauer"]["referenz_note"]))
        elif u.startswith("hart"):
            b["puls"] = hart
        elif not u and "locker" in b["name"]:
            b["puls"] = locker
        # zügig (nur RPE) und Sprints: kein Puls-Ziel


# ---------------- Woche zusammenbauen ----------------
def woche_bauen(phase, n, evs, z, verschiebung, meldungen, vorwoche, hinweise):
    rohe = []
    for ev in evs:
        r = termin_zu_workout(ev, z, phase, n, meldungen, vorwoche)
        if r:
            rohe.append(r)
    eintraege = []
    for r in rohe:
        w = r["w"]
        if w is None:                            # Training nicht schreibbar (Meldung), Beschwerde-Block bleibt
            continue
        if r["termin"].get("bloecke") == "cardio":
            fehler = []
            cardio_fertig(w, r["ort"].split(" | ")[-1], z, fehler.append)
            if r["kategorie"] == "ausdauer" and not fehler:
                ausdauer_tag(w, r["tag"], z, fehler.append)
            if fehler:
                meldungen.extend(f"{r['ort']}: {f}" for f in fehler)
                continue
        if r["termin"].get("bloecke") == "yoga":
            yoga_fertig(w, z)
        if r["kategorie"] == "beschwerde":      # eigener Termin "<block>": Blöcke stehen im Abschnitt
            r["beschwerde"] = r["beschwerde"] or w["blocks"]
            continue
        eintraege.append(r)
    # Beschwerde-Block: je eigener Inhalt ein Workout (nach dem Training bzw. allein)
    ell = [r for r in rohe if r["beschwerde"]]
    gruppen = []
    for r in ell:
        inhalt = sauber(r["beschwerde"])
        g = next((g for g in gruppen if g["inhalt"] == inhalt), None)
        if g:
            g["tage"].append(r["tag"])
        else:
            gruppen.append({"inhalt": inhalt, "tage": [r["tag"]], "zeit": r["zeit"]})
    blk = BESCHWERDE["block"]
    vorlage = z.d["regel_workouts"][blk]
    for i, g in enumerate(gruppen):
        name = f"P{phase} W{n} {blk}" + ("" if i == 0 else f" ({', '.join(TAGE[t.weekday()] for t in g['tage'])})")
        if i:
            hinweise.append(f"P{phase} W{n}: {blk} unterschiedlich – {name} eigenes Workout")
        w = {"name": name, "description": vorlage["description"], "blocks": copy.deepcopy(g["inhalt"]),
             "cooldown": vorlage["cooldown"]}
        eintraege.append({"w": w, "kategorie": "beschwerde", "tag": g["tage"][0], "zeit": g["zeit"], "tage": g["tage"]})
    # Yin Cool Down nach jedem Krafttag (nur wenn regel_workouts ihn enthält)
    yin_cd = z.d["regel_workouts"].get("Yin Cool Down")
    krafttage = sorted({r["tag"] for r in rohe if r["krafttag"]})
    if krafttage and yin_cd:
        w = {"name": f"P{phase} W{n} Yin Cool Down", **copy.deepcopy(yin_cd)}
        eintraege.append({"w": w, "kategorie": "yin_cd", "tag": krafttage[0], "zeit": datetime.time(23), "tage": krafttage})
    # Aufwärmen als eigenes Workout vor dem Kraft-Workout (nur wenn regel_workouts "Aufwärmen" enthält)
    aufw = z.d["regel_workouts"].get("Aufwärmen")
    if aufw:
        arten = {}
        for e in eintraege:
            if e["kategorie"] == "kraft" and e["krafttag"] and e["w"].get("warmup") == "standard":
                art = "oberkoerper" if any(k in e["w"]["name"] for k in OBERKOERPER) else "unterkoerper"
                e["w"]["aufwaermen_extern"] = True
                vorher = f"Vorher: Aufwärmen {AUFWAERM_NAME[art]} (eigenes Workout)."
                e["w"]["description"] = " ".join(x for x in [vorher, e["w"].get("description")] if x)
                g = arten.setdefault(art, {"tage": [], "zeit": e["zeit"]})
                g["tage"].append(e["tag"])
        for art, g in arten.items():
            w = {"name": f"P{phase} W{n} Aufwärmen {AUFWAERM_NAME[art]}", "sport": "kraft",
                 "description": aufw.get("description", ""), "warmup": art, "nur_aufwaermen": True, "blocks": []}
            eintraege.append({"w": w, "kategorie": "aufwaermen", "tag": min(g["tage"]), "zeit": g["zeit"],
                              "tage": sorted(set(g["tage"]))})
    for e in eintraege:     # Krafttraining ohne Cool-down-Schritt: danach kommen Beschwerde-Block und Yin Cool Down
        if e["kategorie"] == "kraft" and e["krafttag"]:
            if yin_cd:
                e["w"].pop("cooldown", None)
            nach = ([blk] if e["beschwerde"] else []) + ([COOLDOWN_ANZEIGE] if yin_cd else [])
            if nach:
                text = "Danach: " + ", dann ".join(nach) + "."
                e["w"]["description"] = " ".join(x for x in [e["w"].get("description"), text] if x)
    # gleiche Workouts an mehreren Tagen zusammenlegen, gleicher Name mit anderem Inhalt: Wochentag anhängen
    fertig = []
    for e in eintraege:
        e.setdefault("tage", [e["tag"]])
        gleich = next((f for f in fertig if f["w"]["name"] == e["w"]["name"]), None)
        if gleich and sauber(gleich["w"]) == sauber(e["w"]):
            gleich["tage"] += e["tage"]
            continue
        if gleich:
            e["w"]["name"] += f" ({TAGE[e['tag'].weekday()]})"
            hinweise.append(f"P{phase} W{n}: zwei verschiedene '{gleich['w']['name']}' – zweites heißt '{e['w']['name']}'")
        fertig.append(e)
    fertig.sort(key=lambda e: (REIHE.index(e["kategorie"]), min(e["tage"]), e["zeit"]))
    workouts = []
    for e in fertig:
        w = e["w"]
        tage = [(t + verschiebung).isoformat() for t in sorted(e["tage"])]
        w["date"] = tage[0] if len(tage) == 1 else tage
        workouts.append(w)
    return workouts, rohe


def yoga_fertig(w, z):
    for b in w["blocks"]:
        if b.get("_abschnitt") == "yoga":
            u = z_eintrag(z, b["_uebung"])
            b["note"] = " · ".join(teile(b.pop("_spanne"), b.pop("_fokus", None), b.pop("_notiz", []), u.get("note")))


WESTE_VOLL_KG = 20      # Gewicht der vollen Weste ("Weste voll"); uebungen.json "weste_voll_kg"


def kg_aus(gewicht):
    """Gesamtlast in kg für Garmins Gewichtsfeld; None, wenn die Westenlast offen ist ('Weste', 'Weste +2,5 kg')."""
    zahl = lambda t: float(t.replace(",", "."))
    if m := re.fullmatch(r"Weste \d+ Blöcke \(≈ (\d+(?:,\d+)?) kg\)", gewicht or ""):
        return zahl(m.group(1))
    if m := re.fullmatch(r"Weste voll \(\d+ Blöcke\) \+ (?:(\d+)×)?(\d+(?:,\d+)?) kg Hanteln", gewicht or ""):
        return WESTE_VOLL_KG + int(m.group(1) or 1) * zahl(m.group(2))
    if m := re.fullmatch(r"(?:(\d+)×)?(\d+(?:,\d+)?)(?:–\d+(?:,\d+)?)? kg", gewicht or ""):   # Spanne: unterer Wert
        return int(m.group(1) or 1) * zahl(m.group(2))
    return None


def sauber(x):
    """Kopie ohne interne Felder (_…), für Vergleich und Ausgabe; '_gewicht' wird zu 'kg'."""
    if isinstance(x, dict):
        out = {k: sauber(v) for k, v in x.items() if not k.startswith("_")}
        if (kg := kg_aus(x.get("_gewicht"))) is not None:
            out["kg"] = kg
        return out
    if isinstance(x, list):
        return [sauber(v) for v in x]
    return x


ORDNUNG = ["name", "in_garmin", "sport", "date", "description", "warmup", "rampe", "blocks", "cooldown"]
B_ORDNUNG = ["name", "sets", "reps", "hold", "lap", "rest", "sides", "side_rest", "note", "kg", "puls", "garmin", "vor_hauptteil"]


def geordnet(w):
    w = sauber(w)
    out = {k: w[k] for k in ORDNUNG if k in w}
    out.update({k: v for k, v in w.items() if k not in out})
    out["blocks"] = [{**{k: b[k] for k in B_ORDNUNG if k in b}, **{k: v for k, v in b.items() if k not in B_ORDNUNG}}
                     for b in out.get("blocks", [])]
    return out


# ---------------- Testwerte ----------------
def tagebuch_testwerte(phase):
    """Test-Zeilen aus dem Tagebuch der letzten Testwoche der Vorphase: {Feld: (Ist, Einheit)}."""
    kandidaten = sorted(TAGEBUCH_ORDNER.glob(f"trainingstagebuch_*_phase{phase - 1}-woche*.csv"),
                        key=lambda p: int(re.search(r"woche(\d+)", p.name).group(1)))
    for p in reversed(kandidaten):
        zeilen = list(csv.DictReader(p.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))
        tests = {r["Feld"]: (r["Ist"].strip(), r["Skala / Einheit"]) for r in zeilen
                 if r["Bereich"] == "Test" and r["Feld"].startswith("TEST ")}     # andere Testzeilen: nur Protokoll
        if any(k.startswith("TEST ") for k in tests):
            return p, tests
    return None, {}


def frage(text, vorschlag, interaktiv):
    if not interaktiv:
        print(f"  {text} [{vorschlag}] → {vorschlag} (nicht interaktiv)")
        return vorschlag
    a = input(f"  {text} [J/n/Wert] ").strip()
    if a.lower() in ("", "j", "ja"):
        return vorschlag
    if a.lower() in ("n", "nein"):
        return None
    return a


def zahl(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def normiere(werte, z):
    """Tagebuch-Felder -> Rechenschlüssel (uebungen.json 'testwerte'), Rohwerte bleiben erhalten."""
    out = dict(werte)
    for feld, schluessel in z.d["testwerte"].items():
        if feld in werte:
            out[schluessel] = werte[feld]
    return out


def testwerte_holen(phase, z, interaktiv):
    """testwerte.json laden; fehlt der Eintrag dieser Phase, aus dem Tagebuch vorschlagen und abfragen."""
    alle = json.loads(TESTWERTE.read_text(encoding="utf-8")) if TESTWERTE.exists() else {}
    if str(phase) in alle:
        print(f"Testwerte aus {TESTWERTE.name} (Phase {phase}).")
        return normiere(alle[str(phase)], z)
    if phase <= 1:
        return None
    datei, tests = tagebuch_testwerte(phase)
    if not datei:
        print(f"Kein Tagebuch mit Testzeilen für Phase {phase - 1} gefunden → Annahmen der ICS.")
        return None
    print(f"Testwerte aus {datei.name}:")
    werte = {}
    felder = list(tests) + [f for f in z.d["testwerte"] if f not in tests]
    for feld in felder:
        ist, einheit = tests.get(feld, ("", ""))
        if ist:
            a = frage(f"{feld} laut Tagebuch: {ist} {einheit}, übernehmen?", ist, interaktiv)
        elif interaktiv:
            a = input(f"  {feld} fehlt im Tagebuch. Wert ({einheit or 'Zahl'}, leer = ohne)? ").strip()
            a = None if a.lower() in ("", "n", "nein") else a
        else:
            print(f"  {feld} fehlt im Tagebuch (nicht interaktiv → ohne)")
            a = None
        if a is not None:
            werte[feld] = zahl(a) if zahl(a) is not None else a
    if not werte:
        return None
    alle[str(phase)] = werte
    TESTWERTE.write_text(json.dumps(alle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"gespeichert: {TESTWERTE.name}")
    return normiere(werte, z)


def regel_aus_info(ics, phase, muster):
    """Regel aus dem INFO-Termin dieser oder einer früheren Phase (gilt weiter, bis eine spätere sie ändert)."""
    for p in range(phase, 0, -1):
        for datei in sorted(Path(ics).parent.glob(f"phase{p}_*.ics")):
            for e in termine(datei):
                if re.match(rf"P{p} INFO", e["summary"]):
                    m = re.search(muster, " ".join(e["zeilen"]))
                    if m:
                        return m, f"P{p} INFO"
    return None, None


def pyramiden_und_schwellen(wochen, tw, hinweise):
    """Pyramiden mit 'hier angenommen X' verschieben: neu = ICS + (halbe Maximalzahl − X/2), beides abgerundet.
    Satzzahl und Steigerungsmuster bleiben. Liefert [(Ort, alt, neu)]."""
    aenderungen = []
    kz = tw.get("klimmzug_max") if tw else None
    if kz is None:
        return aenderungen
    ohne = set()
    for n, ws in wochen.items():
        for w in ws:
            for b in w["blocks"]:
                if not isinstance(b.get("reps"), list) or b.get("_abschnitt") == "leiter":
                    continue
                if b.get("_annahme") is None:
                    ohne.add(b["name"])
                    continue
                alt = list(b["reps"])
                delta = int(kz // 2) - b["_annahme"] // 2
                b["reps"] = [max(1, r + delta) for r in alt]
                b["note"] = b.get("note", "").replace("-".join(map(str, alt)), "-".join(map(str, b["reps"])), 1)
                b["note"] = re.sub(r"\(angenommen \d+\)", f"(Test {kz:g})", b["note"])
                aenderungen.append((f"W{n} {w['name']} / {b['name']}", "-".join(map(str, alt)), "-".join(map(str, b["reps"]))))
    for name in sorted(ohne):
        hinweise.append(f"Pyramide '{name}' nennt keine Annahme ('hier angenommen X') – nicht umgerechnet")
    ls = tw.get("lsit_max")
    if ls is not None:
        hinweise.append(f"L-Sit: Test {ls:g} s → zwei Drittel = {int(ls * 2 // 3)} s. Die ICS nennt für L-Sit keine Annahme – "
                        f"Haltezeiten nicht umgerechnet, bitte selbst prüfen")
    return aenderungen


def bedingungen_pruefen(phase, wochen, rohe, tw, annahme, interaktiv):
    """ICS-Bedingungen: Schwelle 'wenn der letzte Test ≥ N', bedingte Termine 'NUR wenn …', 'Falls die … laufen'."""
    kz = tw.get("klimmzug_max") if tw else annahme
    ell = tw.get("beschwerde") if tw else None
    plan = []
    if kz is None:
        return plan
    for n, rs in rohe.items():
        for r in rs:
            if r["w"] is None:
                continue
            for i, bed in enumerate(r["bedingungen"]):
                if bed["art"] == "test_schwelle":
                    ja = kz >= bed["schwelle"]
                    if not ja:
                        plan.append((n, r["w"]["name"], f"Test {kz:g} < {bed['schwelle']}: '{bed['nein']['name']}' "
                                                         f"{bed['nein']['sets']}×{bed['nein'].get('reps', bed['nein'].get('hold'))}"
                                                         f" statt Zusatzlast", ("ersetze", r["w"]["name"], i, bed)))
    return plan


# ---------------- Hauptprogramm ----------------
def main():
    global TESTWERTE, TAGEBUCH_ORDNER
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ics")
    ap.add_argument("--start", help="Montag von Woche 1 (Standard: wie in der ICS)")
    ap.add_argument("--ziel", help="Ordner für pN_w*.json (Standard: Datenordner, im Beispielmodus Temp-Verzeichnis)")
    ap.add_argument("--ueberschreiben", action="store_true", help="vorhandene Wochen-Dateien ersetzen")
    ap.add_argument("--ohne-testwerte", action="store_true", help="Annahmen der ICS verwenden, testwerte.json ignorieren")
    ap.add_argument("--testwerte", help=f"statt {TESTWERTE.name} (zum Ausprobieren)")
    ap.add_argument("--uebungen", help=f"statt {UEBUNGEN.name} (zum Ausprobieren)")
    ap.add_argument("--tagebuch-ordner", help="Tagebücher dort suchen statt im Tagebuch-Ordner (zum Ausprobieren)")
    args = ap.parse_args()
    pfade.hinweis()
    if not args.ziel:
        args.ziel = str(pfade.SCHREIBEN / "plaene" if pfade.BEISPIELMODUS else pfade.DATEN)
    if not Path(args.ics).exists() and (pfade.KALENDER / args.ics).exists():
        args.ics = str(pfade.KALENDER / args.ics)
    if args.testwerte:
        TESTWERTE = Path(args.testwerte)
    if args.tagebuch_ordner:
        TAGEBUCH_ORDNER = Path(args.tagebuch_ordner)
    interaktiv = sys.stdin.isatty()
    z = Zuordnung(args.uebungen or UEBUNGEN)
    BESCHWERDE.update(z.d.get("beschwerde", {}))
    global COOLDOWN_ANZEIGE
    COOLDOWN_ANZEIGE = z.d.get("cooldown_anzeige", COOLDOWN_ANZEIGE)
    global WESTE_VOLL_KG
    WESTE_VOLL_KG = z.d.get("weste_voll_kg", WESTE_VOLL_KG)
    pruefe_zuordnung(z)
    evs = termine(args.ics)
    global BEISPIEL_ICS
    BEISPIEL_ICS = any(z.startswith("BEISPIEL") for e in evs for z in e["zeilen"])
    phasen = {int(m.group(1)) for e in evs if (m := re.match(r"P(\d+) ", e["summary"]))}
    if len(phasen) != 1:
        sys.exit(f"Datei enthält nicht genau eine Phase: {sorted(phasen)}")
    phase = phasen.pop()
    nach_woche = {}
    for e in evs:
        m = re.match(r"P\d+ W(\d+) ", e["summary"])
        if m:
            nach_woche.setdefault(int(m.group(1)), []).append(e)
        elif not re.match(r"P\d+ INFO", e["summary"]):
            print(f"übersprungen (keine Woche): {e['summary']}")
    w1 = min(e["start"].date() for e in nach_woche[1])
    montag = w1 - datetime.timedelta(days=w1.weekday())
    start = datetime.date.fromisoformat(args.start) if args.start else montag
    if start.weekday() != 0:
        sys.exit("--start muss ein Montag sein")
    verschiebung = start - montag
    ziel = Path(args.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    meldungen, hinweise = [], []
    PHASENSTAND.update(phase=phase, interaktiv=interaktiv, antworten={})
    wochen, rohe = {}, {}
    vorwoche = {}
    for n in sorted(nach_woche):
        ws, rs = woche_bauen(phase, n, nach_woche[n], z, verschiebung, meldungen, vorwoche, hinweise)
        wochen[n], rohe[n] = ws, rs
        for r in rs:
            for b in (r["w"]["blocks"] if r["w"] else []) + r["beschwerde"]:
                if "_uebung" in b:
                    vorwoche[b["_uebung"]] = b
    # Testwerte, Pyramiden, Schwellen
    tw = None if args.ohne_testwerte else testwerte_holen(phase, z, interaktiv)
    annahmen = sorted({int(x) for e in evs for x in re.findall(r"hier angenommen (\d+)", " ".join(e["zeilen"]))})
    if len(annahmen) > 1:
        hinweise.append(f"ICS nennt verschiedene Annahmen {annahmen} – Schwellen ohne Testwert mit {annahmen[0]} geprüft")
    aenderungen = pyramiden_und_schwellen(wochen, tw, hinweise)
    plan = bedingungen_pruefen(phase, wochen, rohe, tw, annahmen[0] if annahmen else None, interaktiv)
    zusatzlast(args.ics, phase, wochen, tw, annahmen[0] if annahmen else None, plan, hinweise)
    bedingte_termine(wochen, rohe, tw, annahmen[0] if annahmen else None, plan)
    freigabe(args.ics, phase, start, wochen, tw, annahmen[0] if annahmen else None, interaktiv, plan, hinweise)
    if tw and tw.get("klimmzug_max") is not None and annahmen and tw["klimmzug_max"] <= annahmen[0] - 2:
        print(f"\nHINWEIS: Test {tw['klimmzug_max']:g} liegt 2 oder mehr unter der Annahme {annahmen[0]}. "
              f"Abbruchkriterium aus dem INFO-Termin beachten: „2 Klimmzüge weniger über 2 Wochen“.")
    if aenderungen:
        print("\nPyramiden (ICS → neu):")
        for wo, alt, neu in aenderungen:
            print(f"  {wo:60} {alt:12} → {neu}")
    if plan:
        print("\nBedingungen aus der ICS, dadurch ändern sich:")
        for n, name, text, _ in plan:
            print(f"  W{n} {name}: {text}")
        if interaktiv and input("So schreiben? [J/n] ").strip().lower() in ("n", "nein"):
            sys.exit("abgebrochen, nichts geschrieben")
        anwenden(wochen, plan)
    gemeinsame_namen(phase, wochen)
    # schreiben
    geschrieben = 0
    vorhanden = []
    for n, ws in wochen.items():
        datei = ziel / f"p{phase}_w{n}.json"
        if datei.exists() and not args.ueberschreiben:
            vorhanden.append(datei.name)
            continue
        ende = start + datetime.timedelta(days=7 * (n - 1) + 6)
        info = (f"P{phase} Woche {n} ({start + datetime.timedelta(days=7 * (n - 1)):%d.%m.}–{ende:%d.%m.%Y}), erzeugt von "
                f"ics_zu_wochen.py aus {Path(args.ics).name} + uebungen.json. Nicht von Hand ändern, sondern ICS bzw. "
                f"uebungen.json anpassen und neu erzeugen.")
        von = start + datetime.timedelta(days=7 * (n - 1))
        plan_d = {**({"_hinweis": "Beispiel – erzeugt aus einer Beispiel-ICS, kein Trainingsplan für dich."}
                     if BEISPIEL_ICS else {}), "_info": info, "zeitraum": [von.isoformat(), ende.isoformat()], "seitenpause": z.d["seitenpause"],
                  "workouts": [geordnet(w) for w in ws]}
        for w in plan_d["workouts"]:      # garmin_upload.py kürzt still: Beschreibung 1000, Schritt-Notiz 500 Zeichen
            if len(w.get("description", "")) > 1000:
                hinweise.append(f"{w['name']}: Beschreibung {len(w['description'])} Zeichen, Garmin zeigt nur 1000")
            for b in w["blocks"]:
                if len(b["name"] + b.get("note", "")) > 490:
                    hinweise.append(f"{w['name']} / {b['name']}: Notiz zu lang für die Uhr (500 Zeichen)")
        datei.write_text(json.dumps(plan_d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        geschrieben += 1
        print(f"{datei.name}: {len(ws)} Workouts, {sum(len(w['date']) if isinstance(w['date'], list) else 1 for w in ws)} Termine")
    for h in hinweise:
        print("Hinweis:", h)
    if geschrieben:
        print(f"→ {ziel}")
    if vorhanden:
        print(f"\n{len(vorhanden)} Dateien gibt es schon in {ziel}, nicht überschrieben (--ueberschreiben): "
              + ", ".join(vorhanden))
    if meldungen:
        print(f"\n{len(meldungen)} Meldungen (diese Workouts fehlen):")
        for m in meldungen:
            print("  " + m)
    if meldungen or vorhanden:
        sys.exit(2)


def wochen_text(ns):
    """[3, 4, 5, 7, 8] -> 'W3–W5, W7–W8'"""
    teile_, a = [], None
    for i, n in enumerate(ns):
        a = n if a is None else a
        if i + 1 == len(ns) or ns[i + 1] != n + 1:
            teile_.append(f"W{a}" if a == n else f"W{a}–W{n}")
            a = None
    return ", ".join(teile_)


def gemeinsame_namen(phase, wochen):
    """Gleicher Inhalt in mehreren Wochen = ein Workout in Garmin (weniger Trainings auf der Uhr, kleinere Bibliothek).
    Name ohne Wochennummer: 'P1 Gehen locker'; gibt es mehrere Fassungen: 'P1 Skill Handstand (W3–W5)'."""
    gruppen = {}
    for n, ws in wochen.items():
        for w in ws:
            basis = re.sub(rf"^P{phase} W{n} ", "", w["name"])
            inhalt = json.dumps(sauber({k: v for k, v in w.items() if k not in ("name", "date")}), sort_keys=True,
                                ensure_ascii=False)
            gruppen.setdefault(basis, {}).setdefault(inhalt, []).append((n, w))
    for basis, fassungen in gruppen.items():
        for liste in fassungen.values():
            ns = sorted({n for n, _ in liste})
            if len(ns) < 2:
                continue
            name = f"P{phase} {basis}" if len(fassungen) == 1 else f"P{phase} {basis} ({wochen_text(ns)})"
            for _, w in liste:
                w["name"] = name


def bedingte_termine(wochen, rohe, tw, annahme, plan):
    """'NUR wenn der letzte Test ≥ N … [UND der <wort> ≤ E/10]': Test prüft der Konverter beim Erzeugen, die
    Beschwerde (Tageszustand) nie – der steht vorn in der Notiz. 'Falls die X laufen: nur K Sätze' folgt daraus."""
    kz = tw.get("klimmzug_max") if tw else annahme
    for n, rs in rohe.items():
        laufen = {}
        for r in rs:
            if r["w"] is None:
                continue
            m = re.search(rf"NUR wenn der letzte Test ≥ (\d+) \w+ ergab(?: UND der {re.escape(BESCHWERDE['wort'])} ≤ (\d+)/10 ist)?",
                          r["w"].get("description", ""))
            if not m:
                continue
            ok = kz is not None and kz >= int(m.group(1))
            laufen[r["w"]["name"]] = ok
            if not ok:
                plan.append((n, r["w"]["name"], f"Termin entfällt (Test {kz} < {m.group(1)})", ("entfaellt", r["w"]["name"])))
            elif m.group(2):
                for b in r["w"]["blocks"]:
                    b["note"] = " · ".join(teile(BESCHWERDE["tageszustand"], b.get("note")))
        for r in rs:
            if r["w"] is None:
                continue
            for bed in r["bedingungen"]:
                if bed["art"] == "falls_termin":
                    for name, ok in laufen.items():
                        if bed["termin"].split("-")[-1] in name and ok:
                            plan.append((n, r["w"]["name"], f"{bed['uebung']}: nur {bed['sets']} Sätze, weil '{name}' läuft",
                                         ("saetze", r["w"]["name"], bed["uebung"], bed["sets"])))
    return plan


def beschwerde_aus_tagebuch(start, wochen_zurueck):
    """Höchster Wert der Zeile BESCHWERDE["tagebuch_feld"] (Spalte Ist) in den Tagebüchern der letzten N Wochen vor start."""
    von = start - datetime.timedelta(weeks=wochen_zurueck)
    werte = []
    for p in sorted(TAGEBUCH_ORDNER.glob("trainingstagebuch_*.csv")):
        for r in csv.DictReader(p.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"):
            if r.get("Feld") != BESCHWERDE["tagebuch_feld"] or zahl(r.get("Ist")) is None:
                continue
            tag = datetime.datetime.strptime(r["Datum"], "%d.%m.%Y").date()
            if von <= tag < start:
                werte.append(zahl(r["Ist"]))
    return (max(werte), len(werte)) if werte else (None, 0)


def freigabe(ics, phase, start, wochen, tw, annahme, interaktiv, plan, hinweise):
    """'NUR WENN FREIGEGEBEN'-Blöcke: Regel aus dem INFO-Termin ('NUR wenn <wort> 8 Wochen ≤ 1/10 und Klimmzüge ≥ 12').
    Klimmzüge aus Test bzw. Annahme, Höchstwert der Beschwerde aus den Tagebüchern (zur Bestätigung vorgeschlagen)."""
    bloecke = [(n, w, b) for n, ws in wochen.items() for w in ws for b in w["blocks"] if b.get("_freigabe")]
    if not bloecke:
        return
    wort = BESCHWERDE["wort"]
    m, quelle = regel_aus_info(ics, phase, rf"NUR wenn {re.escape(wort)} (\d+) Wochen ≤ (\d+)/10 und Klimmzüge ≥ (\d+)")
    if not m:
        hinweise.append("'NUR WENN FREIGEGEBEN' ohne Regel im INFO-Termin – Blöcke bleiben weg")
        ok, grund = False, "keine Regel"
    else:
        wo, grenze, kz_min = int(m.group(1)), int(m.group(2)), int(m.group(3))
        kz = tw.get("klimmzug_max") if tw else annahme
        ell, anzahl = beschwerde_aus_tagebuch(start, wo)
        feld = f"{wort} {wo} Wochen (Höchstwert)"
        if tw and feld in tw:
            ell = tw[feld]
        elif ell is not None:
            a = frage(f"{wort}-Höchstwert der letzten {wo} Wochen laut Tagebuch ({anzahl} Einträge): {ell:g}, übernehmen?",
                      ell, interaktiv)
            ell = zahl(a)
            if ell is not None:
                alle = json.loads(TESTWERTE.read_text(encoding="utf-8")) if TESTWERTE.exists() else {}
                alle.setdefault(str(phase), {})[feld] = ell
                TESTWERTE.write_text(json.dumps(alle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        else:
            hinweise.append(f"Keine {wort}-Werte im Tagebuch für die {wo} Wochen vor {start:%d.%m.%Y} – Freigabe nicht erteilt")
        ok = kz is not None and kz >= kz_min and ell is not None and ell <= grenze
        grund = f"{quelle}: Klimmzüge {kz} (≥ {kz_min}), {wort} {wo} Wochen {ell if ell is not None else '?'} (≤ {grenze}/10)"
    if ok:
        hinweise.append(f"Freigabe erteilt – {grund}")
        return
    for n, w, b in bloecke:
        plan.append((n, w["name"], f"'{b['name']}' entfällt, keine Freigabe ({grund})", ("block_weg", w["name"], b["name"])))


def zusatzlast(ics, phase, wochen, tw, annahme, plan, hinweise):
    """Regel aus dem INFO-Termin: 'Zusatzlast beim Klimmzug erst ab Test ≥ N' – sonst gleicher Klimmzug ohne Last."""
    m, quelle = regel_aus_info(ics, phase, r"Zusatzlast beim Klimmzug erst ab Test ≥ (\d+)")
    if not m:
        return
    schwelle = int(m.group(1))
    kz = tw.get("klimmzug_max") if tw else annahme
    if kz is None:
        hinweise.append(f"Zusatzlast-Regel ({quelle}) nicht prüfbar: kein Testwert und keine Annahme")
        return
    if kz >= schwelle:
        return
    for n, ws in wochen.items():
        for w in ws:
            for b in w["blocks"]:
                g = b.get("_gewicht") or ""
                if b.get("garmin", "").startswith("PULL_UP/") and ("Weste" in g or "+" in g) and "_bedingt" not in b:
                    plan.append((n, w["name"], f"{b['name']}: ohne Zusatzlast ({g}), Test {kz:g} < {schwelle} ({quelle})",
                                 ("ohne_last", w["name"], b["name"], g)))


def anwenden(wochen, plan):
    for n, name, _, aktion in plan:
        ws = wochen[n]
        if aktion[0] == "entfaellt":
            wochen[n] = [w for w in ws if w["name"] != name]
        elif aktion[0] == "ersetze":
            w = next(w for w in ws if w["name"] == name)
            bed = aktion[3]
            i = next(i for i, b in enumerate(w["blocks"]) if b.get("_bedingt") == aktion[2])
            w["blocks"][i] = bed["nein"]
        elif aktion[0] == "block_weg":
            w = next(w for w in ws if w["name"] == name)
            w["blocks"] = [b for b in w["blocks"] if b["name"] != aktion[2]]
        elif aktion[0] == "ohne_last":
            w = next(w for w in ws if w["name"] == name)
            for b in w["blocks"]:
                if b["name"] == aktion[2]:
                    b["note"] = " · ".join(x for x in b.get("note", "").split(" · ") if x != aktion[3])
                    b["_gewicht"] = None
        elif aktion[0] == "saetze":
            w = next(w for w in ws if w["name"] == name)
            for b in w["blocks"]:
                if b.get("_uebung") == aktion[2]:
                    if isinstance(b.get("reps"), list):
                        alt = "-".join(map(str, b["reps"]))
                        b["reps"] = b["reps"][:aktion[3]]
                        b["note"] = b.get("note", "").replace(alt, "-".join(map(str, b["reps"])), 1)
                    b["sets"] = aktion[3]


def pruefe_zuordnung(z):
    """Jeder Garmin-Schlüssel in uebungen.json muss im Katalog stehen (wie garmin_upload.py)."""
    sys.path.insert(0, str(HIER))
    import garmin_upload as gu
    kataloge = {}
    fehler = []
    for u in z.uebungen:
        key = u.get("garmin")
        if not key:
            continue
        datei = gu.katalog_fuer(u.get("sport", "kraft"))
        kat = kataloge.setdefault(datei, gu.lade_katalog(datei))
        c, _, nm = key.partition("/")
        if nm not in kat.get(c, ()):
            fehler.append(f"{u['name']}: {key} gibt es nicht im Katalog")
    if fehler:
        sys.exit("uebungen.json fehlerhaft:\n  " + "\n  ".join(fehler))


if __name__ == "__main__":
    main()
