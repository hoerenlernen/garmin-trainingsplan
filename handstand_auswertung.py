#!/usr/bin/env python3
"""
Handstand-Versuche aus Garmin auswerten: Dauer jedes Versuchs und Median je Übung.

  python3 handstand_auswertung.py                 # letzte 14 Tage
  python3 handstand_auswertung.py --tage 30
  python3 handstand_auswertung.py --workout "Oberkörper A"   # beliebiges anderes Workout
  python3 handstand_auswertung.py --tagebuch      # Ergebnis zusätzlich in die Notiz der Tagebuch-Zeile

Grundlage: Aktivitäten, die mit einem Workout "… Skill Handstand …" auf der Uhr gestartet wurden.
Jeder Satz der Aktivität trägt den Index seines Workout-Schritts (wktStepIndex); darüber wird er
dem Schritt des aktuellen Workouts in Garmin zugeordnet. Ergebnisse landen zusätzlich in handstand_protokoll.csv
(jede Aktivität nur einmal).

Hinweis: Wird das Workout nach dem Training geändert (andere Schrittfolge), passen ältere
Aktivitäten nicht mehr dazu. Deshalb zeitnah auswerten – das Protokoll hält den Stand fest.
Ausführliche Anleitung für alle Skripte: docs/skripte.md
"""
import argparse, csv, datetime, io, statistics
from pathlib import Path

import pfade
from garmin_upload import anmelden

TAGEBUCH = pfade.TAGEBUCH
PROTOKOLL = TAGEBUCH / "handstand_protokoll.csv"
FELDER = ["Datum", "Aktivität", "Workout", "Übung", "Versuche", "Dauern (s)", "Median (s)"]


def schritte_fit(steps, out=None):
    """Workout-Schritte in der Reihenfolge, die die Uhr nummeriert: Kinder, danach die Wiederholung."""
    out = [] if out is None else out
    for s in steps:
        if s["type"] == "RepeatGroupDTO":
            schritte_fit(s["workoutSteps"], out)
            out.append(None)
        else:
            out.append(s)
    return out


def uebung(step):
    text = (step.get("description") or "").split(" · ")[0]
    return text or step.get("exerciseName") or step["stepType"]["stepTypeKey"]


def auswerten(g, akt):
    w = g.get_workout_by_id(akt["workoutId"])
    fit = schritte_fit(w["workoutSegments"][0]["workoutSteps"])
    dauern, stoppuhr = {}, {}
    for s in g.get_activity_exercise_sets(akt["activityId"]).get("exerciseSets") or []:
        i = s.get("wktStepIndex")
        if s.get("setType") != "ACTIVE" or i is None or i >= len(fit) or fit[i] is None:
            continue
        if fit[i]["stepType"]["stepTypeKey"] != "interval":     # Aufwärmen/Cool-down nicht werten
            continue
        ueb = uebung(fit[i])
        dauern.setdefault(ueb, []).append(round(s.get("duration") or 0, 1))
        stoppuhr[ueb] = fit[i]["endCondition"]["conditionTypeKey"] == "lap.button"
    return w["workoutName"], dauern, stoppuhr


def kurzfassung(dauern, stoppuhr):
    """Für die Tagebuch-Notiz: Stoppuhr-Übungen als Median, Countdown-Übungen mit den Einzelzeiten."""
    teile = []
    for ueb, d in dauern.items():
        name = ueb.split(",")[0]
        if stoppuhr.get(ueb):
            teile.append(f"{name} Median {statistics.median(d):g} s ({len(d)} Versuche)")
        else:
            teile.append(f"{name} {'/'.join(f'{x:g}' for x in d)} s")
    return "Garmin: " + " · ".join(teile)


def ins_tagebuch(datum, feld_text, notiz):
    """Notiz der Trainingszeile im Wochen-Tagebuch setzen bzw. ergänzen. 'Ist' bleibt unberührt."""
    tag = datetime.date.fromisoformat(datum)
    jahr, kw, _ = tag.isocalendar()
    dateien = sorted(TAGEBUCH.glob(f"trainingstagebuch_{jahr}-KW{kw:02d}_*.csv"))
    if not dateien:
        return f"kein Tagebuch für KW{kw:02d} gefunden"
    datei = dateien[0]
    zeilen = list(csv.reader(io.StringIO(datei.read_text(encoding="utf-8-sig")), delimiter=";"))
    kopf, d_txt = zeilen[0], tag.strftime("%d.%m.%Y")
    i_d, i_b, i_f, i_n = (kopf.index(k) for k in ("Datum", "Bereich", "Feld", "Notiz"))
    for z in zeilen[1:]:
        if z[i_d] == d_txt and z[i_b] == "Training" and feld_text in z[i_f]:
            if notiz in z[i_n]:
                return f"{datei.name}: steht schon drin"
            z[i_n] = f"{z[i_n]} | {notiz}" if z[i_n] else notiz
            out = io.StringIO()
            csv.writer(out, delimiter=";", lineterminator="\n").writerows(zeilen)
            datei.write_text(out.getvalue(), encoding="utf-8-sig")
            return f"{datei.name}: Notiz {d_txt} gesetzt"
    return f"{datei.name}: keine Zeile '{feld_text}' am {d_txt}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tage", type=int, default=14, help="Aktivitäten der letzten N Tage (Standard 14)")
    ap.add_argument("--workout", default="Skill Handstand", help="Teil des Workout-Namens")
    ap.add_argument("--tagebuch", action="store_true", help="Ergebnis in die Notiz der Tagebuch-Zeile schreiben")
    ap.add_argument("--beispiel", action="store_true", help="ohne einstellungen.json ausdrücklich zulassen (Beispielmodus)")
    a = ap.parse_args()
    pfade.garmin_erlaubt(a.beispiel)

    bis = pfade.heute()
    von = bis - datetime.timedelta(days=a.tage)
    g = anmelden()
    akts = [x for x in g.get_activities_by_date(von.isoformat(), bis.isoformat())
            if x.get("workoutId") and a.workout in (x.get("activityName") or "")]
    if not akts:
        print(f"Keine Aktivität mit '{a.workout}' zwischen {von} und {bis}.")
        return

    schon = set()
    if PROTOKOLL.exists():
        with PROTOKOLL.open(newline="") as f:
            schon = {r["Aktivität"] for r in csv.DictReader(f, delimiter=";")}
    neu = []
    for akt in sorted(akts, key=lambda x: x["startTimeLocal"]):
        name, dauern, stoppuhr = auswerten(g, akt)
        datum = akt["startTimeLocal"][:10]
        print(f"\n{datum}  {name}")
        for ueb, d in dauern.items():
            med = statistics.median(d)
            print(f"  {ueb:32} {len(d)} Versuche  {' · '.join(f'{x:g}' for x in d):40}  Median {med:g} s")
            if str(akt["activityId"]) not in schon:
                neu.append({"Datum": datum, "Aktivität": akt["activityId"], "Workout": name, "Übung": ueb,
                            "Versuche": len(d), "Dauern (s)": " ".join(f"{x:g}" for x in d),
                            "Median (s)": f"{med:g}"})
        if a.tagebuch and dauern:
            print("  → " + ins_tagebuch(datum, a.workout, kurzfassung(dauern, stoppuhr)))
    if neu:
        kopf = not PROTOKOLL.exists()
        with PROTOKOLL.open("a", newline="") as f:
            wr = csv.DictWriter(f, FELDER, delimiter=";")
            if kopf:
                wr.writeheader()
            wr.writerows(neu)
        print(f"\n{len(neu)} Zeilen ins Protokoll: {PROTOKOLL.name}")


if __name__ == "__main__":
    main()
