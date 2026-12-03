#!/usr/bin/env python3
"""
Werte von Uhr und Waage aus Garmin Connect ins Trainingstagebuch, in garmin_taeglich.tsv und als Wochen-Chart.

  python3 garmin_tageswerte.py                    # letzte 7 Tage (Standard, auch für launchd)
  python3 garmin_tageswerte.py --von 2030-01-07   # ab Datum nachholen
  python3 garmin_tageswerte.py --trocken          # nur zeigen, nichts schreiben
  python3 garmin_tageswerte.py --nicht-interaktiv # launchd: keine Passwortabfrage, Fehler als Mitteilung, Exit 1
  python3 garmin_tageswerte.py --ordner KOPIE --ohne-sperre   # nur für Tests
  python3 garmin_tageswerte.py --beispiel         # ohne einstellungen.json: schreibt nur ins Temp-Verzeichnis

Tagebuch (Ist-Spalte): Bereich "Automatisch" (Gewicht, Körper, Ruhepuls, HRV, Schlaf, Weitere) je Tag und
"Woche automatisch" am Sonntag, unter den Handfeldern (Ordnung: tagebuch.ordnen). Ein Feld wird nur gefüllt, wenn es leer ist oder noch
den Wert enthält, den das Skript zuletzt geschrieben hat (laut TSV) – Handeinträge und Korrekturen bleiben stehen.
Chart: Tagebuch/Charts/garmin_<J>-KW<nn>.png, die letzten 4 Wochen bis zum Sonntag der Woche.
Regeln, Schwellen und Basislinie: tagebuch.json im Datenordner ("regeln", "quellen", "basislinie"), Anleitung docs/tagebuch.md.
Sicher schreiben: je Datei einmal pro Lauf, nur bei Änderung, nicht wenn die Datei in den letzten 10 min geändert wurde,
über Temp-Datei + os.replace. Unerwarteter Kopf oder Trennzeichen → Datei bleibt unangetastet, Fehler.
"""
import argparse, csv, datetime, io, os, statistics, subprocess, sys, tempfile, time
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

import pfade                                                                          # noqa: E402
from garmin_upload import anmelden                                                    # noqa: E402
from tagebuch import (KOPF, TAGE, AUTOMATISCH, AUTO, AUTO_WOCHE, GARMIN_WOCHENCHECK, KFA_ZIEL,  # noqa: E402
                      KONFIG, AUTO_FELD, SCHLAF_FELD, ordnen)

TAGEBUCH = pfade.TAGEBUCH
LOGDATEI = pfade.LOGDATEI
SPERRE_S = 600                              # Datei in den letzten 10 min geändert → auslassen
REGELN = {"gewicht_minus": 0.5, "ruhepuls_plus": 5, "hrv_naechte": 3, "schlaf_naechte": 3, "schlaf_hand_max": 2,
          "schlaf_score_minus": 10, **KONFIG.get("regeln", {})}
RUHEPULS_PLUS = REGELN["ruhepuls_plus"]           # Wochenmittel so viele Schläge über dem Mittel der 4 Wochen davor
HRV_NAECHTE = REGELN["hrv_naechte"]               # HRV so viele Nächte in Folge unter dem Band
SCHLAF_NAECHTE = REGELN["schlaf_naechte"]         # Schlaf so viele Nächte in Folge schlechter
SCHLAF_HAND_MAX = REGELN["schlaf_hand_max"]       # Tagebuch-Schlaf 1–5: bis hierher gilt als schlecht
SCHLAF_SCORE_MINUS = REGELN["schlaf_score_minus"]  # Garmin-Score so weit unter seinem 4-Wochen-Median gilt als schlecht
GEWICHT_MINUS = REGELN["gewicht_minus"]           # fällt mehr als so viele kg pro Woche → zuerst Essen
QUELLEN = KONFIG.get("quellen", {})               # optionaler Verweis je Regel, steht in Klammern hinter der Notiz
_basis = KONFIG.get("basislinie") or {}
BASIS_BIS = datetime.date.fromisoformat(_basis["bis"]) if _basis.get("bis") else None   # bis dahin nur Basislinie
BASIS_NOTIZ = _basis.get("notiz", "Basislinie, nicht bewertet")
BASIS_CHART = _basis.get("chart", "Basislinie, nicht bewertet")


def in_basis(so):
    return BASIS_BIS is not None and so <= BASIS_BIS


def quelle(regel, davor=""):
    """Klammer hinter einer Regel-Notiz: davor (z. B. 'Tagebuch') und der Verweis aus 'quellen', sonst nichts."""
    teile = [x for x in (davor, QUELLEN.get(regel)) if x]
    return f" ({', '.join(teile)})" if teile else ""
