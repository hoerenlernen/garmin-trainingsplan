#!/usr/bin/env python3
"""
Sucht vor dem Veröffentlichen nach persönlichen Daten: jede Zeile jeder Datei gegen eine Sperrliste (reguläre Ausdrücke).
Die Sperrliste gehört NICHT ins Repo (sie enthält ja genau das, was nicht hinein soll).

  python3 werkzeuge/privat_pruefen.py SPERRLISTE                 # Arbeitsstand: alles, was git verfolgt oder neu aufnehmen würde
  python3 werkzeuge/privat_pruefen.py SPERRLISTE --index         # nur der Index (für den pre-commit-Hook)
  python3 werkzeuge/privat_pruefen.py SPERRLISTE --historie      # zusätzlich die ganze History: Diffs, Autor, E-Mail, Messages
  python3 werkzeuge/privat_pruefen.py SPERRLISTE --ausnahmen AUSNAHMEN

Sperrliste: je Zeile ein regulärer Ausdruck (ohne Groß-/Kleinschreibung), # = Kommentar.
Ausnahmen: je Zeile  Datei-Glob <TAB> Muster (genau wie in der Sperrliste) <TAB> Regex, die die Zeile erfüllen muss.
ICS-Dateien werden vorher entfaltet, damit kein Begriff über eine Zeilenfaltung rutscht.
Ende mit Fehlercode 1, wenn es ungeklärte Treffer gibt.

pre-commit-Hook (einmal je Klon, Pfad zur eigenen Sperrliste):
  git config privat.sperrliste /pfad/sperrliste.txt
  git config privat.ausnahmen /pfad/ausnahmen.txt        # optional
  cp werkzeuge/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
pre-push-Hook (prüft vor jedem Push zusätzlich die ganze History):
  cp werkzeuge/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
"""
import argparse, fnmatch, re, subprocess, sys
from pathlib import Path


def zeilen_laden(datei):
    return [z.rstrip("\n") for z in Path(datei).read_text(encoding="utf-8").splitlines()
            if z.strip() and not z.lstrip().startswith("#")]


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def text(name, roh):
    try:
        t = roh.decode("utf-8")
    except UnicodeDecodeError:
        return None                                     # Binärdatei (Bild o. Ä.): nicht textuell prüfbar
    if name.endswith(".ics"):
        t = t.replace("\r\n ", "").replace("\r\n\t", "")
    if name == "<history>":                             # gefaltete ICS-Zeilen im Diff: "+…\r\n+ …"
        t = re.sub(r"\r?\n\+ ", "", t)
    return t


def pruefen(quellen, muster, ausnahmen):
    treffer = []
    for name, inhalt in quellen:
        if inhalt is None:
            continue
        for nr, z in enumerate(inhalt.splitlines(), 1):
            for m in muster:
                if not re.search(m, z, re.I):
                    continue
                if any(fnmatch.fnmatch(name, g) and m == am and re.search(rz, z) for g, am, rz in ausnahmen):
                    continue
                treffer.append(f"{name}:{nr}: [{m}] {z.strip()[:160]}")
    return treffer


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("sperrliste")
    ap.add_argument("--ausnahmen")
    ap.add_argument("--index", action="store_true", help="Dateien im Index prüfen (pre-commit)")
    ap.add_argument("--historie", action="store_true", help="zusätzlich die gesamte git-History prüfen")
    a = ap.parse_args()
    muster = zeilen_laden(a.sperrliste)
    for m in muster:
        re.compile(m)
    ausnahmen = []
    if a.ausnahmen:
        for z in zeilen_laden(a.ausnahmen):
            teile = z.split("\t")
            if len(teile) != 3:
                sys.exit(f"Ausnahme braucht 3 Felder (Tab-getrennt): {z}")
            ausnahmen.append(tuple(teile))

    if a.index:
        namen = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode().split("\0")
        quellen = [(n, text(n, git("show", f":{n}"))) for n in namen if n]
    else:
        namen = git("ls-files", "--cached", "--others", "--exclude-standard", "-z").decode().split("\0")
        quellen = [(n, text(n, Path(n).read_bytes())) for n in namen if n and Path(n).is_file()]
    if a.historie and git("rev-parse", "--verify", "-q", "HEAD").strip():
        roh = git("log", "--all", "-p", "--format=commit %H%nAutor: %an <%ae>%nCommitter: %cn <%ce>%n%B")
        quellen.append(("<history>", text("<history>", roh.decode("utf-8", "replace").encode("utf-8"))))
    treffer = pruefen(quellen, muster, ausnahmen)
    geprueft = sum(1 for _, t in quellen if t is not None)
    for t in treffer:
        print(t)
    print(f"{geprueft} Quellen geprüft, {len(muster)} Muster, {len(treffer)} ungeklärte Treffer"
          + (" (inkl. History)" if a.historie else ""))
    sys.exit(1 if treffer else 0)


if __name__ == "__main__":
    main()
