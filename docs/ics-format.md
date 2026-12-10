# ICS-Format und Konverter (`ics_zu_wochen.py`)

`ics_zu_wochen.py` macht aus der ICS-Datei einer Phase die Plan-Dateien `pN_w1.json`, `pN_w2.json` … (Format:
[plan-format.md](plan-format.md)). Die ICS ist die Quelle: Sie steht in deinem Kalender (z. B. Apple Kalender), du
liest dort den Text, und der Konverter baut daraus die Workouts für die Uhr.

Der Konverter versteht eine **bestimmte Schreibweise**, keinen beliebigen Freitext, und ist auf einen bestimmten
Plan-Aufbau zugeschnitten (was fest ist und was sich abschalten lässt: [grenzen.md](grenzen.md)). Was er nicht kennt,
meldet er mit Datum, Termin und Zeile. Er rät nicht, das Workout fehlt dann, und das Skript endet mit Fehlercode 2.
Wer neu anfängt, nimmt besser den Assistenten bzw. einen Kurzplan ([kurzplan.md](kurzplan.md)) oder schreibt
Plan-Dateien von Hand ([erster-plan.md](erster-plan.md)). Die
Schreibweise zeigen [beispiel/phase1_beispiel.ics](../beispiel/phase1_beispiel.ics) und `phase2_beispiel.ics` am besten.

```sh
python3 ics_zu_wochen.py phase1_meinplan.ics                     # Datei im Kalender-Ordner (einstellungen.json)
python3 ics_zu_wochen.py phase1_meinplan.ics --start 2030-01-14  # ganze Phase auf einen anderen Montag
python3 ics_zu_wochen.py … --ziel /tmp/p1                         # anderswohin schreiben
python3 ics_zu_wochen.py … --ueberschreiben                       # vorhandene pN_w*.json ersetzen (sonst Meldung, Fehlercode 2)
python3 ics_zu_wochen.py … --ohne-testwerte                       # Annahmen der ICS statt testwerte.json
python3 ics_zu_wochen.py … --testwerte DATEI --uebungen DATEI --tagebuch-ordner ORDNER   # zum Ausprobieren
python3 wochen_vergleich.py ORDNER_A ORDNER_B p1 [--nur-struktur]   # zwei Erzeugungen vergleichen
```

## Termine

- **Titel (SUMMARY):** `P<Phase> W<Woche> <Name> | <Zusätze> | <Dauer>`, z. B. `P1 W2 Oberkörper A | RIR 2-3 | 65 min`.
  Eine Datei enthält genau eine Phase.
- **INFO-Termin:** `P<Phase> INFO …` enthält Regeln für die Phase, z. B. „Zusatzlast beim Klimmzug erst ab Test ≥ 14“
  oder „NUR wenn Schmerz 8 Wochen ≤ 1/10 und Klimmzüge ≥ 12“. Eine Regel gilt weiter, bis eine spätere Phase sie ändert.
- **Termin-Art:** `uebungen.json` → `"termine"` ordnet Namen per Regex einer Kategorie zu (Tabelle unten).
  Unbekannte Namen ergeben die Meldung „Termin-Art unbekannt“.
- **Nicht in Garmin:** INFO, Ruhetag, Wochencheck, Maße + Fotos (stehen im Tagebuch).

## Beschreibung eines Krafttermins

```
Aufwärmen ca. 15 min:
- Springseil locker 2 min, Schattenboxen 30 s
- 2 ansteigende Sätze der ersten Übung: …

Hauptteil:
A) Klimmzug an Ringen oder im Neutralgriff – 5 Sätze: 4-4-4-4-4 (Basis = halbe Maximalzahl aus dem letzten Test, hier angenommen 8) | RIR 3 | Pause 2 min
   Tempo kontrolliert, voller Bewegungsumfang
B) Ring-Dip – 4 × 3 | RIR 2 | Pause 2–3 min
C) Bulgarian Split Squat – 4 × 8–12 je Seite mit 2 × 10 kg | RIR 1–2 | Pause 2 min
F) Reha-Block (ca. 8 min):
- Handgelenkbeugung, Unterarm aufgelegt, 5 kg: 3 × 15, je 3 s hoch / 3 s runter

Garmin: Klimmzug · Ring-Dips · …
```

- **Abschnitte** beginnen mit einer Kopfzeile: `Aufwärmen …:`, `Hauptteil:`, `ATHLETIK-BLOCK …:`, `Block N min:`,
  `Tests …:`, `TESTS (…):`, `Regeln:`, `STANDORTBESTIMMUNG vor dem Hauptteil:`, `Danach N min Armbalancen …:` und
  `<Beschwerde-Block> (ca. N min):`.
