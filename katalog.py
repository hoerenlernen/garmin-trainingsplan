#!/usr/bin/env python3
"""
Garmins Übungskataloge mit Namen und Muskelgruppen: Suche über deutsche und englische Namen.

Quellen (von kataloge_laden.py in den Katalog-Ordner geladen, öffentlich, gehören Garmin):
  Exercises.json, Yoga.json                 Schlüssel KATEGORIE/NAME mit primaryMuscles / secondaryMuscles
  exercise_types_de.properties              deutsche Namen:  KATEGORIE_NAME=Name
  exercise_types.properties                 englische Namen
Fehlen die Namensdateien, gibt es nur die Schlüssel als Text ("GOBLET_SQUAT" → "Goblet Squat").

  python3 katalog.py kniebeuge            # Suche wie im Assistenten
"""
import difflib, json, re, sys
from pathlib import Path

import pfade

MUSKELN_DE = {   # eigene Übersetzung der Garmin-Muskelschlüssel
    "ABDUCTORS": "Abduktoren", "ABS": "Bauch", "ADDUCTORS": "Adduktoren", "BICEPS": "Bizeps", "CALVES": "Waden",
    "CHEST": "Brust", "FOREARM": "Unterarm", "GLUTES": "Gesäß", "HAMSTRINGS": "Beinbeuger", "HIPS": "Hüfte",
    "LATS": "Latissimus", "LOWER_BACK": "unterer Rücken", "OBLIQUES": "schräge Bauchmuskeln", "QUADS": "Quadrizeps",
    "SHOULDERS": "Schultern", "TRAPS": "Trapez", "TRICEPS": "Trizeps", "NECK": "Nacken",
}
MUSKELN_EN = {k: k.replace("_", " ").lower() for k in MUSKELN_DE}
KATALOGE = ("Exercises.json", "Yoga.json")


def lies_properties(daten):
    """Java-.properties (bytes oder str) → dict. Spezifikation: ISO-8859-1 mit \\uXXXX; Garmin liefert UTF-8."""
    if isinstance(daten, bytes):
        try:
            text = daten.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = daten.decode("latin-1")
    else:
        text = daten
    zeilen, puffer = [], ""
    for z in text.splitlines():
        z = puffer + z.lstrip() if puffer else z.strip()
        if not puffer and (not z or z[0] in "#!"):
            continue
        if re.search(r"(?<!\\)(\\\\)*\\$", z):          # Fortsetzungszeile
            puffer = z[:-1]
            continue
        puffer = ""
        zeilen.append(z)
    out = {}
    for z in zeilen:
        m = re.match(r"((?:\\.|[^=:\s\\])+)\s*[=:\s]\s*(.*)$", z)
        if not m:
            continue
        schluessel, wert = (_unescape(x) for x in m.groups())
        out[schluessel] = wert
    return out


def _unescape(text):
    """Escapes wie Java: \\uXXXX, \\t \\n \\r \\f, sonst \\x → x (z. B. \\: \\= \\#)."""
    ersatz = {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}
    return re.sub(r"\\(u[0-9a-fA-F]{4}|.)",
                  lambda m: chr(int(m.group(1)[1:], 16)) if len(m.group(1)) == 5 else ersatz.get(m.group(1), m.group(1)), text)


def wortanfang(woerter, name):
    """Jedes Suchwort ist der Anfang eines Wortes im Namen ("kniebe" passt zu "goblet kniebeuge", "arm" nicht zu "plank")."""
    teile = name.split()
    return all(any(t.startswith(w) for t in teile) for w in woerter)


def normiere(text):
    t = text.casefold()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return " ".join(re.sub(r"[-_/,()]+", " ", t).split())


def lade_details(datei):
    """{(Kategorie, Name): {"primaer": [...], "sekundaer": [...]}} aus einem Katalog."""
    d = json.loads(Path(datei).read_text(encoding="utf-8"))
    return {(c, n): {"primaer": [m for m in x.get("primaryMuscles", []) if m],
                     "sekundaer": [m for m in x.get("secondaryMuscles", []) if m]}
            for c, v in d["categories"].items() for n, x in v.get("exercises", {}).items()}


def uebersetzungen(props, paare):
    """Namen je Katalogpaar: nachgeschlagen als KATEGORIE_NAME (nie am Unterstrich getrennt)."""
    return {(c, n): props[f"{c}_{n}"] for c, n in paare if f"{c}_{n}" in props}


def klartext(name):
    return name.replace("_", " ").title()


class Eintrag:
    __slots__ = ("schluessel", "katalog", "de", "en", "eigen", "muskeln")

    def __init__(self, schluessel, katalog, de=None, en=None, muskeln=None):
        self.schluessel, self.katalog, self.de, self.en = schluessel, katalog, de, en
        self.eigen = []                       # Namen aus uebungen.json
        self.muskeln = muskeln or {"primaer": [], "sekundaer": []}

    @property
    def sport(self):
        return "yoga" if self.katalog == "Yoga" else "kraft"

    def anzeige(self, sprache="de"):
        name = (self.de or self.en) if sprache == "de" else (self.en or self.de)
        return name or klartext(self.schluessel.split("/")[1])

    def namen(self):
        return [x for x in (self.de, self.en, klartext(self.schluessel.split("/")[1]), *self.eigen) if x]

    def __repr__(self):
        return f"{self.anzeige()} [{self.schluessel}]"


