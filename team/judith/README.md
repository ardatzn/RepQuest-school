# Workout Logging, History, and Streaks

**Student:** Judith Ilunga
**Folder:** `team/judith/`
**In the app:** **Today → Start workout**, or **Training → Start**

Log a workout set by set, keep a history of finished workouts and count the training streak.

## Files

| File | Purpose |
|---|---|
| `assignment.py` | Feature name, your name and the task. |
| `screen.py` | The screen, `WorkoutLogScreen`: exercises with their sets, rest timer and finish. |
| `draft.py` | The workout that is being logged, before it is finished. |
| `workout_logger.py` | Saving a finished workout, history and the streak. |
| `test_workout_logger.py` | The acceptance test. |
| `test_draft.py` | Tests of the unfinished workout. |
| `README.md` | This file. |

## Expected behavior

- Start a workout from a template such as Workout A or from chosen exercises, and record weight (kg) and reps for each set.
- Finishing a workout creates a new workout_id. The template_id stays separate and the template never changes.
- History lists the active profile's finished workouts, newest first.
- The streak counts consecutive training days. A second workout on the same day does not raise it.

## Rules

- An exercise starts with the weights and reps of the last time, so only changes are typed in.
- Only ticked sets are saved. A set needs its reps; without a weight it counts as body weight.
- Every key press is kept in the database as a draft. Closing the app during a workout loses nothing.
- The day can be changed to an earlier one. A day in the future is not possible.
- The history and one finished workout are shared screens: `repquest/ui/history.py`.

## Acceptance example

Finishing Workout A twice on the same day adds two workouts to history, each with its own workout_id, but raises the streak only once.

## How to work

1. Create your branch from the latest `main`:
   `git switch main && git pull && git switch -c feature/judith-<topic>`
2. Run the app on your computer with `python main.py` and open your screen: Today tab → Start workout.
3. Change files in this folder only. Shared files (`main.py`, `repquest/`, `tests/`, `buildozer.spec`,
   `requirements*.txt`) change only after the team agrees in a pull request.
4. Run `pytest`, push your branch and open a pull request to `main`.
