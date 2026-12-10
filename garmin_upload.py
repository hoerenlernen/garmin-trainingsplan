#!/usr/bin/env python3
"""
Plan-Datei (JSON) -> Krafttrainings in Garmin Connect, optional im Kalender eingeplant.

Einmalig:   pip3 install -r requirements.txt   und   python3 kataloge_laden.py   (Garmins Übungskataloge)
Pfade (Plan-Dateien, Kataloge, Log erstellt.json): einstellungen.json, siehe pfade.py und docs/einrichtung.md.

  python3 garmin_upload.py p0_w2.json --trocken      # nichts hochladen, nur prüfen
  python3 garmin_upload.py p0_w2.json                # Workouts anlegen bzw. aktualisieren (ohne Kalender)
  python3 garmin_upload.py p0_w2.json --planen       # dazu an den Daten in den Kalender ("date" auch als Liste)
  python3 garmin_upload.py p0_w2.json --nur "Unterkörper A"   # nur Workouts, deren Name das enthält
  python3 garmin_upload.py --loeschen                # alles entfernen, was dieses Skript angelegt hat
  python3 garmin_upload.py --suche DIP               # alle Übungskataloge durchsuchen
  python3 garmin_upload.py beispiel/plan_beispiel.json --trocken   # ohne einstellungen.json: Beispielmodus

Erneutes Hochladen einer geänderten Plan-Datei ersetzt gleichnamige Workouts (gleiche ID),
statt Dubletten anzulegen. Mit --planen werden die Termine ab heute neu gesetzt, wenn sich der Inhalt
seit dem Einplanen geändert hat: Die Uhr lädt ein geändertes Workout nur über einen neuen Termin nach. Achtung: Umbenennen in der Plan-Datei legt ein neues Workout an, das alte
bleibt in Connect stehen (danach --aufraeumen mit allen Plan-Dateien der Phase, siehe unten).

Ein Workout kann in mehreren Wochen-Dateien stehen (gleicher Name, gleicher Inhalt). Termine fasst das Skript nur
im Zeitraum der Datei an ("zeitraum": [von, bis], sonst erstes bis letztes Datum der Datei).
"in_garmin": false = steht im Plan (Tagebuch), kommt aber nicht nach Garmin; vorhandene Termine im Zeitraum werden
entfernt, ein Workout ohne Termine gelöscht. Spart Plätze auf der Uhr (sie speichert nur ~24 Trainings).

  python3 garmin_upload.py --aufraeumen p1_w*[0-9].json --trocken   # erst ansehen, dann ohne --trocken
      Löscht Skript-Workouts, deren Name mit demselben ersten Wort beginnt wie ein Workout der Dateien ("P1 …")
      und die in keiner der Dateien mehr vorkommen. Darum immer ALLE Dateien der Phase übergeben.

Plan-Format (ausführlich mit allen Feldern: docs/plan-format.md):
  workouts[]: name, sport (kraft|yoga|cardio|rad_indoor), date (Datum oder Liste), description,
              warmup ("standard" | {"text", "time"} | Text), cooldown (Text), blocks[],
              rampe (Leiter der ersten Übung nach dem Standard-Aufwärmen: Liste Wdh. | {"hold": [s, ..]} | false)
  blocks[]:   name, sets, genau eins von reps (Zahl oder Liste je Satz) | hold (s) | lap (Stoppuhr),
              rest (s), sides [..], side_rest (s), note, garmin "KATEGORIE/NAME", puls [unten, oben],
              kg, vor_hauptteil;  Workout zusätzlich: in_garmin (false = nicht nach Garmin), warmup {"puls": [u, o]},
              nur_aufwaermen (eigenes Aufwärm-Workout, blocks leer) bzw. aufwaermen_extern (Kraft-Workout dazu:
              vom Aufwärmen nur die Blöcke mit "im_training", dazu die Aufwärmsätze)
  seitenpause (s) gilt für alle Blöcke mit sides.

Die Garmin-Anmeldung bleibt auf deinem Rechner (Token unter ~/.garminconnect-trainingsplan).
Die Schnittstelle ist inoffiziell und kann sich ändern.
"""
import argparse, datetime, hashlib, json, os, re, sys, getpass
from pathlib import Path

import pfade