class Index:
    """Alle Katalogübungen mit ihren Namen. finde() für Vorschläge, aufloesen() für eindeutige Zuordnung."""

    def __init__(self, ordner=None, uebungen=None):
        ordner = Path(ordner or pfade.KATALOGE)
        de = self._props(ordner / "exercise_types_de.properties")
        en = self._props(ordner / "exercise_types.properties")
        self.mit_namen = bool(de or en)
        self.eintraege = {}
        for datei in KATALOGE:
            if not (ordner / datei).exists():
                continue
            details = lade_details(ordner / datei)
            de_n, en_n = uebersetzungen(de, details), uebersetzungen(en, details)
            kat = Path(datei).stem             # gleiche Schlüssel gibt es in Exercises und Yoga (z. B. PLANK/PLANK)
            for (c, n), m in details.items():
                k = f"{c}/{n}"
                self.eintraege[(kat, k)] = Eintrag(k, kat, de_n.get((c, n)), en_n.get((c, n)), m)
        uebungen = Path(uebungen) if uebungen else pfade.UEBUNGEN
        if uebungen.exists():
            for u in json.loads(uebungen.read_text(encoding="utf-8")).get("uebungen", []):
                e = self.get(u.get("garmin") or "", "Yoga" if u.get("sport") == "yoga" else "Exercises")
                if e:
                    e.eigen += [u["name"], *u.get("ics", [])]
        self._norm = {k: [normiere(x) for x in e.namen()] for k, e in self.eintraege.items()}

    @staticmethod
    def _props(datei):
        return lies_properties(datei.read_bytes()) if datei.exists() else {}

    def __len__(self):
        return len(self.eintraege)

    def get(self, schluessel, katalog=None):
        """Eintrag zum Schlüssel KAT/NAME; ohne katalog zuerst Exercises, dann Yoga."""
        for kat in ([katalog] if katalog else ["Exercises", "Yoga"]):
            if (kat, schluessel) in self.eintraege:
                return self.eintraege[(kat, schluessel)]
        return None

    def _auswahl(self, katalog):
        """Namen je Schlüssel, optional nur aus einem Katalog ("Exercises" oder "Yoga")."""
        return {k: ns for k, ns in self._norm.items() if not katalog or self.eintraege[k].katalog == katalog}

    def finde(self, text, n=8, katalog=None):
        """Vorschläge: genaue Treffer, dann alle Wörter als Teilstring (kürzere Namen zuerst), sonst ähnliche."""
        q = normiere(text)
        if not q:
            return []
        norm = self._auswahl(katalog)
        direkt = [k for k in norm if k[1] == text.strip().upper() or k[1].split("/")[1] == q.upper().replace(" ", "_")]
        if direkt:
            return [self.eintraege[k] for k in direkt[:n]]
        genau = [k for k, ns in norm.items() if q in ns]
        woerter = q.split()
        teil = sorted((k for k, ns in norm.items() if k not in genau and any(all(w in x for w in woerter) for x in ns)),
                      key=lambda k: (min(len(x) for x in norm[k] if all(w in x for w in woerter)), k))
        treffer = genau + teil
        if not treffer:
            alle = {x: k for k, ns in norm.items() for x in ns}
            treffer = list(dict.fromkeys(alle[x] for x in difflib.get_close_matches(q, alle, n=n, cutoff=0.6)))
        return [self.eintraege[k] for k in treffer[:n]]

    def aufloesen(self, text, katalog=None):
        """(Eintrag, []) bei eindeutiger Zuordnung, sonst (None, Kandidaten). Reihenfolge:
        [KAT/NAME] → genauer Name → eindeutiger Wortanfang → mehrdeutig (Kandidaten) bzw. unbekannt ([])."""
        t = text.strip()
        m = re.fullmatch(r"\[?([A-Za-z0-9_]+/[A-Za-z0-9_]+)\]?", t)
        if m:
            e = self.get(m.group(1).upper(), katalog)
            return (e, []) if e else (None, [])
        norm = self._auswahl(katalog)
        q = normiere(t)
        genau = [k for k, ns in norm.items() if q in ns]
        if len(genau) == 1:
            return self.eintraege[genau[0]], []
        if genau:
            return None, [self.eintraege[k] for k in genau[:3]]
        woerter = q.split()
        teil = [k for k, ns in norm.items() if any(wortanfang(woerter, x) for x in ns)]
        if len(teil) == 1:
            return self.eintraege[teil[0]], []
        return None, self.finde(t, 3, katalog) if teil else []


def muskeln_text(liste, sprache="de"):
    tab = MUSKELN_DE if sprache == "de" else MUSKELN_EN
    return ", ".join(tab.get(m, m.lower()) for m in liste)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pfade.hinweis()
    idx = Index()
    for e in idx.finde(" ".join(sys.argv[1:]), 15):
        print(f"{e.anzeige():45} {e.katalog:9}  {e.schluessel:45} {muskeln_text(e.muskeln['primaer'])}")


if __name__ == "__main__":
    main()
