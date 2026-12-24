# XP, Game Levels, and Avatar

**Student:** Duru Göktaş
**Folder:** `team/duru/`
**In the app:** **Character → Stages and awards**

Turn finished workouts into XP, game levels and avatar progress.

## Files

| File | Purpose |
|---|---|
| `assignment.py` | Feature name, your name and the task. |
| `gamification.py` | XP, game levels, avatar stages, muscle XP and achievements. |
| `screen.py` | The screen, `ProgressAvatarScreen`: the six stages and the achievements. |
| `test_gamification.py` | The acceptance test and detail tests. |
| `README.md` | This file. |

## Expected behavior

- Each finished workout gives XP, for example a fixed amount for every completed set.
- The game level comes only from total XP and is separate from the fitness level.
- The same workout_id never gives XP twice.
- The avatar moves to a new stage as the game level rises.

## Rules

- Every completed set gives 10 XP, so Workout A with 9 sets gives 90 XP. The XP counts on the training day.
- Level 1 starts at 0 XP. Level 2 needs 100 XP, and every next level needs 50 XP more than the one before it.
- Avatar stages: Rookie from level 1, Athlete from 3, Contender from 6, Champion from 10, Master from 15 and Legend from
  20. Each stage has its own clothes, such as a headband, a belt, a cape or a crown.
- A set also gives 10 XP to its main muscle group and 5 XP to each muscle group that helps. This muscle XP does not
  count for the level. It makes that part of the character's body grow, and 4,000 XP is fully grown.
- There are 13 achievements. All of them are measured from the workout history, so nothing extra is saved.
- The pixel character is drawn by `repquest/character.py`.

## Acceptance example

A finished Workout A with 9 completed sets gives XP once. Awarding XP again for the same workout_id leaves total XP unchanged.

## How to work

1. Create your branch from the latest `main`:
   `git switch main && git pull && git switch -c feature/duru-<topic>`
2. Run the app on your computer with `python main.py` and open your screen: Character tab → Stages and awards.
3. Change files in this folder only. Shared files (`main.py`, `repquest/`, `tests/`, `buildozer.spec`,
   `requirements*.txt`) change only after the team agrees in a pull request.
4. Run `pytest`, push your branch and open a pull request to `main`.