TOKEN_DIR = pfade.TOKEN_DIR
LOG = pfade.ERSTELLT                          # was das Skript in Connect angelegt hat (IDs, Termine, Hash)
KATALOG = pfade.KATALOGE / "Exercises.json"   # Kraft; alle Kataloge lädt kataloge_laden.py
KATALOG_YOGA = pfade.KATALOGE / "Yoga.json"
AUFWAERMEN = pfade.AUFWAERMEN   # "warmup": "standard" in der Plan-Datei, Blöcke je Oberkörper/Unterkörper
SUFFIX = " ·S"   # markiert vom Skript angelegte Workouts in Connect

STRENGTH = {"sportTypeId": 5, "sportTypeKey": "strength_training"}
SPORT = {"kraft": STRENGTH,                                        # "sport" in der Plan-Datei
         "cardio": {"sportTypeId": 6, "sportTypeKey": "cardio_training"},
         # Garmin kennt als Workout-Sportart nur "cycling"; drinnen/draußen wählt man beim Start auf der Uhr (Rad Indoor)
         "rad_indoor": {"sportTypeId": 2, "sportTypeKey": "cycling"},
         "yoga": {"sportTypeId": 7, "sportTypeKey": "yoga"}}
ST = {"warmup": (1, "warmup"), "cooldown": (2, "cooldown"), "interval": (3, "interval"),
      "recovery": (4, "recovery"), "rest": (5, "rest"), "repeat": (6, "repeat")}
