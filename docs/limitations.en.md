# Limitations and quirks

*[Deutsche Version](grenzen.md)*

## Unofficial interface

Garmin offers no official API for private users to create workouts. The scripts use the open-source library
[garminconnect](https://github.com/cyberjunky/python-garminconnect), which talks to the Garmin Connect web interface.

- Garmin can change it at any time; login or upload then fail until the library catches up. The version is pinned in
  `requirements.txt`. If something breaks, try a newer `garminconnect` first.
- Too many requests in a short time can trigger a block (HTTP 429). The scripts only request what they need.
- Login uses your Garmin account. Tokens are stored locally in the token folder; the password is never stored.

## What the watch does

- **Calendar and "My Workouts" are separate.** The watch loads scheduled workouts for roughly the next 4 weeks into
  its own calendar area. "My Workouts" (saved workouts) has only about 24 slots on some models; the calendar does not
  use these slots.
- **Changed workouts** are only picked up through a **new calendar entry**; updating the workout in Connect is not
  enough. `garmin_upload.py --planen` reschedules for you.
- **Order within a day** = order of scheduling. The script schedules day by day in plan-file order.
- **Heart-rate targets do not control a smart trainer.** ERG mode needs power targets, which the plan format does not
  have yet.
- **No indoor-cycling workout sport:** Garmin only knows "cycling" for workouts; indoor/outdoor is chosen on the watch.
- **Rep counting** with bodyweight exercises is often inaccurate on the watch.
- **Text lengths:** description max. 1000 characters, step note 500 (the converter warns, Garmin truncates).
- **Muscle groups:** steps with a catalog key (`garmin`) carry Garmin's primary and secondary muscles, shown in
  Connect and (depending on the model) on the watch as a muscle map. Steps without a key are plain text.

## The ICS converter is built around one plan layout

`ics_zu_wochen.py` was written for one specific plan and implements its structure. If your plan is organised
differently, use the assistant / a short plan ([kurzplan.en.md](kurzplan.en.md)), write plan files by hand (see
[plan-format.en.md](plan-format.en.md)) or adapt `uebungen.json`.

| Assumption | How to change |
| --- | --- |
| Event title `P<phase> W<week> <name> \| … \| <duration>`, one phase per file | fixed |
| Description in sections with fixed (German) headings and doses like `4 × 8–12` | fixed, syntax in `docs/ics-format.md` (German) |
| After each strength day a separate "Yin Cool Down" workout; strength workouts lose their cool-down step | remove `"Yin Cool Down"` from `regel_workouts`: no extra workout, strength workouts keep their cool-down |
| A "complaint block" (e.g. rehab) is split off into its own workout | only if the ICS contains such blocks; words in `beschwerde` |
| Endurance sessions per weekday (`Mi`, `Sa`) with texts from `ausdauer` | edit `ausdauer` |
| Fixed order within a day: handstand, walking, yoga, warm-up, strength, complaint block, Yin cool-down, endurance, Yin | fixed |
| Warm-up inside the strength workout | add `"Aufwärmen"` to `regel_workouts`: separate warm-up workout before the strength workout |
| Test results: only `klimmzug_max` (pull-ups), `lsit_max` and the complaint value change the plan | other values are stored only |
| Upper/lower-body warm-up chosen from German words in the workout name | set `"warmup": "oberkoerper"`/`"unterkoerper"` in the plan file |

## What the scripts do not do

- They do not check whether a plan is sensible or safe for you.
- The converter only understands the documented ICS syntax, not free text.
- They never decide on today's condition (e.g. pain today). Such conditions are put at the front of the step note.
- Error notifications from the daily run exist only on macOS. Elsewhere errors are only in the log.
- `--aufraeumen` and `--loeschen` delete workouts in your Garmin account. Run `--aufraeumen` with `--trocken` first;
  `--loeschen` has no dry run and removes everything listed in `erstellt.json` at once.
