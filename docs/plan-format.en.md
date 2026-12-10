# Plan format (plan JSON)

*[Deutsche Version](plan-format.md)*

A plan file describes the workouts of one week (or any period). It is the **interface** between plan and watch:
- `ics_zu_wochen.py` produces it,
- `garmin_upload.py` uploads it to Garmin,
- `tagebuch.py` builds the diary from it.

An uploader for another platform reads the same files (see [weitere-uhren.md](weitere-uhren.md); the field table there
is bilingual). You can also write plan files by hand, or more comfortably with the assistant / as a short plan
([kurzplan.en.md](kurzplan.en.md)). Full example: [beispiel/plan_beispiel.json](../beispiel/plan_beispiel.json).

Field names and some values are German. They are explained below.

```json
{
 "_info": "free text",
 "zeitraum": ["2030-01-07", "2030-01-13"],
 "seitenpause": 15,
 "workouts": [
  {
   "name": "P1 W1 Oberkörper A",
   "sport": "kraft",
   "date": ["2030-01-07"],
   "description": "Text shown in the workout (max. 1000 characters)",
   "warmup": "standard",
   "blocks": [
    {"name": "Pull-up", "sets": 5, "reps": [5, 4, 4, 4, 4], "rest": 120,
     "note": "RIR 3", "garmin": "PULL_UP/NEUTRAL_GRIP_PULL_UP"},
    {"name": "Bulgarian Split Squat", "sets": 4, "reps": 8, "rest": 120, "sides": ["right", "left"],
     "kg": 20, "note": "2 × 10 kg · 8–12 per side", "garmin": "LUNGE/DUMBBELL_BULGARIAN_SPLIT_SQUAT"},
    {"name": "L-sit", "sets": 6, "hold": 10, "rest": 60, "garmin": "CORE/L_SIT"}
   ],
   "cooldown": "text for the cool-down step"
  },
  {
   "name": "P1 W1 Easy ride",
   "sport": "rad_indoor",
   "date": "2030-01-09",
   "warmup": {"text": "easy warm-up", "time": 600, "puls": [110, 125]},
   "blocks": [{"name": "easy", "sets": 1, "hold": 1500, "puls": [110, 125]}]
  }
 ]
}
```

## File

| Field | Meaning |
| --- | --- |
| `workouts` | list of workouts (required) |
| `zeitraum` ("period") | `[from, to]`. `garmin_upload.py --planen` only touches calendar entries inside this period. Default: first to last date in the file |
| `seitenpause` ("side rest") | seconds of rest between the sides of a block with `sides` (per block: `side_rest`) |
| `_info`, `_hinweis` | free text, ignored |
| `_quelle` ("source") | short-plan file the plan was generated from (overwrite protection, [kurzplan.en.md](kurzplan.en.md)) |

## Workout

| Field | Meaning |
| --- | --- |
| `name` | name in Garmin Connect (the script appends ` ·S` to recognise its own workouts). Must be unique across all plan files. The same name in several files means the same workout, so the content must match too |
| `sport` | `kraft` (strength, default), `yoga`, `cardio`, `rad_indoor` (Garmin sport "cycling"; indoor or outdoor is chosen on the watch when you start) |
| `date` | one date `"YYYY-MM-DD"` or a list. Without a date: library only (and not in the diary). Entries are created for every date, past ones included |
| `description` | description, max. 1000 characters (Garmin truncates) |
| `warmup` | `"standard"` = warm-up from `aufwaermen.json` (upper or lower body, chosen from the workout name). `"oberkoerper"`/`"unterkoerper"` forces one. `{"text", "time", "puls"?}` = countdown in seconds, with an optional heart-rate target. Plain text = step until the lap button |
| `rampe` ("ramp") | warm-up sets for the first main exercise (standard warm-up only): list of reps `[1, 2]`, `{"hold": [5, 10]}` in seconds, `false` = none. Default: upper body 1 and 2 reps (with `hold`: ⅓ and ⅔ of the hold time), lower body 1 light set (with `hold`: full time). 60 s rest between warm-up sets; before set 1 the block's rest, at most 120 s (full rest for `lap`) |
| `blocks` | exercises in order (required) |
| `cooldown` | text, step until the lap button |
| `in_garmin` | `false` = part of plan and diary, but not sent to Garmin (existing calendar entries in the period are removed) |

## Block

Exactly one of `reps`, `hold`, `lap`.

| Field | Meaning |
| --- | --- |
| `name` | name shown on the watch |
| `sets` | number of sets (in practice required). With 1, no repeat group |
| `reps` | repetitions. A list (`[5, 4, 4, 4, 4]`) is a pyramid, and `sets` must equal its length |
| `hold` | seconds (countdown) |
| `lap` | `true` = stopwatch until the lap button. The duration of every attempt is stored |
| `rest` | rest after each set in seconds. For `rad_indoor` it becomes "recovery" (keep pedalling easily) |
| `sides` | e.g. `["right", "left"]`: one step per side per set. Values are free text and only shown on the watch |
| `side_rest` | rest between sides, overrides `seitenpause` |
| `note` | shown on the watch after the name (step note, max. 500 characters) |
| `kg` | weight per working set (Garmin's weight field; not for warm-up sets) |
| `puls` ("pulse") | heart-rate target for the step, `[low, high]` in beats per minute, integers 40–220. Rest steps get no target |
| `vor_hauptteil` ("before main part") | `true` = block belongs before the main part (e.g. athletics). Warm-up sets come after it |
| `garmin` | catalog key `CATEGORY/NAME` (search with `garmin_upload.py --suche`). Through it the watch and Connect know the exercise and its muscle groups (primary and secondary, muscle map). Without it the step is text only, with no muscle groups and no exercise in the recorded activity (set list, per-exercise stats). Checked against `Exercises.json`, yoga workouts against `Yoga.json`; Mobility/Pilates keys are not accepted |

Ranges such as "8–12" go into `reps` as the lower value, with the range in `note`.

## aufwaermen.json (warm-up)

Blocks in the same format, under `oberkoerper` (upper body) and `unterkoerper` (lower body). `"warmup": "standard"`
picks `oberkoerper` if the workout name contains "Oberkörper", "TEST Zug" or "TEST Druck", otherwise `unterkoerper`.
A block with `"entfaellt_wenn": "text"` ("dropped if") is left out when the workout has a block whose name contains
that text. Order in the workout: warm-up → blocks with `vor_hauptteil` → warm-up sets → main part → cool-down.

**Warm-up as a separate workout:** a workout with `"nur_aufwaermen": true` ("warm-up only"), `"warmup": "oberkoerper"`/
`"unterkoerper"` and empty `blocks` consists of that warm-up only. The matching strength workout has
`"aufwaermen_extern": true` ("external warm-up") and keeps only blocks with `"im_training": true` ("in training") plus
the warm-up sets. `ics_zu_wochen.py` sets both when `uebungen.json` → `regel_workouts` contains "Aufwärmen".

## What `garmin_upload.py` makes of it

- Steps of type warm-up, interval, rest/recovery and cool-down, with repeat groups for sets.
- End condition: reps, time or lap button.
- Heart-rate target as Garmin target type "heart rate" with a custom range (no zone).
- Calendar entries are created day by day in file order. Garmin shows a day's entries in scheduling order.
- `erstellt.json` (in the data folder) stores ID, calendar entries and a content hash per workout, for short plans
  also the origin (`quelle`). Do not edit it by hand.
