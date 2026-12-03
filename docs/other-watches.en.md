# Other watches

*[Deutsche Version](weitere-uhren.md)*

The plan JSON ([plan-format.en.md](plan-format.en.md)) is the shared interface. `garmin_upload.py` is just **one**
uploader for it. An uploader for Coros, Polar, Suunto, Wear OS, Apple Watch or any other platform reads the same
files; plan, converter and diary stay the same. Contributions are very welcome ([CONTRIBUTING.md](../CONTRIBUTING.md)).

## What an uploader should do

1. **One file:** `<platform>_upload.py`, with the same options as `garmin_upload.py` where they make sense:
   `PLAN.json`, `--trocken` (dry run), `--planen` (schedule), `--nur TEXT` (only workouts containing TEXT),
   `--loeschen` (delete), `--beispiel` (allow account access in example mode).
2. **Paths via `pfade.py`** (data folder, example mode, `pfade.heute()` = "today", overridable for tests). In example
   mode, never write to an account without `--beispiel`: call `pfade.garmin_erlaubt(flag)` before logging in.
3. **Own log** in the data folder (like `erstellt.json`): IDs, calendar entries, content hash. That way uploading
   again updates instead of creating duplicates.
4. **`--trocken` works offline, without login**, prints a readable summary and writes the generated platform JSON
   for inspection.
5. **Tests** in `tests/` using `beispiel/plan_beispiel.json`, offline.
6. **Missing platform features** are mapped sensibly and reported in the output, e.g. a heart-rate target as text in
   the note, a stopwatch step as an open-ended step.

Sketch:

```python
import argparse, json
from pathlib import Path
import pfade

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan"); ap.add_argument("--trocken", action="store_true")
    ap.add_argument("--planen", action="store_true"); ap.add_argument("--beispiel", action="store_true")
    a = ap.parse_args()
    pfade.hinweis()                                  # prints the example-mode notice if applicable
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    payloads = [build_steps(w) for w in plan["workouts"] if w.get("in_garmin") is not False]
    if a.trocken:                                    # next to the plan file; in example mode into the temp folder
        ziel = pfade.SCHREIBEN or Path(a.plan).parent
        ziel.mkdir(parents=True, exist_ok=True)
        (ziel / (Path(a.plan).stem + ".myplatform.json")).write_text(json.dumps(payloads, indent=1))
        return
    pfade.garmin_erlaubt(a.beispiel)                 # refuses in example mode without --beispiel
    log = load_log(pfade.DATEN / "erstellt_myplatform.json")
    ...                                              # login, create/update, schedule within plan["zeitraum"]
```

## Step order of a workout

This is how `garmin_upload.py` builds the steps; another uploader should produce the same sequence:

1. **Warm-up:** `"warmup": "standard"` → blocks from `aufwaermen.json`: `oberkoerper` (upper body) if the workout name
   contains "Oberkörper", "TEST Zug" or "TEST Druck", otherwise `unterkoerper` (lower body); or forced with
   `"oberkoerper"`/`"unterkoerper"`. A warm-up block with `entfaellt_wenn` ("dropped if") is left out when a block of
   the workout has that text in its name. `{"text", "time", "puls"?}` = one countdown step; plain text = one step
   until the lap button.
2. **Blocks with `vor_hauptteil: true`** ("before main part"), in order.
3. **Ramp** (standard warm-up only, `rampe` ≠ `false`): warm-up sets of the first main exercise, 60 s rest between
   them, before set 1 the block's rest (max. 120 s, full rest for `lap`). Defaults: see `rampe` in
   [plan-format.en.md](plan-format.en.md).
4. **Main part:** remaining blocks. Per block, `sets` repetitions of: one working step per entry in `sides` (with
   `side_rest` or the file's `seitenpause` in between), then `rest`. `reps` as a list = one step per set (pyramid).
5. **Cool-down:** `cooldown` as a step until the lap button.

`zeitraum` ("period") limits which calendar entries an upload may touch. `in_garmin: false` means: not on the
watch, remove existing calendar entries in the period.

## Fields and mapping

| Plan JSON | Meaning | Required | Note for uploaders |
| --- | --- | --- | --- |
| `zeitraum` | `[from, to]` period | no | only change calendar entries inside; default: first to last date |
| `seitenpause` | rest between sides (s) | no | default for all blocks with `sides` |
| `workouts[].name` | name | yes | unique across all files |
| `workouts[].date` | date or list | no | without a date: library only |
| `workouts[].sport` | `kraft` strength, `yoga`, `cardio`, `rad_indoor` cycling | no (`kraft`) | |
| `workouts[].description` | text | no | truncate to platform limit |
| `workouts[].warmup` | `"standard"`, `"oberkoerper"`, `"unterkoerper"`, `{"text","time","puls"}`, text | no | see step order |
| `workouts[].rampe` | list, `{"hold": [...]}`, `false` | no | see step order |
| `workouts[].cooldown` | text | no | step until lap button |
| `workouts[].in_garmin` | `false` = not on the watch | no | treat the same on every platform |
| `workouts[].blocks[]` | exercises | yes | keep order |
| `blocks[].sets` | sets | in practice yes | repeat group |
| `blocks[].reps` \| `hold` \| `lap` | reps / seconds / stopwatch | exactly one | `reps` list = pyramid |
| `blocks[].rest` | rest (s) | no | "recovery" for cycling |
| `blocks[].sides`, `side_rest` | sides, rest between | no | one step per side |
| `blocks[].vor_hauptteil` | before the ramp | no | |
| `blocks[].note` | note | no | |
| `blocks[].kg` | weight per working set | no | |
| `blocks[].puls` | `[low, high]` heart rate | no | else as text |
| `blocks[].garmin` | Garmin catalog key | no | needs a mapping per platform |

The exercise keys (`garmin`) are Garmin-specific. Another platform needs its own mapping, ideally as an extra field
in `uebungen.json` (e.g. `"coros": "…"`) that the converter copies into the block. Proposals are welcome.