SPALTEN = ["datum", "ruhepuls", "hrv_nacht", "hrv_7t", "hrv_band_unten", "hrv_band_oben", "hrv_status",
           "schlaf_min", "tief_min", "rem_min", "wach_min", "schlafscore", "atem_nacht", "schlafstress",
           "gewicht_kg", "koerperfett_pct", "muskelmasse_kg",
           "fettmasse_kg", "fettfrei_kg", "koerperwasser_pct", "knochenmasse_kg", "bmi",
           "stress_tag", "intensitaet_mittel_min", "intensitaet_hoch_min", "last_akut", "last_chronisch", "acwr",
           "trainingszustand", "vo2max", "fitnessalter", "spo2_nacht", "spo2_min",
           "abgerufen_um"]
KOERPER_ZEILE, HRV_ZEILE, SCHLAF_ZEILE, WEITERE_ZEILE = (AUTO_FELD[r] for r in ("koerper", "hrv", "schlaf", "weitere"))
GEWICHT_ZEILE, RUHEPULS_ZEILE = AUTO_FELD["gewicht"], AUTO_FELD["ruhepuls"]
(KFA_W, FETT_W, MUSKEL_W, RUHEPULS_W, HRV_W, SCHLAF_W, INTENSITAET_W, CHART_W) = (f for f, _, _ in GARMIN_WOCHENCHECK)
ZUSTAND = {"PRODUCTIVE": "produktiv", "MAINTAINING": "erhaltend", "RECOVERY": "Erholung", "UNPRODUCTIVE": "unproduktiv",
           "DETRAINING": "Formverlust", "PEAKING": "Höchstform", "OVERREACHING": "Überlastung", "STRAINED": "angespannt",
           "NO_STATUS": "kein Status"}
# Chart (Richtlinien dataviz: eine Datenfarbe, Tageswerte gedämpft, eine Achse je Diagramm, Raster zurückhaltend)
FLAECHE, TEXT, TEXT2, RASTER, PUNKT, LINIE, WOCHE = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df", "#a3a29d", "#2a78d6", "#ecebe7"


class Fehler(Exception):
    pass


def log(text):
    zeile = f"{pfade.jetzt():%Y-%m-%d %H:%M} {text}"
    print(zeile)
    try:
        LOGDATEI.parent.mkdir(parents=True, exist_ok=True)
        with LOGDATEI.open("a") as f:
            f.write(zeile + "\n")
    except OSError:
        pass


def mitteilung(text):
    """Mitteilung in macOS (osascript); auf anderen Systemen nur das Log."""
    if sys.platform != "darwin":
        return
    subprocess.run(["osascript", "-e", 'on run argv', "-e", 'display notification (item 1 of argv) with title "Garmin-Tageswerte"',
                    "-e", 'end run', text[:200]],
                   check=False, capture_output=True)