EC = {"lap": (1, "lap.button"), "time": (2, "time"), "iterations": (7, "iterations"), "reps": (10, "reps")}
NO_TARGET = {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}
PULS_ZIEL = {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"}   # eigener Bereich: Werte 1/2, keine Zone


def lade_katalog(datei=KATALOG):
    if not datei.exists():
        sys.exit(f"Katalog fehlt: {datei} – einmal 'python3 kataloge_laden.py' ausführen.")
    cats = json.loads(datei.read_text(encoding="utf-8"))["categories"]
    return {c: set(v.get("exercises", {})) for c, v in cats.items()}


OBERKOERPER = ("Oberkörper", "TEST Zug", "TEST Druck")   # Aufwärmen + Leiter 1-2; sonst Unterkörper, 1 leichter Satz


def aufwaerm_art(w):
    """"standard" → oberkoerper/unterkoerper nach dem Workoutnamen; ein Name aus aufwaermen.json direkt."""
    art = w.get("warmup")
    if art == "standard":
        return "oberkoerper" if any(k in w["name"] for k in OBERKOERPER) else "unterkoerper"
    return art if art in ("oberkoerper", "unterkoerper") else None


def aufwaerm_bloecke(w):
    art = aufwaerm_art(w)
    if not art or not AUFWAERMEN.exists():
        return []
    namen = [b["name"] for b in w["blocks"]]
    bloecke = json.loads(AUFWAERMEN.read_text(encoding="utf-8"))[art]
    if w.get("nur_aufwaermen"):           # eigenes Aufwärm-Workout: alles außer "im_training"
        bloecke = [b for b in bloecke if not b.get("im_training")]
    elif w.get("aufwaermen_extern"):      # Kraft-Workout mit eigenem Aufwärm-Workout: nur "im_training"
        bloecke = [b for b in bloecke if b.get("im_training")]
    return [b for b in bloecke if not any(b.get("entfaellt_wenn", "\0") in n for n in namen)]


def ziel(w):
    """Index der ersten Übung des Hauptteils: Blöcke mit "vor_hauptteil" (Athletik, Springseil) zählen nicht."""
    return next((i for i, b in enumerate(w["blocks"]) if not b.get("vor_hauptteil")), None)


def katalog_fuer(sport):
    return KATALOG_YOGA if sport == "yoga" else KATALOG


def gueltiger_puls(p):
    return isinstance(p, list) and len(p) == 2 and all(isinstance(x, int) for x in p) and 40 <= p[0] < p[1] <= 220


def pruefe_plan(plan):
    """Fehlerliste des Plans (leer = in Ordnung). Fehlt ein Katalog, endet es mit sys.exit (lade_katalog)."""
    fehler = []
    kataloge = {}
    for w in plan["workouts"]:
        if w.get("sport", "kraft") not in SPORT:
            fehler.append(f"{w['name']}: sport muss eins von {', '.join(SPORT)} sein")
            continue
        datei = katalog_fuer(w.get("sport", "kraft"))
        kat = kataloge.setdefault(datei, lade_katalog(datei))
        if aufwaerm_art(w) and not AUFWAERMEN.exists():
            fehler.append(f"{w['name']}: warmup '{w['warmup']}', aber {AUFWAERMEN.name} fehlt")
        for b in w["blocks"] + aufwaerm_bloecke(w):
            key = b.get("garmin")
            if key:
                c, _, n = key.partition("/")
                if n not in kat.get(c, ()):
                    fehler.append(f"{w['name']} / {b['name']}: {key} gibt es nicht im Katalog")
            if sum(k in b for k in ("reps", "hold", "lap")) != 1:
                fehler.append(f"{w['name']} / {b['name']}: genau eins von 'reps', 'hold' oder 'lap' angeben")
            if "puls" in b and not gueltiger_puls(b["puls"]):
                fehler.append(f"{w['name']} / {b['name']}: 'puls' muss [unten, oben] sein (Schläge, unten < oben)")
            if isinstance(b.get("reps"), list) and len(b["reps"]) != b["sets"]:
                fehler.append(f"{w['name']} / {b['name']}: 'reps' als Liste braucht genau 'sets' Einträge")
    return fehler


KG = {"unitId": 8, "unitKey": "kilogram", "factor": 1000.0}

# ---------------- Workout-JSON bauen ----------------
class Builder:
    def __init__(self):
        self.order = 0
        self.child = 0

    def step(self, kind, cond, value=None, desc=None, key=None, child=None, kg=None, puls=None):
        self.order += 1
        s = {"type": "ExecutableStepDTO", "stepOrder": self.order,
             "stepType": {"stepTypeId": ST[kind][0], "stepTypeKey": ST[kind][1]},
             "endCondition": {"conditionTypeId": EC[cond][0], "conditionTypeKey": EC[cond][1]},
             "targetType": NO_TARGET}
        if value is not None:
            s["endConditionValue"] = value
        if desc:
            s["description"] = desc[:500]
        if key:
            s["category"], s["exerciseName"] = key.split("/")
        if child is not None:
            s["childStepId"] = child
        if puls:                        # Puls-Ziel je Schritt (Plan-Feld "puls": [unten, oben])
            s["targetType"] = PULS_ZIEL
            s["targetValueOne"], s["targetValueTwo"] = float(puls[0]), float(puls[1])
        if kg is not None:              # Garmins Gewichtsfeld des Satzes (Plan-Feld "kg")
            s["weightValue"], s["weightUnit"] = float(kg), KG
        return s

    def repeat(self, n, make_children):
        self.order += 1
        self.child += 1
        cid = self.child
        r = {"type": "RepeatGroupDTO", "stepOrder": self.order,
             "stepType": {"stepTypeId": ST["repeat"][0], "stepTypeKey": "repeat"},
             "numberOfIterations": n, "smartRepeat": False, "childStepId": cid,
             "endCondition": {"conditionTypeId": EC["iterations"][0], "conditionTypeKey": "iterations"},
             "endConditionValue": n}
        r["workoutSteps"] = make_children(cid)
        return r


RAMPE_PAUSE = 60        # zwischen den Aufwärmsätzen
RAMPE_VOR_SATZ1 = 120   # höchstens, vor einem Test (Stoppuhr) die volle Satzpause


def rampe(w, b):
    """Aufwärmsätze der ersten Übung des Hauptteils, direkt davor (ICS: "2 ansteigende Sätze" bzw. "1 leichter Satz")."""
    if w.get("rampe") is False or not aufwaerm_art(w) or ziel(w) is None:
        return []
    blk = w["blocks"][ziel(w)]
    r = w.get("rampe")
    if isinstance(r, dict):
        werte, cond = r["hold"], "time"
    elif isinstance(r, list):
        werte, cond = r, "reps"
    elif any(k in w["name"] for k in OBERKOERPER):
        werte, cond = ([max(1, blk["hold"] // 3), max(1, blk["hold"] * 2 // 3)], "time") if "hold" in blk else ([1, 2], "reps")
    elif "hold" in blk:
        werte, cond = [blk["hold"]], "time"
    elif "reps" in blk:
        werte, cond = [blk["reps"][0] if isinstance(blk["reps"], list) else blk["reps"]], "reps"
    else:
        return []
    leicht = "" if len(werte) > 1 else " · leicht, ohne Zusatzlast"
    seite = " · je Seite" if blk.get("sides") else ""
    vor_satz1 = blk.get("rest") or RAMPE_PAUSE
    if "lap" not in blk:
        vor_satz1 = min(vor_satz1, RAMPE_VOR_SATZ1)
    out = []
    for i, v in enumerate(werte, 1):
        out.append(b.step("warmup", cond, v, f"Aufwärmsatz{f' {i}/{len(werte)}' if len(werte) > 1 else ''} · {blk['name']}{leicht}{seite}", blk.get("garmin")))
        pause = RAMPE_PAUSE if i < len(werte) else vor_satz1
        out.append(b.step("rest", "time", pause, "Pause vor Satz 1" if i == len(werte) else "Pause · Aufwärmen"))
    return out


def baue_block(b, blk, seitenpause, art="interval", pause_art="rest"):
    sides = blk.get("sides") or [None]
    wechsel = blk.get("side_rest", seitenpause)   # Pause zwischen den Seiten

    def kinder(cid, blk=blk):
        out = []
        for i, side in enumerate(sides):
            if i and wechsel:
                out.append(b.step("rest", "time", wechsel, f"Seitenwechsel · {blk['name']}", child=cid))
            label = blk["name"] + (f" – {side}" if side else "")
            desc = label + (f" · {blk['note']}" if blk.get("note") else "")
            kg = blk.get("kg") if art == "interval" else None
            puls = blk.get("puls")
            if "lap" in blk:          # Stoppuhr, endet per Runden-Taste – Dauer jedes Versuchs wird gespeichert
                out.append(b.step(art, "lap", None, desc, blk.get("garmin"), cid, kg, puls))
            elif "hold" in blk:
                out.append(b.step(art, "time", blk["hold"], desc, blk.get("garmin"), cid, kg, puls))
            else:
                out.append(b.step(art, "reps", blk["reps"], desc, blk.get("garmin"), cid, kg, puls))
        if blk.get("rest"):     # Rad: Erholung locker weiterfahren ("recovery"), ohne Puls-Ziel (Puls fällt verzögert)
            out.append(b.step(pause_art, "time", blk["rest"], f"{'Pause' if pause_art == 'rest' else 'locker'} · {blk['name']}", child=cid))
        return out
    if isinstance(blk.get("reps"), list):   # Pyramide wie 5-4-4-4-4: jeder Satz ein eigener Schritt
        return [s for r in blk["reps"] for s in kinder(None, {**blk, "reps": r})]
    if blk["sets"] == 1:        # ein Durchgang: ohne Wiederholungsgruppe
        return kinder(None)
    return [b.repeat(blk["sets"], kinder)]


def baue_workout(w, seitenpause=0):
    b = Builder()
    steps = []
    if aufwaerm_art(w):
        for blk in aufwaerm_bloecke(w):
            steps += baue_block(b, blk, seitenpause, "warmup")
    elif isinstance(w.get("warmup"), dict):        # {"text": ..., "time": s, "puls": [u, o]} → Countdown
        steps.append(b.step("warmup", "time", w["warmup"]["time"], w["warmup"]["text"], puls=w["warmup"].get("puls")))
    elif w.get("warmup"):
        steps.append(b.step("warmup", "lap", desc=w["warmup"]))
    for i, blk in enumerate(w["blocks"]):
        if i == ziel(w):
            steps += rampe(w, b)
        steps += baue_block(b, blk, seitenpause, pause_art="recovery" if w.get("sport") == "rad_indoor" else "rest")
    if w.get("cooldown"):
        steps.append(b.step("cooldown", "lap", desc=w["cooldown"]))
    sport = SPORT[w.get("sport", "kraft")]
    return {"workoutName": w["name"] + SUFFIX, "description": w.get("description", "")[:1000],
            "sportType": sport,
            "workoutSegments": [{"segmentOrder": 1, "sportType": sport, "workoutSteps": steps}]}


def daten(w):
    """'date' als Liste – ein Workout kann an mehreren Tagen im Kalender stehen."""
    d = w.get("date") or []
    return [d] if isinstance(d, str) else list(d)


def uebersicht(w):
    print(f"\n{w['name']}  [{w.get('sport', 'kraft')}]  ({', '.join(daten(w)) or 'ohne Datum'})"
          + ("  – nicht in Garmin" if w.get("in_garmin") is False else ""))
    if w.get("warmup"):
        art = (f"{aufwaerm_art(w)}: " + (", ".join(x["name"] for x in aufwaerm_bloecke(w)) or "eigenes Workout")
               + (" (+ eigenes Workout)" if w.get("aufwaermen_extern") and aufwaerm_bloecke(w) else "")
               if aufwaerm_art(w) else
               f"Countdown {w['warmup']['time']} s" + (f", Puls {w['warmup']['puls'][0]}–{w['warmup']['puls'][1]}"
                                                       if w["warmup"].get("puls") else "")
               if isinstance(w["warmup"], dict) else "Text")
        print(f"  {'Aufwärmen':36} {art}")
        st = rampe(w, Builder())
        if st:
            dosis = "-".join(f"{s['endConditionValue']:g}" + (" s" if s["endCondition"]["conditionTypeKey"] == "time" else "")
                             for s in st[::2])
            print(f"  {'  Aufwärmsätze ' + w['blocks'][ziel(w)]['name']:36.36} {dosis:16} vor Satz 1 {st[-1]['endConditionValue']} s")
    for b in w["blocks"]:
        dosis = ("-".join(map(str, b["reps"])) if isinstance(b.get("reps"), list) else
                 f"{b['sets']} × {b['reps']}" if "reps" in b else
                 f"{b['sets']} × Stoppuhr" if "lap" in b else f"{b['sets']} × {b['hold']} s")
        if b.get("sides"):
            dosis += " je Seite"
        pause = f"Pause {b['rest']:>3} s" if b.get("rest") else ""
        kg = f"  {b['kg']:g} kg" if b.get("kg") is not None else ""
        puls = f"  Puls {b['puls'][0]}–{b['puls'][1]}" if b.get("puls") else ""
        print(f"  {b['name']:36} {dosis:16} {pause:12}  {b.get('garmin') or '(nur Text)'}{kg}{puls}")
    if w.get("cooldown"):
        print(f"  {'Cool-down':36} {w['cooldown'][:60]}")


# ---------------- Garmin ----------------
def suche(begriff):
    """Alle Katalogschlüssel, deren Kategorie oder Name den Begriff enthält: [(Katalog, Kategorie, Name)]."""
    t = begriff.upper()
    treffer = []
    for datei in (KATALOG, KATALOG_YOGA, pfade.KATALOGE / "Mobility.json", pfade.KATALOGE / "Pilates.json"):
        if not datei.exists():
            continue
        for c, ns in sorted(lade_katalog(datei).items()):
            for n in sorted(ns):
                if t in n or t in c:
                    treffer.append((datei.stem, c, n))
    return treffer


def anmelden(interaktiv=True):
    """Token-Login; ohne Tokens fragt es nach Passwort und MFA. interaktiv=False (launchd): Ausnahme statt Abfrage."""
    from garminconnect import Garmin
    if TOKEN_DIR.exists():
        try:
            g = Garmin()
            g.login(str(TOKEN_DIR))     # gespeicherte Tokens, ohne Passwort
            return g
        except Exception as e:
            if not interaktiv:
                raise RuntimeError(f"Garmin-Token ungültig oder abgelaufen ({e}) – einmal von Hand ausführen") from e
    if not interaktiv:
        raise RuntimeError(f"keine Garmin-Tokens in {TOKEN_DIR} – einmal von Hand ausführen")
    TOKEN_DIR.mkdir(mode=0o700, exist_ok=True)
    email = os.environ.get("GARMIN_EMAIL") or input("Garmin E-Mail: ")
    pw = os.environ.get("GARMIN_PASSWORD") or getpass.getpass("Garmin Passwort: ")
    g = Garmin(email, pw, prompt_mfa=lambda: input("MFA-Code: "))
    g.login(str(TOKEN_DIR))             # speichert die Tokens für die nächsten Läufe
    return g


def aufraeumen(dateien, trocken):
    """Skript-Workouts der Phasen dieser Plan-Dateien (Präfix 'P0 ', 'P1 ' …), die in keiner Datei mehr stehen
    oder dort 'in_garmin': false haben: alle Termine entfernen, Workout löschen."""
    plaene = [json.loads(Path(f).read_text(encoding="utf-8")) for f in dateien]
    soll = {w["name"] + SUFFIX for p in plaene for w in p["workouts"] if w.get("in_garmin") is not False}
    phasen = {w["name"].split(" ")[0] + " " for p in plaene for w in p["workouts"]}
    # Kurzpläne (mit Herkunft): nur Workouts derselben Kurzplan-Datei und nur der Wochen, deren Dateien übergeben sind
    quellen = {p.get("_quelle") for p in plaene}
    wochen = {m.group(1) for p in plaene for w in p["workouts"] if (m := re.match(r"K\d+ (W\d+) ", w["name"]))}
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    alt = [e for e in log if e["name"].endswith(SUFFIX) and any(e["name"].startswith(x) for x in phasen)
           and e["name"] not in soll and e.get("quelle") in quellen
           and (e.get("quelle") is None or (re.match(r"K\d+ (W\d+) ", e["name"]) or [None, None])[1] in wochen)]
    print(f"{len(alt)} Workouts ohne Platz im Plan ({', '.join(sorted(phasen))}):")
    for e in alt:
        print(f"  {e['name']}  ({len(e.get('termine', {}))} Termine)")
    if trocken or not alt:
        print("Trockenlauf, nichts gelöscht." if trocken else "Nichts zu tun.")
        return
    g = anmelden_erlaubt()
    from garminconnect import GarminConnectNotFoundError
    for e in alt:
        for t in (e.get("termine") or {}).values():
            if t:
                try:
                    g.unschedule_workout(t)
                except GarminConnectNotFoundError:
                    pass
        try:
            g.delete_workout(e["id"])
        except GarminConnectNotFoundError:
            pass
        log.remove(e)
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(alt)} Workouts samt Terminen gelöscht.")


BEISPIEL_FLAG = False


def anmelden_erlaubt(beispiel=None):
    """Anmelden für eine Aktion gegen das Konto; im Beispielmodus nur mit --beispiel."""
    pfade.garmin_erlaubt(BEISPIEL_FLAG if beispiel is None else beispiel)
    return anmelden()


def termin_id(g, wid, datum, antwort):
    """ID des Kalendereintrags: aus der Antwort, sonst über den Tag gesucht."""
    if isinstance(antwort, dict):
        for k in ("workoutScheduleId", "scheduledWorkoutId", "id"):
            if antwort.get(k):
                return antwort[k]
    for e in g.get_scheduled_workouts_by_period(datum, datum) or []:
        if (e.get("workout") or {}).get("workoutId") == wid:
            return e.get("workoutScheduleId")
    return None


def vorbereiten(plan, plan_pfad=None, nur=None):
    """Plan prüfen (Abbruch bei Fehlern), optional auf --nur filtern, Übersicht drucken, Garmin-JSON bauen.
    Liefert (weg, payloads, zeitraum); weg = Workouts mit "in_garmin": false."""
    if (plan_pfad and pfade.BEISPIEL in Path(plan_pfad).resolve().parents) or str(plan.get("_hinweis", "")).startswith("Beispiel"):
        print("Hinweis: Das ist eine Beispiel-Datei – ein Beispiel, kein Trainingsplan für dich.", file=sys.stderr)
    fehler = pruefe_plan(plan)
    if fehler:
        sys.exit("Plan-Datei fehlerhaft:\n  " + "\n  ".join(fehler))
    if nur:
        plan["workouts"] = [w for w in plan["workouts"] if nur in w["name"]]
        if not plan["workouts"]:
            sys.exit(f"Kein Workout mit '{nur}' im Namen.")
    for w in plan["workouts"]:
        uebersicht(w)
    alle_daten = [d for w in plan["workouts"] for d in daten(w)]
    zeitraum = plan.get("zeitraum") or ([min(alle_daten), max(alle_daten)] if alle_daten else None)
    weg = [w for w in plan["workouts"] if w.get("in_garmin") is False]
    plan["workouts"] = [w for w in plan["workouts"] if w.get("in_garmin") is not False]
    payloads = [(w, baue_workout(w, plan.get("seitenpause", 0))) for w in plan["workouts"]]
    return weg, payloads, zeitraum


def trocken_schreiben(payloads, plan_pfad):
    """Garmin-JSON zur Ansicht neben die Plan-Datei (im Beispielmodus ins Temp-Verzeichnis)."""
    out = Path(plan_pfad).with_suffix(".garmin.json")
    if pfade.BEISPIELMODUS:                 # im Beispielmodus nie neben die Eingabe schreiben
        out = pfade.SCHREIBEN / out.name
    out.write_text(json.dumps([p for _, p in payloads], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTrockenlauf ok, nichts hochgeladen. Garmin-JSON zur Ansicht: {out if pfade.BEISPIELMODUS else out.name}")
    return out


def hochladen(weg, payloads, zeitraum, planen=False, neu_planen=False, beispiel=False, quelle=None):
    """Workouts anlegen bzw. aktualisieren, optional einplanen; erstellt.json fortschreiben.
    weg = Workouts mit "in_garmin": false, payloads = [(Workout, Garmin-JSON)] aus vorbereiten().
    quelle (z. B. Name der Kurzplan-Datei) wird je Workout in erstellt.json vermerkt (Schutz vor Namensgleichheit)."""
    im_zeitraum = lambda d: zeitraum is not None and zeitraum[0] <= d <= zeitraum[1]
    pfade.garmin_erlaubt(beispiel)        # vor dem Import: im Beispielmodus ohne --beispiel sofort Schluss
    from garminconnect import GarminConnectNotFoundError
    g = anmelden_erlaubt(beispiel)
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    print()
    for w in weg:            # nicht (mehr) in Garmin: Termine im Zeitraum raus, Workout ohne Termine löschen
        e = next((x for x in log if x["name"] == w["name"] + SUFFIX), None)
        if not e:
            continue
        termine = e.get("termine", {})
        for d in [d for d in termine if im_zeitraum(d)]:
            if termine[d]:
                try:
                    g.unschedule_workout(termine[d])
                except GarminConnectNotFoundError:
                    pass
            del termine[d]
        if not termine:
            try:
                g.delete_workout(e["id"])
            except GarminConnectNotFoundError:
                pass
            log.remove(e)
            print(f"nicht in Garmin, gelöscht: {e['name']}")
        else:
            print(f"nicht in Garmin, Termine {zeitraum[0]}–{zeitraum[1]} entfernt: {e['name']}")
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    eintraege = []
    veraltet = set()        # Tage ab heute mit Terminen, die noch einen alten Inhalt auf die Uhr bringen
    heute = pfade.heute().isoformat()
    for w, p in payloads:
        e = next((x for x in log if x["name"] == p["workoutName"]), None)
        if e:
            try:
                g.update_workout(e["id"], p)
                txt = f"aktualisiert: {p['workoutName']} (ID {e['id']})"
            except GarminConnectNotFoundError:   # in Connect von Hand gelöscht
                log.remove(e)
                e = None
        if not e:
            res = g.upload_workout(p)
            e = {"id": res["workoutId"], "name": p["workoutName"]}
            log.append(e)
            txt = f"angelegt: {p['workoutName']} (ID {e['id']})"
        e["hash"] = hashlib.sha1(json.dumps(p, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
        if quelle:
            e["quelle"] = quelle
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")

        if planen:
            termine = e.setdefault("termine", {})
            if "date" in e:                      # altes Log-Format: ein Termin
                termine[e.pop("date")] = e.pop("termin", None)
            soll = daten(w)
            geplant = e.setdefault("geplant_mit", {})
            veraltet |= {d for d in termine if im_zeitraum(d) and d in soll and d >= heute and geplant.get(d) != e["hash"]}
            for d in [d for d in termine if im_zeitraum(d) and (d not in soll or neu_planen)]:
                if termine[d]:
                    try:
                        g.unschedule_workout(termine[d])
                    except GarminConnectNotFoundError:
                        pass
                del termine[d]
                geplant.pop(d, None)
                if d not in soll:
                    txt += f", Termin {d} entfernt"
            eintraege.append((w, e))
            LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        print(txt)

    # Tag für Tag einplanen: Garmin zeigt die Einträge eines Tages in der Reihenfolge,
    # in der sie eingeplant wurden – also wie die Workouts in der Plan-Datei stehen.
    if veraltet and not neu_planen:      # ganzen Tag neu setzen, damit die Reihenfolge der Plan-Datei bleibt
        print(f"\nInhalt geändert, Termine neu: {', '.join(sorted(veraltet))}")
        for w, e in eintraege:
            for d in [d for d in e["termine"] if d in veraltet]:
                if e["termine"][d]:
                    try:
                        g.unschedule_workout(e["termine"][d])
                    except GarminConnectNotFoundError:
                        pass
                del e["termine"][d]
                e["geplant_mit"].pop(d, None)
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    if eintraege:
        print()
        for d in sorted({d for w, _ in eintraege for d in daten(w)}):
            neu = []
            for w, e in eintraege:
                if d in daten(w) and d not in e["termine"]:
                    e["termine"][d] = termin_id(g, e["id"], d, g.schedule_workout(e["id"], d))
                    e["geplant_mit"][d] = e["hash"]
                    neu.append(w["name"])
            LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
            if neu:
                print(f"Kalender {d}: {' · '.join(neu)}")
    print("\nFertig. In Connect prüfen, dann Uhr synchronisieren.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="*")
    ap.add_argument("--trocken", action="store_true", help="nichts hochladen, nur prüfen und JSON schreiben")
    ap.add_argument("--planen", action="store_true", help="Workouts am Datum in den Kalender eintragen")
    ap.add_argument("--loeschen", action="store_true", help="vom Skript angelegte Workouts entfernen")
    ap.add_argument("--suche", help="Übungskatalog nach Begriff durchsuchen")
    ap.add_argument("--nur", help="nur Workouts, deren Name diesen Text enthält")
    ap.add_argument("--neu-planen", action="store_true",
                    help="mit --planen: Termine erst entfernen, dann in der Reihenfolge der Plan-Datei neu setzen")
    ap.add_argument("--aufraeumen", action="store_true",
                    help="Skript-Workouts der Phasen dieser Dateien löschen, die in keiner Datei mehr vorkommen")
    ap.add_argument("--beispiel", action="store_true",
                    help="ohne einstellungen.json trotzdem mit dem Garmin-Konto arbeiten (Beispielmodus)")
    a = ap.parse_args()
    global BEISPIEL_FLAG
    BEISPIEL_FLAG = a.beispiel
    pfade.hinweis()

    if a.suche:
        treffer = suche(a.suche)
        for stem, c, n in treffer:
            print(f"{stem:9}  {c}/{n}")
        import katalog
        idx = katalog.Index()
        if idx.mit_namen:                       # zusätzlich über Garmins deutsche/englische Namen
            alte = {f"{c}/{n}" for _, c, n in treffer}
            namen = [e for e in idx.finde(a.suche, 25) if e.schluessel not in alte]
            if namen:
                print("über Namen:" if treffer else "Über Namen:")
                for e in namen:
                    print(f"{e.katalog:9}  {e.schluessel:45} {e.anzeige()}")
            treffer = treffer or namen
        if not treffer:
            print(f"Nichts gefunden für '{a.suche}' in {pfade.KATALOGE}"
                  + (" (Beispielmodus: nur ein Auszug; voller Katalog nach 'python3 kataloge_laden.py')." if pfade.BEISPIELMODUS else "."),
                  file=sys.stderr)
        return

    if a.loeschen:
        if not LOG.exists():
            print("Nichts zu löschen.")
            return
        g = anmelden_erlaubt()
        rest = []
        for e in json.loads(LOG.read_text(encoding="utf-8")):
            try:
                g.delete_workout(e["id"])
                print(f"gelöscht: {e['name']}")
            except Exception as ex:
                print(f"! {e['name']}: {ex}")
                rest.append(e)
        if rest:
            LOG.write_text(json.dumps(rest, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            LOG.unlink()
        return

    if not a.plan:
        ap.error("Plan-Datei fehlt")
    if a.aufraeumen:
        return aufraeumen(a.plan, a.trocken)
    if len(a.plan) > 1:
        ap.error("bitte eine Plan-Datei (mehrere nur mit --aufraeumen)")
    a.plan = a.plan[0]
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    weg, payloads, zeitraum = vorbereiten(plan, a.plan, a.nur)
    if a.trocken:
        trocken_schreiben(payloads, a.plan)
        return
    hochladen(weg, payloads, zeitraum, a.planen, a.neu_planen, BEISPIEL_FLAG, plan.get("_quelle"))


if __name__ == "__main__":
    main()