- **Übungszeilen:** `A) …`, `1) …` oder `- …`, danach `Name – Dosierung | Zusatz | Pause …`. Eingerückte Folgezeilen
  (3 Leerzeichen) kommen in die Notiz.
- **Dosierung:** `4 × 8–12`, `6 × 10 s`, `3 × 1 min`, `5 Sätze: 5-4-4-4-4` (Pyramide), `3 kurze Sätze à 8–10 s`,
  `3 Versuche`, `1 Versuch auf Zeit`, `je Seite`. Spannen: unterer Wert, Spanne in die Notiz.
- **Pausen:** `Pause 90 s`, `Pause 2 min`, `Pause 2–3 min` (= Mitte).
- **Gewichte:** `mit 2 × 10 kg`, `mit 12–16 kg`, `mit Weste`, `mit Weste +2,5 kg`, `mit Weste N Blöcke (≈ X kg)`,
  `mit Weste voll (N Blöcke) + 2 × 10 kg Hanteln` (volle Weste = `weste_voll_kg` in `uebungen.json`, Standard 20).
  Der Name bleibt ohne Gewicht, das Gewicht steht vorn in der Notiz und als `kg` im Gewichtsfeld.
- **Deload:** `DELOAD: … nur halbe Versuchszahl`, `Gewicht wie letzte Woche` (übernimmt die Vorwoche).
- **Ignoriert:** Zeilen `Garmin: …` (Lesehilfe im Kalender) und `BEISPIEL …`. Enthält eine ICS `BEISPIEL`-Zeilen,
  bekommen die erzeugten Plan-Dateien einen `_hinweis`, und `garmin_upload.py` warnt beim Hochladen.

Andere Termin-Arten haben eigene Schreibweisen: Handstand (`Aufwärmen 3 min: …`, `Block 10 min:`), Yoga
(`Down Dog: Hatha 30–45 min`) und Ausdauer (`Einfahren 10 min`, `4 × 4 min hart (etwa 160–180 Schläge)`,
`Puls 110–125`, `30 min bei festem Puls 118–123`). Beispiele dazu stehen in den Beispiel-ICS.

## uebungen.json

Alles, was die ICS nicht weiß, und zwar **ohne Wochenwerte**:

| Schlüssel | Inhalt |
| --- | --- |
| `uebungen` | je Übung: `ics` (Namensanfang in der ICS, der längste Treffer gewinnt), optional `abschnitt` (nur dort gültig), `name` (Kurzname auf der Uhr), `garmin` (Katalogschlüssel), `sides`, `rest` (Standardpause), `art: "lap"` (Stoppuhr), `note`/`note_vorn`, `vor_hauptteil`, `immer_seiten` |
| `termine` | Termin-Arten (siehe oben) |
| `aufwaermen_ics` | Zeilen des Aufwärm-Abschnitts, die `aufwaermen.json` abdeckt |
| `regel_workouts` | Text und Inhalt der Workouts, die der Konverter selbst anlegt: Beschwerde-Block, Yin Cool Down, Aufwärmen (optional) |
| `beschwerde` | `wort`, `block`, `tagebuch_feld`, `tageszustand` (siehe unten) |
| `cooldown_anzeige` | Text in „Danach: …, dann <hier>.“ |
| `ausdauer` | Puls-Standardwerte (`puls.locker`, `puls.hart`), Referenz-Test, Texte je Wochentag (`Mi`, `Sa` …: `sport`, `vorn`, `hinten`) |
| `tageszustand` | Übersetzung von Tageszustand-Bedingungen in die Notiz |
| `testwerte` | Tagebuch-Feld „TEST …“ → Rechenschlüssel (z. B. `klimmzug_max`) |
| `seitenpause`, `cardio` | Seitenpause; `cardio.einfahren`/`cardio.ausfahren`: Texte für Ein-/Ausfahren |
| `weste_voll_kg` | Gewicht der vollen Gewichtsweste für „Weste voll …“ (Standard 20) |

Pflicht sind `uebungen`, `termine`, `aufwaermen_ics`, `regel_workouts` (mit dem Beschwerde-Block, falls die ICS einen
enthält), `ausdauer` (bei Ausdauer-Terminen), `testwerte`, `seitenpause`, `cardio`. Fehlt ein Pflichtschlüssel,
bricht der Konverter mit einem Python-Fehler ab; am einfachsten von `beispiel/uebungen.json` ausgehen.

### `termine`: Termin-Arten

