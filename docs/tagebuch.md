# Trainingstagebuch

Je Woche eine CSV-Datei `trainingstagebuch_<Jahr>-KW<nn>_phase<N>-woche<n>.csv` im Tagebuch-Ordner, gedacht zum
Ausfüllen in einer Tabellenkalkulation (Numbers, Excel, LibreOffice).
Format: UTF-8 mit BOM, Trennzeichen `;`, Zeilenende LF, Dezimalkomma in den Werten.

| Spalte | Inhalt |
| --- | --- |
| Datum, Tag | `07.01.2030`, `Montag` |
| Bereich | `Training`, `Test`, `Maße`, `Tagescheck`, `Wochencheck`, `Automatisch`, `Woche automatisch` |
| Feld | z. B. `Kraft Oberkörper A`, `Schlaf`, `Ruhepuls (Garmin)` |
| Soll | Vorgabe |
| Ist | dein Eintrag bzw. der automatische Wert |
| Skala / Einheit | z. B. `ja / teilweise / nein`, `1-5`, `kg` |
| Notiz | frei; automatische Regel-Hinweise |

Ordnung je Tag: zuerst alles von Hand (Training, Test, Maße, Tagescheck, sonntags Wochencheck), darunter die
automatischen Werte. Ein Filter auf „Tagescheck“ oder „Wochencheck“ zeigt also nur Handfelder.

## tagebuch.py

```sh
python3 tagebuch.py --phase 1 1 2 3 4
```

Liest `p<Phase>_w<Woche>.json` aus dem Datenordner (oder `--plaene`) und legt die Datei an. Für einen Kurzplan
`--phase K1`: liest `k1_w<Woche>.json` und schreibt `…_k1-woche<n>.csv`; `phasen` → `"K1"` ist dann optional.
Laufen in einer Kalenderwoche ein P- und ein K-Tagebuch, trägt `garmin_tageswerte.py` die Nachtwerte in beide ein. Eine vorhandene Datei
überschreibt es nie. Workouts ohne `date` kommen nicht ins Tagebuch. Was hineinkommt, steht in **`tagebuch.json`**
im Datenordner (Vorlage: [beispiel/tagebuch.json](../beispiel/tagebuch.json)). Mit eigenen Einstellungen ist die
Datei Pflicht, auch für `garmin_tageswerte.py`; nur im Beispielmodus wird die Vorlage genommen.
Für jede Phase braucht es einen Block unter `phasen` (sonst „keine Einträge für Phase N“).

**Pflicht** sind `tagescheck`, `automatisch` (alle 6 Rollen), `garmin_wochencheck` (alle 8 Rollen),
`wochencheck_reihenfolge` und `phasen`. Der Rest ist optional.

| Schlüssel | Inhalt |
| --- | --- |
| `tagescheck` | Handfelder jeden Tag: `[Feld, Skala]` |
| `schlaf_feld` | welches Tagescheck-Feld die Schlafnote 1–5 ist (für die Schlaf-Regel) |
| `automatisch` | Namen der automatischen Tageszeilen je Rolle: `gewicht`, `koerper`, `ruhepuls`, `hrv`, `schlaf`, `weitere` |
| `garmin_wochencheck` | automatische Wochenzeilen je Rolle (`kfa`, `fett`, `muskel`, `ruhepuls`, `hrv`, `schlaf`, `intensitaet`, `chart`): `[Feld, Soll, Einheit]`, `{kfa_ziel}` wird ersetzt |
| `kfa_ziel` | Körperfett-Ziel in % oder `null` |
| `basislinie` | `bis` (Datum oder `null`), `notiz`, `chart`: bis zu diesem Tag werden Ruhepuls und HRV nur gesammelt, nicht bewertet (z. B. nach einer Umstellung) |
| `regeln` | Schwellen: `gewicht_minus`, `ruhepuls_plus`, `hrv_naechte`, `schlaf_naechte`, `schlaf_hand_max`, `schlaf_score_minus` |
| `quellen` | optional je Regel ein Verweis, der in Klammern hinter dem Hinweis steht (z. B. auf dein Konzept) |
| `wochencheck_reihenfolge` | Reihenfolge der Wochencheck-Handfelder (Präfixe) |
| `freitext_ab` | ab diesem Feld (Präfix) gelten die Wochencheck-Felder als Freitext; Unbekanntes kommt davor (Standard „Was lief gut“) |
| `kraft_praefixe` | Workout-Namen mit diesem Anfang heißen im Tagebuch „Kraft …“ |
| `masse` | Körpermaße: `felder` (Liste), `soll`, `einheit`, optional `foto` als `[Feld, Soll, Einheit]`; sonntags in den Wochen aus `masse_wochen` |
| `ruhetag` | `[Feld, Soll]`: Zeile am Sonntag |
| `training_soll` | Liste `{"enthaelt", "soll"}`: Soll-Text, wenn der Workout-Name den Text enthält. Optional `soll_wochentag` (`{"0": …}` = Montag … `"6"` = Sonntag) und `soll_nicht_in_garmin` |
| `training_soll_standard` | Rückfall: `sonst`, `nicht_in_garmin`, `nicht_in_garmin_yoga` |
| `phasen` → `"1"`, `"2"` … | je Phase: `masse_wochen` (Liste von Wochen), `tageszeilen`, `workout_zeilen`, `wochencheck` (siehe unten) |

