# Exercise Library, Search, and Filters

**Student:** Ferhat Altunel
**Folder:** `team/ferhat/`
**In the app:** **Training → Exercise library**, or **Workout → Add exercise**

A list of exercises with search by name and filters by muscle group.

## Files

| File | Purpose |
|---|---|
| `assignment.py` | Feature name, your name and the task. |
| `exercise_library.py` | The 35 exercises, search, filter and adding the library to the database. |
| `screen.py` | The screen, `ExerciseLibraryScreen`: search, filter and results, also for choosing exercises. |
| `test_exercise_library.py` | The acceptance test and detail tests. |
| `README.md` | This file. |

## Expected behavior

- Every exercise has a permanent exercise_id. The display name is never used as an ID.
- Search by name that ignores upper and lower case.
- Filters by muscle group: chest, back, legs, shoulders, arms and core.
- Workout A's exercises keep their IDs: bench_press, dumbbell_row and squat.

## Rules

- The library has at least five exercises for each of the six muscle groups. The first 30 have the ids, names and muscle
  groups of the original RepQuest Android app. Lunge, Shoulder Press, Triceps Dip, Plank and Crunch are from Ferhat's
  pull request 6.
- New exercises go to the end of the list, and an id is never removed or renamed, so saved plans and workouts stay right.
- The plank is logged like the other exercises. Enter the seconds as reps.
- The filter uses the main muscle. Search and filter work together.
- `add_to_database` copies the library to the shared `exercises` tables, so plans and workouts can use every exercise.

- A tap opens the exercise with its chart, records and sessions (`repquest/ui/exercise.py`). From a workout or a
  training day, a tap chooses exercises instead.

## Acceptance example

Searching "press" shows Bench Press. The Back filter shows Dumbbell Row and hides Squat.

## How to work

1. Create your branch from the latest `main`:
   `git switch main && git pull && git switch -c feature/ferhat-<topic>`
2. Run the app on your computer with `python main.py` and open your screen: Training tab → Exercise library.
3. Change files in this folder only. Shared files (`main.py`, `repquest/`, `tests/`, `buildozer.spec`,
   `requirements*.txt`) change only after the team agrees in a pull request.
4. Run `pytest`, push your branch and open a pull request to `main`.
