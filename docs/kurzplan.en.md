# Short plan and assistant

*[Deutsche Version](kurzplan.md)*

A **short plan** ("Kurzplan") is a training plan as a text file (`.plan.txt`): a header, one heading per workout,
one line per exercise. `kurzplan.py` turns it into plan files `k<N>_w<W>.json` (format:
[plan-format.en.md](plan-format.en.md)), with progression and deload across all weeks. The **assistant**
(`assistent.py --englisch`) asks for everything in the terminal and writes exactly this file.

```sh
python3 assistent.py --englisch                      # new plan, step by step, English prompts and file
python3 assistent.py --laden my.plan.txt             # add exercises to an existing plan
python3 kurzplan.py my.plan.txt --vorschau           # preview: values per week and muscle groups, writes nothing
python3 kurzplan.py my.plan.txt --trocken            # create k1_w1.json … and check offline (dry run)
python3 kurzplan.py my.plan.txt --planen             # also upload and schedule
```

## Example

```
Days: Mon,Wed,Fri | Weeks: 6 | Start: 2030-01-07 | Plan: 1
Deload: W4 -10%

## Strength A (Mon,Fri)
Warm-up: standard
Goblet squat [SQUAT/GOBLET_SQUAT] 3x10 @16kg P90 | +2.5kg/week until 24
Push-up [PUSH_UP/PUSH_UP] 3x8-12 rest 60 | +1 rep/week
Plank [PLANK/PLANK] 3x45s P30 | +5s/week
Dumbbell Bulgarian split squat 3x8 @2x10kg P90 each side "slow down" | +1kg/2 weeks

## Easy cardio (Wed) [cardio]
Easy 1x30min HR 110-125
```

## Header and deload

| Part | Meaning |
| --- | --- |
| `Days: Mon,Wed,Fri` | training days (`Mon Tue Wed Thu Fri Sat Sun`; German `Mo Di Mi Do Fr Sa So` also work) |
| `Weeks: 6` | number of weeks |
| `Start: 2030-01-07` | Monday of week 1 |
| `Plan: 1` | plan number: workouts are named `K1 W1 Strength A`, files `k1_w1.json` |
| `Side rest: 15s` | optional, rest between sides (default 15 s) |
| `Rounding: 2.5kg` | optional, weight step for rounding down in a deload (default 2.5 kg) |
| `Deload: W4 -10%` | week 4 uses the previous week's values minus 10 % |
| `Deload: W4,W8 sets -1` | one set less per exercise in these weeks |

Percentage deload:
- **Weight:** minus the percentage, rounded down to `Rounding`.
- **Reps:** rounded down, at least 1.
- **Hold:** rounded down to 5 s, at least 5 s.
- **Stopwatch:** unchanged.
- **Pyramid:** each step separately.

Deload applies to strength workouts only (cardio, cycling and yoga stay unchanged). Deload weeks do not count as
progression weeks: progression pauses and continues one step above the week before the deload.

## Workouts

`## Name (days) [sport]`. Days must appear in the header. If no workout lists days, each workout gets one header
day in order. Sport: `strength`/`kraft` (default), `yoga`, `cardio`, `cycling`/`rad_indoor`. Two workouts on the
same day are scheduled in file order.

Optional lines below the heading:
- `Description: text`
- `Warm-up: standard|upper|lower` (from `aufwaermen.json`), `10min easy spin HR 100-120` (countdown), or plain text
- `Ramp: 1-2` (warm-up sets of the first exercise: reps; `5s-10s` hold; `off`)
- `Cool-down: text`

## Exercise lines

```
Name [CAT/NAME] dose extras "note" | progression | progression
```

| Part | Examples | Effect |
| --- | --- | --- |
| Name | `Goblet squat` | name on the watch; used to look up the Garmin exercise |
| `[CAT/NAME]` | `[SQUAT/GOBLET_SQUAT]` | explicit Garmin key (wins) |
| Dose | `3x10`, `3x8-12`, `3x45s`, `2x1:30`, `1x30min`, `3xstopwatch`, `5-4-4-4-4` | sets × reps (range: lower value, range in the note), hold, stopwatch, pyramid |
| Weight | `@16kg`, `@2.5kg`, `@2x10kg`, `@vest` | `2x10kg` = two dumbbells (Garmin gets 20 kg, note "2 × 10 kg"); anything else is a note |
| Rest | `P90`, `P2min`, `rest 90` | rest after each set |
| Sides | `each side`, `Side rest 20s` | right and left per set; reps are per side |
| HR | `HR 110-125` | heart-rate target |
| `before` | | block goes before the warm-up sets |
| `"note"` | `"slow down"` | shown on the watch; may contain `|` and `@`; `\"` for a quote |

Extras go **after** the dose (`Squat @16kg 3x10` is an error). A name ending in a digit needs a colon before the
dose: `90/90 switch: 2x6`. Values must be at least 1, `until` must not be below the start value. `@16 kg` works too.
Comment lines start with `# `.

Progression: `+2.5kg/week` (per dumbbell with `@2x…`), `… until 30`, `+1 rep/week` (stops at the top of a range
like `8-12`), `+5s/week`, `+1 set/2 weeks`.

### Finding the Garmin exercise

The name is matched in this order:
1. `[CAT/NAME]`
2. exact name (case, umlauts and hyphens ignored) from Garmin's German/English exercise names or `uebungen.json`
3. a unique partial word
4. otherwise an "ambiguous" error with suggestions; no match at all gives a plain text step without muscle groups

`python3 kataloge_laden.py` downloads Garmin's names. Search with `python3 katalog.py squat`. `--eintragen` writes
the keys found into the file.

## Preview, namespace, diary

- **Preview:** `--vorschau` shows every exercise's values per week (`*` = deload) and working sets per muscle group,
  primary and secondary muscles separately.
- **Namespace:** short plans use `K<N> …`, ICS phases `P<N> …`.
  - `kurzplan.py` aborts before writing anything if files or Garmin workouts with the same names come from a
    **different** short-plan file. The origin is the file's full path, stored as `_quelle` / `quelle`. After moving
    or renaming your own file: `--uebernehmen` ("take over").
  - The same file needs `--ueberschreiben` (overwrite). `--wochen 1,2` creates only these weeks.
  - `garmin_upload.py --aufraeumen k1_w*[0-9].json --trocken` only removes workouts of the same short-plan file and
    only from the weeks whose files are given.
- **Diary:** `python3 tagebuch.py --phase K1 1 2`.
- **Assistant:** `pip install questionary` gives suggestions while typing; without it you get numbered lists.
  Script messages from `kurzplan.py` are German.
- **Language:** the first header keyword (`Days` or `Tage`) decides the language the file is written back in.
- **Normal form:** `--eintragen` and the assistant rewrite the file in a fixed form (days in week order, decimal
  point, `x` instead of `×`, extras in the order `@`, rest, side, side rest, HR, before, note). Comments are dropped.
