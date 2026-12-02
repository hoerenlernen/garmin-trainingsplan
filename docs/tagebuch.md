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

Liest `p<Phase>_w<Woche>.json` aus dem Datenordner (oder `--plaene`) und legt die Datei an. Eine vorhandene Datei
überschreibt es nie. Was hineinkommt, steht in **`tagebuch.json`** im Datenordner (Vorlage:
[beispiel/tagebuch.json](../beispiel/tagebuch.json)):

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
| `kraft_praefixe` | Workout-Namen mit diesem Anfang heißen im Tagebuch „Kraft …“ |
| `masse` | Körpermaße (`felder`, `soll`, `einheit`, `foto`) |
| `ruhetag` | Zeile am Sonntag |
| `training_soll`, `training_soll_standard` | Soll-Text der Trainingszeilen je Workout-Name |
| `phasen` → `"1"`, `"2"` … | je Phase: `masse_wochen`, `tageszeilen` (feste Zeilen in Woche/Tag), `workout_zeilen` (Zeilen am Tag bestimmter Workouts, z. B. Referenz- und Testwerte), `wochencheck` |

`wochencheck`-Einträge: `{"feld", "soll", "einheit"}`. Dazu optional:
- `soll_woche`: Sondertext für eine Woche, z. B. `{"6": "4, leichter (Deload)"}`.
- `stufen`: Soll nach Datum (Sonntag der Woche), z. B. `[{"ab": null, "soll": "A"}, {"ab": "2030-02-03", "soll": "B"}]`.
- `{"garmin_wochencheck": true}` setzt an dieser Stelle die automatischen Wochenzeilen ein.

Zeilen „TEST …“ (Bereich Test) liest `ics_zu_wochen.py` als Testwerte für die nächste Phase (Zuordnung in
`uebungen.json` → `testwerte`).

## Automatische Werte (garmin_tageswerte.py)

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