Je Eintrag `muster` (Regex auf den Namen ohne `P<n> W<n>`), `kategorie`, optional `sport`, `in_garmin: false` und
`bloecke`. Der erste passende Eintrag gilt.

| `kategorie` | Wirkung |
| --- | --- |
| `nicht_in_garmin` | kein Workout (INFO, Ruhetag, Wochencheck …) |
| `kraft` | Krafttraining mit Abschnitten (Aufwärmen, Hauptteil …); zählt als Krafttag (Yin Cool Down, Beschwerde-Block) |
| `handstand` | Skill-Training mit Countdown-Aufwärmen und Blöcken |
| `yoga`, `yin`, `gehen` | einfache Termine; mit `bloecke: "yoga"` bzw. `"cardio"` aus Zeilen wie `Down Dog: Hatha 30–45 min` |
| `ausdauer` | Cardio/Rad mit Puls-Zielen, Texte aus `ausdauer` |
| `beschwerde` | eigener Termin des Beschwerde-Blocks (wird mit dem Block aus dem Training zusammengeführt) |

Die Kategorie bestimmt auch die Reihenfolge am Tag (siehe unten).

### `uebungen`: Felder je Übung

| Feld | Bedeutung |
| --- | --- |
| `ics` | Liste von Namensanfängen in der ICS; der längste Treffer gewinnt |
| `name` | Kurzname auf der Uhr |
| `garmin` | Katalogschlüssel. **Ohne Schlüssel** wird der Schritt reiner Text (keine Muskelgruppen), ohne Warnung |
| `sport` | `yoga` = Schlüssel gegen `Yoga.json` prüfen (sonst `Exercises.json`) |
| `abschnitt` | Liste der Abschnitte, in denen der Eintrag gilt (sonst überall): `aufwaermen`, `haupt`, `athletik`, `block`, `test`, `funktionstest`, `standort`, `armbalancen`, `beschwerde`, `leiter`, `springseil`, `cardio`, `cardio_termin`, `yoga`, `danach`, `frei` |
| `sets` | Satzzahl, wenn die ICS keine nennt |
| `rest` | Standardpause in s, wenn die ICS keine nennt |
| `art: "lap"` | Stoppuhr-Schritt (Runden-Taste) statt Wiederholungen |
| `versuche: "reps"` | „N Versuche“ als Wiederholungen statt als Stoppuhr-Versuche |
| `sides`, `side_rest`, `immer_seiten` | Seiten je Satz; `immer_seiten` auch ohne „je Seite“ in der ICS |
| `note`, `note_vorn` | feste Notiz hinten bzw. vorn |
| `vor_hauptteil` | Block kommt vor die Aufwärmsätze (z. B. Athletik) |
| `rampe` | Aufwärmsätze, wenn dies die erste Hauptübung ist (Format wie im Plan) |
| `klammer_in_name`, `klammer_in_note` | Klammertext der ICS-Zeile an den Namen bzw. in die Notiz |
| `puls` | bei Ausdauer: Puls aus der Zeile in die Notiz |

### `regel_workouts` und `ausdauer`

- `regel_workouts["Yin Cool Down"]`: Workout-Inhalt im Plan-Format (`sport`, `description`, `blocks`, optional
  `in_garmin`). **Optional:** Fehlt der Eintrag, gibt es kein Cool-down-Workout und Kraft-Workouts behalten ihren
  Cool-down-Schritt.
- `regel_workouts["<Beschwerde-Block>"]`: `description` und `cooldown` des eigenen Beschwerde-Workouts.
- `regel_workouts["Aufwärmen"]`: `description` des eigenen Aufwärm-Workouts. **Optional:** Mit dem Eintrag bekommt
  jeder Krafttag vorher ein Workout „P1 W1 Aufwärmen Oberkörper“ bzw. „… Unterkörper“ (Inhalt aus `aufwaermen.json`),
  das Kraft-Workout behält nur die Aufwärmsätze und Blöcke mit `"im_training": true`. Ohne Eintrag bleibt das
  Aufwärmen im Kraft-Workout.
- `ausdauer.puls.locker`/`ausdauer.puls.hart`: Standard-Pulsbereiche `"110–125"`, wenn die ICS keine nennt.
- `ausdauer.referenz_einfahren` (s) und `ausdauer.referenz_note`: Einfahren und Notiz für Referenz-Tests.
- `ausdauer.<Wochentag>` (`Mo` … `So`): `sport` (z. B. `rad_indoor`), `vorn`/`hinten` = Text vor bzw. hinter der
  Beschreibung.

Neue Übung: Garmin-Schlüssel mit `python3 garmin_upload.py --suche BEGRIFF` finden, Eintrag ergänzen, neu erzeugen.

