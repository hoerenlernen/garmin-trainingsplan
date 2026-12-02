#!/usr/bin/env python3
"""
Vergleicht zwei Sätze von Wochen-Plandateien (normalisiertes JSON, sortierte Schlüssel).

  python3 wochen_vergleich.py ORDNER_A ORDNER_B p1          # p1_w*.json in beiden Ordnern
  python3 wochen_vergleich.py . /tmp/test p1 --nur-struktur  # Texte (description, note, …) ausblenden

Workouts werden über den Namen zugeordnet, Blöcke über ihre Position. Jede Abweichung erscheint als
Pfad mit beiden Werten. Endet mit Fehlercode 1, wenn es Abweichungen gibt.
Ausführliche Anleitung für alle Skripte: docs/skripte.md
"""
import argparse, json, sys
from pathlib import Path

TEXT = {"description", "note", "cooldown", "_info", "text"}   # frei formulierte Felder


def normal(x):
    return json.loads(json.dumps(x, sort_keys=True, ensure_ascii=False))


def diff(a, b, pfad, out, nur_struktur):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if nur_struktur and k in TEXT:
                continue
            if k not in a or k not in b:
                out.append((f"{pfad}.{k}", a.get(k, "∅"), b.get(k, "∅")))
            else:
                diff(a[k], b[k], f"{pfad}.{k}", out, nur_struktur)
    elif isinstance(a, list) and isinstance(b, list) and a and isinstance(a[0], dict):
        for i in range(max(len(a), len(b))):
            if i >= len(a) or i >= len(b):
                out.append((f"{pfad}[{i}]", a[i]["name"] if i < len(a) else "∅", b[i]["name"] if i < len(b) else "∅"))
            else:
                diff(a[i], b[i], f"{pfad}[{i}]", out, nur_struktur)
    elif a != b:
        out.append((pfad, a, b))


def vergleiche(pa, pb, nur_struktur):
    a, b = normal(json.loads(pa.read_text(encoding="utf-8"))), normal(json.loads(pb.read_text(encoding="utf-8")))
    out = []
    oben_a = {k: v for k, v in a.items() if k != "workouts"}
    oben_b = {k: v for k, v in b.items() if k != "workouts"}
    diff(oben_a, oben_b, "", out, nur_struktur)
    wa = {w["name"]: w for w in a["workouts"]}
    wb = {w["name"]: w for w in b["workouts"]}
    reihe_a, reihe_b = [w["name"] for w in a["workouts"]], [w["name"] for w in b["workouts"]]
    if [n for n in reihe_a if n in wb] != [n for n in reihe_b if n in wa]:
        out.append(("Reihenfolge", reihe_a, reihe_b))
    for n in reihe_a:
        if n not in wb:
            out.append((n, "vorhanden", "∅"))
    for n in reihe_b:
        if n not in wa:
            out.append((n, "∅", "vorhanden"))
    for n in reihe_a:
        if n in wb:
            diff(wa[n], wb[n], n, out, nur_struktur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("praefix", help="z. B. p1 für p1_w1.json …")
    ap.add_argument("--nur-struktur", action="store_true", help="Textfelder nicht vergleichen")
    args = ap.parse_args()
    gesamt = 0
    n = 1
    while (Path(args.a) / f"{args.praefix}_w{n}.json").exists() or (Path(args.b) / f"{args.praefix}_w{n}.json").exists():
        pa, pb = Path(args.a) / f"{args.praefix}_w{n}.json", Path(args.b) / f"{args.praefix}_w{n}.json"
        if not pa.exists() or not pb.exists():
            print(f"== W{n}: fehlt in {'A' if not pa.exists() else 'B'}")
            gesamt += 1
        else:
            out = vergleiche(pa, pb, args.nur_struktur)
            print(f"== W{n}: {len(out)} Abweichungen")
            for p, x, y in out:
                print(f"  {p}\n     A: {json.dumps(x, ensure_ascii=False)}\n     B: {json.dumps(y, ensure_ascii=False)}")
            gesamt += len(out)
        n += 1
    print(f"\nGesamt: {gesamt} Abweichungen")
    sys.exit(1 if gesamt else 0)


if __name__ == "__main__":
    main()