Je Phase:
- `tageszeilen`: feste Zeilen `{"woche", "tag" (0 = Mo … 6 = So), "bereich", "feld", "soll", "einheit"}`.
- `workout_zeilen`: `{"woche"?, "muster": {"Namensteil": [[Feld, Soll, Einheit], …]}}`: an jedem Tag mit einem Workout,
  dessen Name den Teil enthält, kommen diese Zeilen in den Bereich Test (z. B. Referenz- und Testwerte). Ohne
  `woche` in jeder Woche.

`wochencheck`-Einträge: `{"feld", "soll", "einheit"}`. Dazu optional:
- `soll_woche`: Sondertext für eine Woche, z. B. `{"6": "4, leichter (Deload)"}`.
- `stufen`: Soll nach Datum (Sonntag der Woche), z. B. `[{"ab": null, "soll": "A"}, {"ab": "2030-02-03", "soll": "B"}]`.
- `{"garmin_wochencheck": true}` setzt an dieser Stelle die automatischen Wochenzeilen ein.

Zeilen „TEST …“ (Bereich Test) liest `ics_zu_wochen.py` als Testwerte für die nächste Phase (Zuordnung in
`uebungen.json` → `testwerte`).

## Automatische Werte (garmin_tageswerte.py)

Werte landen nur in Tagebüchern, die es schon gibt: erst `tagebuch.py`, dann `garmin_tageswerte.py`. Fehlende
automatische Zeilen legt das Skript in vorhandenen Tagebüchern selbst an.

Holt für die letzten 7 Tage (oder ab `--von`):
- Ruhepuls, Nacht-HRV mit Band und Status,
- Schlaf (Dauer, Score),
- erste Wägung des Tages (Gewicht, Körperfett, Fett-/Muskelmasse, Wasser, Knochen, BMI),
- Stress, Intensitätsminuten, Trainingslast/ACWR, Trainingszustand, SpO2, Atmung, VO2max, Fitnessalter.

Geschrieben wird an drei Stellen:
- `garmin_taeglich.tsv` im Tagebuch-Ordner (Tab, Dezimalpunkt, für eigene Auswertungen),
- die Ist-Spalte der Bereiche „Automatisch“ (je Tag) und „Woche automatisch“ (sonntags: Wochenmittel, Veränderung
  zur Vorwoche, Regel-Hinweise),
- `Charts/garmin_<Jahr>-KW<nn>.png`: die letzten 4 Wochen, Punkte = Tageswert, Linie = 7-Tage-Mittel.

Regel-Hinweise in der Notiz (Schwellen aus `regeln`):

- Gewicht fällt mehr als `gewicht_minus` kg pro Woche: zuerst das Essen korrigieren.
- Ruhepuls-Wochenmittel `ruhepuls_plus` über dem Mittel der 4 Wochen davor.
- HRV `hrv_naechte` Nächte in Folge unter dem Band.
- Schlaf `schlaf_naechte` Nächte in Folge schlechter (Tagebuchnote ≤ `schlaf_hand_max` oder Garmin-Score
  `schlaf_score_minus` unter seinem 4-Wochen-Median).

**Sicher schreiben:**
- Ein Feld wird nur gefüllt, wenn es leer ist oder noch den Wert enthält, den das Skript zuletzt geschrieben hat.
  Handeinträge und Korrekturen bleiben stehen.
- Den Text der automatischen Zeilen nicht umformatieren: Das Skript erkennt seine eigenen Werte am Text.
- Eine Datei, die in den letzten 10 Minuten geändert wurde, lässt es aus, der nächste Lauf holt nach.
- Ein unerwarteter Kopf oder ein anderes Trennzeichen ergibt einen Fehler, die Datei bleibt unberührt.
- Geschrieben wird über eine Temp-Datei und `os.replace`.