## Regeln, die der Konverter umsetzt

- **Beschwerde-Block:** Ein Block für eine Beschwerde (z. B. Reha für eine Sehne) wird aus dem Training gelöst und
  ein eigenes Workout „P1 W1 Reha-Block“. Gleicher Inhalt an mehreren Tagen ist ein Workout mit mehreren Daten,
  anderer Inhalt ein eigenes mit Wochentag im Namen. Die Wörter stehen in `uebungen.json` → `beschwerde`:
  - `block`: Name des Blocks und des eigenen Termins (z. B. „Reha-Block“),
  - `wort`: wie die Beschwerde in Bedingungen heißt („UND der Schmerz ≤ 2/10 ist“),
  - `tagebuch_feld`: Tagebuch-Zeile mit dem Morgenwert 0–10,
  - `tageszustand`: Text vorn in der Notiz, wenn ein Block nur bei geringer Beschwerde läuft.
- **Yin Cool Down** nach jedem Krafttag. Kraft-Workouts haben keinen eigenen Cool-down-Schritt, die Beschreibung
  nennt, was danach kommt.
- **Reihenfolge am Tag:** Handstand, Gehen, Yoga, Aufwärmen (falls eigenes Workout), Kraft, Beschwerde-Block, Yin Cool Down,
  Ausdauer, Yin (optional).
- **Gleiche Workouts über Wochen:** Gleicher Inhalt in mehreren Wochen ergibt ein gemeinsames Workout
  („P1 Skill Handstand (W3–W5)“). Das spart Speicherplätze auf der Uhr.
- **Zwei Termine gleichen Namens mit anderem Inhalt:** Der zweite bekommt den Wochentag angehängt (Hinweis).

## Testwerte und Bedingungen

Ab Phase 2 liest der Konverter die Zeilen „TEST …“ aus dem Tagebuch der letzten Testwoche der Vorphase
(`trainingstagebuch_*_phase<N-1>-woche*.csv`), fragt jeden Wert ab und speichert ihn in `testwerte.json` im
Datenordner:

```json
{"2": {"TEST Klimmzug Maximum": 14, "TEST L-Sit Maximum": 18}}
```

Schlüssel ist die Phase, darin die Tagebuch-Felder. `uebungen.json` → `testwerte` übersetzt sie in Rechenschlüssel.
**Ausgewertet** werden nur `klimmzug_max`, `lsit_max` und die Beschwerde (Höchstwert aus den Tagebüchern), alle
anderen nur gespeichert. Antworten auf Rückfragen wie „3 × 10 erreicht?“ landen ebenfalls dort.

**Grundsatz:** Testwerte und Phasenstand entscheidet der Konverter beim Erzeugen. Änderungen zeigt er an und
schreibt sie erst nach Rückfrage. Den Tageszustand („Schmerz heute“) entscheidet er nie: Der Block bleibt, die
Bedingung steht vorn in der Notiz.

| ICS-Text | Wirkung |
| --- | --- |
| `5 Sätze: 5-4-4-4-4 (… hier angenommen 8)` | Pyramide verschoben: neu = ICS + (halbe Maximalzahl − 8/2) |
| `X, wenn der letzte Test ≥ N ergab – sonst Y` | Test entscheidet zwischen X und Y |
| `NUR wenn der letzte Test ≥ N … ergab UND der <wort> ≤ E/10 ist` | Test entscheidet, ob der Termin bleibt; Tageszustand in die Notiz |
| `Falls die …-Leitern laufen: nur K Sätze` | folgt aus dem bedingten Termin |
| `NUR WENN FREIGEGEBEN – X` | Regel aus dem INFO-Termin („NUR wenn <wort> 8 Wochen ≤ 1/10 und Klimmzüge ≥ 12“): Klimmzüge aus Test/Annahme, Höchstwert der Beschwerde aus den Tagebüchern; ohne Werte keine Freigabe |
| `Optional: X`, `Ab <Stand>: X` | Block „X (optional)“, Bedingung vorn in der Notiz |
| `X, ab 3 × 10: Y – a bzw. b` | fragt einmal je Phase, ob 3 × 10 erreicht ist (Antwort in `testwerte.json`) |
| INFO: `Zusatzlast beim Klimmzug erst ab Test ≥ N` | sonst gleicher Klimmzug ohne Zusatzlast |

Ohne Terminal (z. B. in Tests) fragt der Konverter nicht, sondern nimmt den Vorschlag bzw. „nein“. Wird die
Rückfrage „So schreiben?“ mit nein beantwortet, endet er mit Fehlercode 1 und schreibt nichts.