# ---------------- Garmin ----------------
def holen(g, d):
    """Alle Werte eines Tages; fehlt etwas (Uhr nicht synchronisiert), bleibt es leer."""
    r = {"datum": d}

    def versuch(was, f):
        try:
            f()
        except Exception as e:
            log(f"{d} {was} nicht abrufbar: {e}")

    def hrv():
        h = (g.get_hrv_data(d) or {}).get("hrvSummary") or {}
        b = h.get("baseline") or {}
        r.update(hrv_nacht=h.get("lastNightAvg"), hrv_7t=h.get("weeklyAvg"), hrv_band_unten=b.get("balancedLow"),
                 hrv_band_oben=b.get("balancedUpper"), hrv_status=h.get("status"))

    def ruhepuls():
        werte = ((g.get_rhr_day(d).get("allMetrics") or {}).get("metricsMap") or {}).get("WELLNESS_RESTING_HEART_RATE") or []
        r["ruhepuls"] = round(werte[0]["value"]) if werte and werte[0].get("value") else None

    def schlaf():
        s = g.get_sleep_data(d).get("dailySleepDTO") or {}
        minuten = lambda k: round(s[k] / 60) if s.get(k) else None
        if s.get("sleepTimeSeconds"):
            r.update(schlaf_min=minuten("sleepTimeSeconds"), tief_min=minuten("deepSleepSeconds"),
                     rem_min=minuten("remSleepSeconds"), wach_min=minuten("awakeSleepSeconds"),
                     schlafscore=((s.get("sleepScores") or {}).get("overall") or {}).get("value"),
                     atem_nacht=s.get("averageRespirationValue"), schlafstress=s.get("avgSleepStress"))

    def koerper():
        waegungen = [x for x in g.get_daily_weigh_ins(d).get("dateWeightList") or [] if x.get("weight")]
        if waegungen:
            w = min(waegungen, key=lambda x: x.get("date") or 0)        # erste Wägung des Tages
            kg = w["weight"] / 1000
            fett = kg * w["bodyFat"] / 100 if w.get("bodyFat") else None
            r.update(gewicht_kg=round(kg, 2), koerperfett_pct=w.get("bodyFat"),
                     muskelmasse_kg=round(w["muscleMass"] / 1000, 2) if w.get("muscleMass") else None,
                     fettmasse_kg=round(fett, 2) if fett is not None else None,
                     fettfrei_kg=round(kg - fett, 2) if fett is not None else None,
                     koerperwasser_pct=w.get("bodyWater"), bmi=round(w["bmi"], 1) if w.get("bmi") else None,
                     knochenmasse_kg=round(w["boneMass"] / 1000, 2) if w.get("boneMass") else None)

    def tag():
        st = g.get_stats(d) or {}
        r.update(stress_tag=st.get("averageStressLevel") if (st.get("averageStressLevel") or -1) >= 0 else None,
                 intensitaet_mittel_min=st.get("moderateIntensityMinutes"),
                 intensitaet_hoch_min=st.get("vigorousIntensityMinutes"))

    def training():
        ts = g.get_training_status(d) or {}
        daten = ((ts.get("mostRecentTrainingStatus") or {}).get("latestTrainingStatusData") or {}).values()
        t = next((x for x in daten if x.get("primaryTrainingDevice")), next(iter(daten), {}))
        last = t.get("acuteTrainingLoadDTO") or {}
        phrase = (t.get("trainingStatusFeedbackPhrase") or "").rsplit("_", 1)[0]
        r.update(last_akut=last.get("dailyTrainingLoadAcute"), last_chronisch=last.get("dailyTrainingLoadChronic"),
                 acwr=last.get("dailyAcuteChronicWorkloadRatio"), trainingszustand=ZUSTAND.get(phrase, phrase or None),
                 vo2max=((ts.get("mostRecentVO2Max") or {}).get("generic") or {}).get("vo2MaxPreciseValue"))

    def fitnessalter():
        f = (g.get_fitness_age_daily(d, d) or [{}])[0].get("values") or {}
        r["fitnessalter"] = round(f["fitnessAge"], 1) if f.get("fitnessAge") else None

    def spo2():
        s = g.get_spo2_data(d) or {}
        r.update(spo2_nacht=s.get("avgSleepSpO2"), spo2_min=s.get("lowestSpO2"))

    for was, f in [("HRV", hrv), ("Ruhepuls", ruhepuls), ("Schlaf", schlaf), ("Körperwerte", koerper),
                   ("Tageswerte", tag), ("Trainingszustand", training), ("Fitnessalter", fitnessalter), ("SpO2", spo2)]:
        versuch(was, f)
    return r


# ---------------- Dateien ----------------
def lesen(datei, trenner, kopf, bom):
    """Inhalt, Zeilen und Änderungszeitpunkt; Kopf oder Trennzeichen anders als erwartet → Fehler."""
    text = datei.read_text(encoding="utf-8-sig" if bom else "utf-8")
    mtime = datei.stat().st_mtime
    zeilen = list(csv.reader(io.StringIO(text), delimiter=trenner))
    if not zeilen or zeilen[0] != kopf:
        raise Fehler(f"{datei.name}: unerwarteter Kopf oder Trennzeichen – nicht angefasst ({(zeilen or [[]])[0][:3]})")
    return text, zeilen, mtime


def schreiben_roh(datei, alt, neu, mtime, ohne_sperre, trocken, binaer=False, bom=False):
    """Einmal je Lauf und nur bei Änderung; nicht bei frischer oder inzwischen geänderter Datei. Liefert Status."""
    if neu == alt:
        return "unverändert"
    if trocken:
        return "würde geschrieben"
    if datei.exists():
        jetzt = datei.stat().st_mtime
        if mtime is not None and jetzt != mtime:
            return "übersprungen: seit dem Lesen geändert"
        if not ohne_sperre and time.time() - jetzt < SPERRE_S:
            return "übersprungen: in den letzten 10 min geändert"
    datei.parent.mkdir(parents=True, exist_ok=True)
    modus = datei.stat().st_mode & 0o777 if datei.exists() else 0o644     # mkstemp legt 600 an: Rechte übernehmen
    fd, tmp = tempfile.mkstemp(dir=datei.parent, prefix=f".{datei.name}.", suffix=".tmp")
    os.fchmod(fd, modus)
    if binaer:
        with os.fdopen(fd, "wb") as f:
            f.write(neu)
    else:
        with os.fdopen(fd, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
            f.write(neu)
    os.replace(tmp, datei)
    return "geschrieben"


def schreiben(datei, alt_text, zeilen, trenner, bom, mtime, ohne_sperre, trocken):
    out = io.StringIO()
    csv.writer(out, delimiter=trenner, lineterminator="\n").writerows(zeilen)
    return schreiben_roh(datei, alt_text, out.getvalue(), mtime, ohne_sperre, trocken, bom=bom)


def tsv_laden(datei):
    """TSV lesen; eine ältere Fassung mit weniger Spalten wird übernommen und beim Schreiben ergänzt."""
    if not datei.exists():
        return "", {}, None
    text = datei.read_text(encoding="utf-8")
    zeilen = list(csv.reader(io.StringIO(text), delimiter="\t"))
    kopf = zeilen[0] if zeilen else []
    if not kopf or kopf[0] != "datum" or not set(kopf) <= set(SPALTEN):
        raise Fehler(f"{datei.name}: unerwarteter Kopf oder Trennzeichen – nicht angefasst ({kopf[:3]})")
    return text, {z[0]: dict(zip(kopf, z)) for z in zeilen[1:] if z}, datei.stat().st_mtime


def tsv_zeile(r):
    return [("" if r.get(k) is None else str(r[k])) for k in SPALTEN]


# ---------------- Texte fürs Tagebuch ----------------
def zahl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def komma(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",")


def vorzeichen(x, stellen=1):
    return ("+" if x > 0 else "") + komma(x, stellen)


def tagestexte(r):
    """Feld → Text im Tagebuch für einen TSV-Datensatz (fehlt der Wert, fehlt das Feld)."""
    t, z = {}, lambda k: zahl(r.get(k))
    if z("ruhepuls") is not None:
        t[RUHEPULS_ZEILE] = str(round(z("ruhepuls")))
    if z("gewicht_kg") is not None:
        t[GEWICHT_ZEILE] = komma(z("gewicht_kg"))
    if z("hrv_nacht") is not None:
        band = (f" · Band {round(z('hrv_band_unten'))}–{round(z('hrv_band_oben'))}"
                if z("hrv_band_unten") is not None and z("hrv_band_oben") is not None else "")
        t[HRV_ZEILE] = f"{round(z('hrv_nacht'))}{band}" + (f" · {r['hrv_status']}" if r.get("hrv_status") else "")
    if z("schlaf_min") is not None:
        m = round(z("schlaf_min"))
        t[SCHLAF_ZEILE] = f"{m // 60}:{m % 60:02d} h" + (f" · Score {round(z('schlafscore'))}" if z("schlafscore") is not None else "")
    weitere = [f"Stress {round(z('stress_tag'))}" if z("stress_tag") is not None else "",
               f"Intensität {round(z('intensitaet_mittel_min') or 0)} min (hoch {round(z('intensitaet_hoch_min') or 0)})"
               if z("intensitaet_mittel_min") is not None or z("intensitaet_hoch_min") is not None else "",
               f"Last {round(z('last_akut'))}" + (f" (ACWR {komma(z('acwr'))})" if z("acwr") is not None else "")
               if z("last_akut") is not None else "",
               r.get("trainingszustand") or "",
               f"SpO2 {round(z('spo2_nacht'))} %" + (f" (min {round(z('spo2_min'))})" if z("spo2_min") is not None else "")
               if z("spo2_nacht") is not None else "",
               f"Atmung {round(z('atem_nacht'))}" if z("atem_nacht") is not None else "",
               f"VO2max {komma(z('vo2max'))}" if z("vo2max") is not None else "",
               f"Fitnessalter {komma(z('fitnessalter'))}" if z("fitnessalter") is not None else ""]
    if any(weitere):
        t[WEITERE_ZEILE] = " · ".join(x for x in weitere if x)
    koerper = [f"KFA {komma(z('koerperfett_pct'))} %" if z("koerperfett_pct") is not None else "",
               f"Fett {komma(z('fettmasse_kg'))} kg" if z("fettmasse_kg") is not None else "",
               f"Muskel {komma(z('muskelmasse_kg'))} kg" if z("muskelmasse_kg") is not None else "",
               f"Wasser {komma(z('koerperwasser_pct'))} %" if z("koerperwasser_pct") is not None else "",
               f"Knochen {komma(z('knochenmasse_kg'))} kg" if z("knochenmasse_kg") is not None else "",
               f"BMI {komma(z('bmi'))}" if z("bmi") is not None else ""]
    if any(koerper):
        t[KOERPER_ZEILE] = " · ".join(x for x in koerper if x)
    return t


def folge(tage, ist_schlecht):
    """Längste Folge aufeinanderfolgender Tage (Liste von Daten), an denen ist_schlecht gilt."""
    best = lauf = 0
    vorher = None
    for d in tage:
        if ist_schlecht(d):
            lauf = lauf + 1 if vorher and d - vorher == datetime.timedelta(days=1) and lauf else 1
            vorher = d
        else:
            lauf, vorher = 0, None
        best = max(best, lauf)
    return best


def chart_pfad(so):
    jahr, kw, _ = so.isocalendar()
    return Path("Charts") / f"garmin_{jahr}-KW{kw:02d}.png"


def wochentexte(so, daten, schlaf_hand):
    """Wochencheck-Felder → (Ist, Notiz) für die Woche, die am Sonntag so endet."""
    woche = [so - datetime.timedelta(days=i) for i in range(6, -1, -1)]
    vorwoche = [d - datetime.timedelta(days=7) for d in woche]
    wert = lambda d, k: zahl((daten.get(d.isoformat()) or {}).get(k))

    def mittel(tage, k):
        v = [wert(d, k) for d in tage if wert(d, k) is not None]
        return statistics.mean(v) if v else None
    t = {}

    gw, gv = mittel(woche, "gewicht_kg"), mittel(vorwoche, "gewicht_kg")
    if gw is not None:
        t["Gewicht 7-Tage-Mittel"] = (komma(gw), "")
        if gv is not None:
            diff = gw - gv
            notiz = (f"Regel ausgelöst: Gewicht fällt mehr als {komma(GEWICHT_MINUS)} kg pro Woche – zuerst Essen "
                     f"korrigieren{quelle('gewicht')}" if diff < -GEWICHT_MINUS else "")
            t["Gewicht Veränderung zur Vorwoche"] = (vorzeichen(diff), notiz)

    rp = mittel(woche, "ruhepuls")
    if rp is not None:
        vor4 = [so - datetime.timedelta(days=i) for i in range(34, 6, -1)]
        if in_basis(so):
            notiz = BASIS_NOTIZ
        else:
            nach_basis = [d for d in vor4 if (BASIS_BIS is None or d > BASIS_BIS) and wert(d, "ruhepuls") is not None]
            if len(nach_basis) < 21:
                notiz = (f"Vergleich ab {(BASIS_BIS + datetime.timedelta(days=28)):%d.%m.%Y} (4 Wochen nach der Basislinie)"
                         if BASIS_BIS else "Vergleich, sobald in den 4 Wochen davor 21 Werte vorliegen")
            else:
                ref = statistics.mean(wert(d, "ruhepuls") for d in nach_basis)
                notiz = (f"4 Wochen davor {komma(ref)}" + (f" · Regel ausgelöst: Wochenmittel +{RUHEPULS_PLUS}"
                         f"{quelle('ruhepuls')}" if rp - ref >= RUHEPULS_PLUS else ""))
        t[RUHEPULS_W] = (komma(rp), notiz)

    if any(wert(d, "hrv_nacht") is not None for d in woche):
        rueck = [so - datetime.timedelta(days=i) for i in range(6 + HRV_NAECHTE - 1, -1, -1)]  # Folgen über den Wochenanfang
        unter = lambda d: (wert(d, "hrv_nacht") is not None and wert(d, "hrv_band_unten") is not None
                           and wert(d, "hrv_nacht") < wert(d, "hrv_band_unten"))
        n = folge(rueck, unter)
        if in_basis(so):
            notiz = BASIS_NOTIZ
        else:
            notiz = f"Regel ausgelöst: HRV {HRV_NAECHTE} Nächte in Folge unter dem Band{quelle('hrv')}" if n >= HRV_NAECHTE else ""
        t[HRV_W] = (str(n), notiz)

    sm = mittel(woche, "schlaf_min")
    if sm is not None or any(d in schlaf_hand for d in woche):
        sc = mittel(woche, "schlafscore")
        ist = (f"{round(sm) // 60}:{round(sm) % 60:02d} h" if sm is not None else "") + (
            f" · Score {round(sc)}" if sc is not None else "")
        rueck = [so - datetime.timedelta(days=i) for i in range(6 + SCHLAF_NAECHTE - 1, -1, -1)]

        def score_schlecht(d):
            s = wert(d, "schlafscore")
            vor = [wert(x, "schlafscore") for x in (d - datetime.timedelta(days=i) for i in range(1, 29))]
            vor = [v for v in vor if v is not None]
            return s is not None and len(vor) >= 14 and s < statistics.median(vor) - SCHLAF_SCORE_MINUS
        hand = folge(rueck, lambda d: schlaf_hand.get(d) is not None and schlaf_hand[d] <= SCHLAF_HAND_MAX)
        uhr = folge(rueck, score_schlecht)
        notiz = (f"Regel ausgelöst: Schlaf {SCHLAF_NAECHTE} Nächte in Folge schlechter"
                 f"{quelle('schlaf', 'Tagebuch' if hand >= SCHLAF_NAECHTE else 'Garmin-Score')}"
                 if max(hand, uhr) >= SCHLAF_NAECHTE else "")
        t[SCHLAF_W] = (ist.lstrip(" ·"), notiz)

    for feld, k, einheit in [(KFA_W, "koerperfett_pct", "%"), (FETT_W, "fettmasse_kg", "kg"), (MUSKEL_W, "muskelmasse_kg", "kg")]:
        jetzt, vor = mittel(woche, k), mittel(vorwoche, k)
        if jetzt is not None:
            ist = f"{komma(jetzt)} {einheit}" + (f" ({vorzeichen(jetzt - vor)})" if vor is not None else "")
            notiz = (f"noch {komma(jetzt - KFA_ZIEL)} Punkte bis unter {KFA_ZIEL} %"
                     if feld == KFA_W and KFA_ZIEL is not None and jetzt >= KFA_ZIEL else "")
            t[feld] = (ist, notiz)

    im = [wert(d, "intensitaet_mittel_min") for d in woche]
    ih = [wert(d, "intensitaet_hoch_min") for d in woche]
    if any(v is not None for v in im + ih):
        t[INTENSITAET_W] = (str(round(sum(v or 0 for v in im) + 2 * sum(v or 0 for v in ih))), "")

    if any(daten.get(d.isoformat()) for d in woche):
        t[CHART_W] = (str(chart_pfad(so)), "")
    return t


# ---------------- Chart ----------------
def chart_png(so, daten):
    """PNG (bytes): letzte 4 Wochen bis so, je Messgröße ein Diagramm; Punkte = Tageswert, Linie = 7-Tage-Mittel."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter

    tage = [so - datetime.timedelta(days=i) for i in range(27, -1, -1)]
    wert = lambda d, k: zahl((daten.get(d.isoformat()) or {}).get(k))
    tafeln = [("Gewicht", "gewicht_kg", "kg"), ("Körperfett", "koerperfett_pct", "%"),
              ("Fettmasse", "fettmasse_kg", "kg"), ("Muskelmasse", "muskelmasse_kg", "kg"),
              ("Ruhepuls", "ruhepuls", "/min"), ("HRV nachts", "hrv_nacht", "ms"),
              ("Schlaf-Score", "schlafscore", ""), ("Stress (Tag)", "stress_tag", "")]
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": RASTER, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT})
    fig, achsen = plt.subplots(4, 2, figsize=(10, 11), facecolor=FLAECHE, sharex=True)
    mo = so - datetime.timedelta(days=6)
    for ax, (titel, k, einheit) in zip(achsen.flat, tafeln):
        ax.set_facecolor(FLAECHE)
        ax.axvspan(mo - datetime.timedelta(hours=12), so + datetime.timedelta(hours=12), color=WOCHE, lw=0, zorder=0)
        ax.grid(axis="y", color=RASTER, lw=0.8, zorder=1)
        for seite in ("top", "right", "left"):
            ax.spines[seite].set_visible(False)
        ax.tick_params(length=0)
        x = [d for d in tage if wert(d, k) is not None]
        if not x:
            ax.set_title(f"{titel}: keine Daten", loc="left", color=TEXT2)
            continue
        if k == "hrv_nacht":
            band = [d for d in tage if wert(d, "hrv_band_unten") is not None and wert(d, "hrv_band_oben") is not None]
            ax.fill_between(band, [wert(d, "hrv_band_unten") for d in band], [wert(d, "hrv_band_oben") for d in band],
                            color=LINIE, alpha=0.12, lw=0, zorder=1)
        ax.scatter(x, [wert(d, k) for d in x], s=18, color=PUNKT, zorder=3, linewidths=0)
        mittel7 = []
        for d in tage:
            v = [wert(d - datetime.timedelta(days=i), k) for i in range(7)]
            v = [y for y in v if y is not None]
            mittel7.append(statistics.mean(v) if len(v) >= 3 and d <= x[-1] else None)   # Linie endet beim letzten Wert
        ax.plot(tage, mittel7, color=LINIE, lw=2, zorder=4, solid_capstyle="round")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}".replace(".", ",")))
        woche_jetzt = [wert(d, k) for d in tage[-7:] if wert(d, k) is not None]
        woche_vor = [wert(d, k) for d in tage[-14:-7] if wert(d, k) is not None]
        kopf = titel
        if woche_jetzt:
            m = statistics.mean(woche_jetzt)
            kopf += f"  {komma(m)} {einheit}".rstrip()
            if woche_vor:
                kopf += f"  ({vorzeichen(m - statistics.mean(woche_vor))} zur Vorwoche)"
        if k == "koerperfett_pct" and KFA_ZIEL is not None:
            kopf += f"  · Ziel unter {KFA_ZIEL} %"
        if k == "hrv_nacht":
            kopf += "\nFläche = Normalbereich" + (f"  · {BASIS_CHART}" if in_basis(so) else "")
        ax.set_title(kopf, loc="left", fontsize=9.5, color=TEXT)
    for ax in achsen[-1]:
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    jahr, kw, _ = so.isocalendar()
    fig.suptitle(f"KW{kw:02d}/{jahr}: {mo:%d.%m.}–{so:%d.%m.%Y}   ·   Punkte = Tageswert, Linie = 7-Tage-Mittel, "
                 f"hinterlegt = diese Woche", x=0.02, ha="left", fontsize=10.5, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=110, facecolor=FLAECHE, metadata={"Software": None})
    plt.close(fig)
    return out.getvalue()


# ---------------- Tagebuch ----------------
def setzen(zeile, i, neu, alt):
    """Feld setzen, wenn leer oder noch der zuletzt vom Skript geschriebene Wert. Liefert True bei Änderung."""
    if neu is None or zeile[i] == neu:
        return False
    if zeile[i] == "" or (alt is not None and zeile[i] == alt):
        zeile[i] = neu
        return True
    return False


def tagebuch_aktualisieren(zeilen, tage, alt, neu, wochen, alt_wochen):
    """Änderungen an einer Tagebuchdatei (Zeilen ohne Kopf). Fehlende automatische Zeilen werden angehängt, danach
    ordnet ordnen() alles. Liefert (neue Zeilen, Liste der geänderten Felder)."""
    i_d, i_b, i_f, i_i, i_n = (KOPF.index(k) for k in ("Datum", "Bereich", "Feld", "Ist", "Notiz"))
    zeilen = ordnen(zeilen)                    # alte Tagebücher: automatische Felder bekommen ihren Bereich
    geaendert = []
    for d in tage:
        dt = d.strftime("%d.%m.%Y")
        da = {z[i_f] for z in zeilen if z[i_d] == dt and z[i_b] == AUTO}
        if any(z[i_d] == dt and z[i_b] == "Tagescheck" for z in zeilen):
            for f, skala in AUTOMATISCH:
                if f not in da:
                    zeilen.append([dt, TAGE[d.weekday()], AUTO, f, "", "", skala, ""])
                    geaendert.append(f"{dt} {f} (Zeile neu)")
        t_neu, t_alt = neu.get(d, {}), alt.get(d, {})
        for z in zeilen:
            if z[i_d] == dt and z[i_b] == AUTO and z[i_f] in t_neu:
                if setzen(z, i_i, t_neu[z[i_f]], t_alt.get(z[i_f])):
                    geaendert.append(f"{dt} {z[i_f]} = {z[i_i]}")
    for so, t_neu in wochen.items():
        dt = so.strftime("%d.%m.%Y")
        da = {z[i_f] for z in zeilen if z[i_d] == dt and z[i_b] == AUTO_WOCHE}
        if any(z[i_d] == dt and z[i_b] in ("Wochencheck", AUTO_WOCHE) for z in zeilen):
            for f, soll, skala in GARMIN_WOCHENCHECK:
                if f not in da:
                    zeilen.append([dt, "Sonntag", AUTO_WOCHE, f, soll, "", skala, ""])
                    geaendert.append(f"{dt} {f} (Zeile neu)")
        t_alt = alt_wochen.get(so, {})
        for z in zeilen:
            if z[i_d] == dt and z[i_b] == AUTO_WOCHE and z[i_f] in t_neu:
                ist, notiz = t_neu[z[i_f]]
                a_ist, a_notiz = t_alt.get(z[i_f], (None, None))
                if setzen(z, i_i, ist, a_ist):
                    geaendert.append(f"{dt} {z[i_f]} = {z[i_i]}")
                if setzen(z, i_n, notiz or None, a_notiz or None):
                    geaendert.append(f"{dt} {z[i_f]} Notiz = {z[i_n]}")
                elif not notiz and a_notiz and z[i_n] == a_notiz:       # Regel greift nicht mehr: eigene Notiz entfernen
                    z[i_n] = ""
                    geaendert.append(f"{dt} {z[i_f]} Notiz entfernt")
    return ordnen(zeilen), geaendert


def schlaf_hand_lesen(ordner):
    """Tagebuch-Schlaf 1–5 aller Wochendateien: {Datum: Wert}."""
    out = {}
    for datei in ordner.glob("trainingstagebuch_*-KW*_*.csv"):
        try:
            _, zeilen, _ = lesen(datei, ";", KOPF, bom=True)
        except Fehler:
            continue
        for z in zeilen[1:]:
            if z[2] == "Tagescheck" and z[3] == SCHLAF_FELD and zahl(z[5].replace(",", ".")) is not None:
                out[datetime.datetime.strptime(z[0], "%d.%m.%Y").date()] = zahl(z[5].replace(",", "."))
    return out


# ---------------- Ablauf ----------------
def lauf(a):
    ordner = Path(a.ordner).resolve() if a.ordner else TAGEBUCH
    tsv = ordner / "garmin_taeglich.tsv"
    heute = pfade.heute()
    von = datetime.date.fromisoformat(a.von) if a.von else heute - datetime.timedelta(days=6)
    tage = [von + datetime.timedelta(days=i) for i in range((heute - von).days + 1)]

    tsv_text, alt_daten, tsv_mtime = tsv_laden(tsv)
    pfade.garmin_erlaubt(a.beispiel)
    g = anmelden(interaktiv=not a.nicht_interaktiv)
    stempel = pfade.jetzt().isoformat(timespec="minutes")
    neu_daten = dict(alt_daten)
    for d in tage:
        r = holen(g, d.isoformat())
        alt = alt_daten.get(d.isoformat(), {})
        for k in SPALTEN[1:-1]:          # fehlt ein Wert jetzt, den es schon gab, den alten behalten
            if r.get(k) is None and alt.get(k):
                r[k] = alt[k]
        r = {k: ("" if r.get(k) is None else str(r[k])) for k in SPALTEN[:-1]}
        gleich = all(r[k] == alt.get(k, "") for k in SPALTEN[:-1])
        r["abgerufen_um"] = alt.get("abgerufen_um", "") if gleich else (stempel if any(r[k] for k in SPALTEN[1:-1]) else "")
        if any(r[k] for k in SPALTEN[1:-1]):
            neu_daten[d.isoformat()] = r
        texte = tagestexte(r)
        log(f"{d} " + (" · ".join(f"{k}={v}" for k, v in texte.items()) if texte else "noch keine Werte"))

    fehler = []
    schlaf_hand = schlaf_hand_lesen(ordner)
    wochen_so = sorted({d + datetime.timedelta(days=6 - d.weekday()) for d in tage})
    for datei in sorted({p for d in tage for p in ordner.glob(f"trainingstagebuch_{d.isocalendar()[0]}-KW{d.isocalendar()[1]:02d}_*.csv")}):
        try:
            text, zeilen, mtime = lesen(datei, ";", KOPF, bom=True)
        except Fehler as e:
            fehler.append(str(e))
            continue
        in_datei = [d for d in tage if any(z[0] == d.strftime("%d.%m.%Y") for z in zeilen[1:])]
        so_datei = [so for so in wochen_so if any(z[0] == so.strftime("%d.%m.%Y") for z in zeilen[1:])]
        alt = {d: tagestexte(alt_daten.get(d.isoformat(), {})) for d in in_datei}
        neu = {d: tagestexte(neu_daten.get(d.isoformat(), {})) for d in in_datei}
        alt_w = {so: wochentexte(so, alt_daten, schlaf_hand) for so in so_datei}
        neu_w = {so: wochentexte(so, neu_daten, schlaf_hand) for so in so_datei}
        rest, geaendert = tagebuch_aktualisieren(zeilen[1:], in_datei, alt, neu, neu_w, alt_w)
        status = schreiben(datei, text, [zeilen[0]] + rest, ";", True, mtime, a.ohne_sperre, a.trocken)
        log(f"{datei.name}: {status}" + (f" ({len(geaendert)} Felder)" if geaendert and status != "unverändert" else ""))
        for x in geaendert if a.trocken or status == "geschrieben" else []:
            log(f"  {x}")

    tsv_zeilen = [SPALTEN] + [tsv_zeile(neu_daten[k]) for k in sorted(neu_daten)]
    out = io.StringIO()
    csv.writer(out, delimiter="\t", lineterminator="\n").writerows(tsv_zeilen)
    log(f"{tsv.name}: {schreiben_roh(tsv, tsv_text, out.getvalue(), tsv_mtime, a.ohne_sperre, a.trocken)}")

    try:
        import matplotlib  # noqa: F401  (nur für den Wochen-Chart)
    except ImportError:
        log("matplotlib fehlt: Wochen-Chart übersprungen (pip install -r requirements.txt).")
        wochen_so = []
    for so in wochen_so:
        if not any(neu_daten.get((so - datetime.timedelta(days=i)).isoformat()) for i in range(7)):
            continue
        pfad = ordner / chart_pfad(so)
        alt_png = pfad.read_bytes() if pfad.exists() else b""
        status = schreiben_roh(pfad, alt_png, chart_png(so, neu_daten), pfad.stat().st_mtime if pfad.exists() else None,
                               True, a.trocken, binaer=True)     # Charts schreibt nur das Skript: keine 10-min-Sperre
        log(f"{chart_pfad(so)}: {status}")
    if fehler:
        raise Fehler("; ".join(fehler))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--von", help="ab Datum (YYYY-MM-DD), Standard: die letzten 7 Tage")
    ap.add_argument("--trocken", action="store_true", help="nur zeigen, nichts schreiben")
    ap.add_argument("--nicht-interaktiv", action="store_true", help="für launchd: keine Abfrage, Fehler als Mitteilung")
    ap.add_argument("--ordner", help="anderer Tagebuch-Ordner (Tests)")
    ap.add_argument("--ohne-sperre", action="store_true", help="10-Minuten-Sperre abschalten (nur Tests)")
    ap.add_argument("--beispiel", action="store_true", help="ohne einstellungen.json ausdrücklich zulassen (Beispielmodus)")
    a = ap.parse_args()
    try:
        lauf(a)
    except Exception as e:
        log(f"FEHLER: {e}")
        mitteilung(f"Fehler: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
