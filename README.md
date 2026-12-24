# RepQuest School

**Train in real life. Log the workout. Earn XP. Watch your character grow.**

RepQuest School is a gym tracker for Android. You log every training day, and each finished workout gives XP that raises
your level and builds your character. Team Fusion develops this school edition for the course AII020 System Analysis &
Design. It builds on RepQuest, the original fitness app concept and Android project created by Arda Tözün.

## [⬇ Download the app (APK)](https://github.com/ardatzn/RepQuest-school/releases/download/v2.0.0/repquest-school-2.0.0.apk)

Android 7.0 or newer, ARM64 phones such as the Galaxy A57. Open the file on the phone and allow your browser or file
manager to install apps when Android asks. The app is called **RepQuest School** and works without internet or an
account.

## What the app does

| Tab | What is there |
|---|---|
| **Today** | Level and character, the days of this week, the streak, the next workout of the plan and the workouts of today |
| **Training** | The weekly plan with its days, the level test and the exercise library |
| **Progress** | Charts for XP and weight lifted per week, sets per muscle group, body weight, records, the history calendar and the leaderboard |
| **Character** | The character with its muscle groups, its look, the six stages and the achievements |

- **Workout log:** weight and reps for every set, filled in from the last time, with a rest timer. A workout that is not
  finished stays saved when the app closes. Earlier days can be logged too, and a finished workout can be changed. An empty workout can start from
  the template Workout A.
- **Exercise library:** 30 exercises with search and a filter for six muscle groups. Every exercise has its own chart,
  best set and all sessions.
- **Level test and plan:** four answers give a fitness level and a weekly plan. Every day of the plan can be changed.
- **XP and levels:** every finished set gives 10 XP, once per workout. Level 2 needs 100 XP, and each next level needs 50
  XP more than the one before.
- **Character:** the muscle groups that you train grow on the pixel character. Its clothes change at the levels 3, 6, 10,
  15 and 20. Skin, hair and hair color can be chosen.
- **Friends and leaderboard:** several people can use the app on one phone. Friends are ranked by the XP earned from
  Monday to Sunday.

## Team Fusion

| Student | Folder | Feature | Where it opens in the app |
|---|---|---|---|
| Mehmet Arif Yörük | [`team/mehmet_arif/`](team/mehmet_arif/) | Database and Integration | Settings → Version (tap 5 times) |
| Arda Tözün | [`team/arda/`](team/arda/) | Fitness Level Test and Personal Workout Plan | Training → Level test |
| Ferhat Altunel | [`team/ferhat/`](team/ferhat/) | Exercise Library, Search, and Filters | Training → Exercise library, or Workout → Add exercise |
| Judith Ilunga | [`team/judith/`](team/judith/) | Workout Logging, History, and Streaks | Today → Start workout, or Training → Start |
| Duru Göktaş | [`team/duru/`](team/duru/) | XP, Game Levels, and Avatar | Character → Stages and awards |
| Kelvin Chukwukelu | [`team/kelvin/`](team/kelvin/) | Friends and Weekly Leaderboard | Progress → Leaderboard |

## Run on your computer

Python 3.10, 3.11 or 3.12.

```bash
git clone https://github.com/ardatzn/RepQuest-school.git
cd RepQuest-school
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The desktop app uses a database in your user data folder. To use another file, set `REPQUEST_DB_PATH`, for example
`REPQUEST_DB_PATH=data/dev.db python main.py`.

## Run the tests

```bash
pytest
```

- `tests/` checks the shared parts: data contracts, SQLite setup, people and settings, statistics, the character, build
  settings, the tab back stacks and Back. Tests that open a Kivy window are skipped on a machine without a display.
- `tests/test_app_flow.py` uses the app by tapping: from the first start to charts, records and the leaderboard.
- `team/<name>/test_*.py` holds the acceptance test and the detail tests of each feature.

## Build the APK

Buildozer runs on Linux (or WSL on Windows). You only need it to make a new APK; students can develop and test on the
desktop with `python main.py`.

```bash
sudo apt install -y git zip unzip openjdk-17-jdk autoconf automake libtool libltdl-dev pkg-config cmake \
  zlib1g-dev libncurses-dev libffi-dev libssl-dev
python3 -m venv .venv-build
source .venv-build/bin/activate
pip install -r requirements-build.txt
buildozer android debug
```

The first build downloads the Android SDK and NDK into `~/.buildozer` and takes a while. The APK appears in `bin/`.
Settings are in `buildozer.spec`: app name **RepQuest School**, package `com.repquest.school`, architecture
`arm64-v8a` (64-bit ARM phones), and no Android permissions.

## Project layout

```
main.py                     Kivy entry point (Buildozer builds the APK from this file)
buildozer.spec              Android build settings
assets/                     App icon, splash image and fonts with their licenses
p4a_recipes/                APK build recipe: Kivy without network-only packages (not part of the app)
repquest/                   Shared code: change only after the team agrees
  app.py                    App, bottom tabs, screen changes, database setup
  navigation.py             The four tabs and their back stacks (no Kivy, tested on its own)
  routes.py                 The names of all screens and the way to every team screen
  features.py               Connects the team features: reads the progress and finishes a workout
  store.py                  People, settings, the unfinished workout and body weight
  stats.py                  Records, weeks, streaks and muscle groups, calculated from the history
  character.py              Draws the pixel character from its muscles, clothes and look
  contracts.py              Shared data contract: IDs, muscle groups, fitness levels
  demo_data.py              Workout A, and two fictional profiles for tests and the database screen
  db.py                     SQLite connection and starter setup
  assignments.py            The Assignment type every student folder uses
  team_registry.py          The six assignments in menu order
  theme.py                  Colors, text sizes and fonts
  ui/                       Shared screens, charts, cards, form inputs and widgets
team/<name>/                One folder per student: screen, feature code, acceptance test, README
tests/                      Tests for the shared parts and the whole app
```

## Shared data contract

The shared IDs and rules are in `repquest/contracts.py`. Every student reviews a pull request that changes them.

| ID | Type | Example | Meaning |
|---|---|---|---|
| `user_id` | TEXT | `user_3f2a…` | A person who uses the app. `demo_deniz` and `demo_ece` are fictional profiles for tests. |
| `exercise_id` | TEXT, `^[a-z0-9_]{1,64}$` | `bench_press` | The permanent ID of a library exercise. The display name is not an ID. |
| `template_id` | TEXT | `workout_a` | A reusable template such as Workout A. A template is not a finished workout. |
| `workout_id` | TEXT, `uuid.uuid4().hex` | `3f2a…` | One finished workout. It is created only when a workout is finished. |

Other rules:

- **Dates:** a training date is the local day as `YYYY-MM-DD`.
- **Weeks:** Monday to Sunday. A week is identified by its Monday (`week_start`, `YYYY-MM-DD`).
- **Muscle groups:** `chest`, `back`, `legs`, `shoulders`, `arms`, `core`.
- **Fitness level:** comes from the level test: `beginner`, `intermediate` or `advanced`.
- **Game level:** comes only from XP. The fitness level and the game level are kept separate and never change each
  other.
- **XP:** given once per finished `workout_id`. The same `workout_id` never gives XP twice. Each XP award keeps the
  date it was earned.
- **Streak:** counts consecutive training days. A second workout on the same day does not raise it again.
- **Weekly leaderboard:** ranks by XP earned in the selected week, not by total XP.

## The full flow

1. Fitness level test (Arda)
2. Personal workout plan (Arda)
3. Choosing exercises from the plan or the library (Ferhat)
4. Logging the workout and its sets, which creates a new `workout_id` (Judith)
5. History and streak (Judith)
6. XP, game level and avatar (Duru)
7. Weekly leaderboard with friends (Kelvin)

All data lives in the 11 SQLite tables that Mehmet Arif designed, plus `app_state` (settings and the unfinished workout)
and `body_weights` from `repquest/store.py`. The end-to-end scenario is in `team/mehmet_arif/test_end_to_end.py`.

## Branches and pull requests

Nobody pushes directly to `main`. Each student works on their own branch and opens a pull request.

```bash
git switch main
git pull
git switch -c feature/<name>-<topic>     # for example feature/ferhat-exercise-search
# build your screen, feature code and acceptance test in team/<name>/
pytest
git add team/<name>
git commit -m "Add exercise search and muscle group filter"
git push -u origin feature/<name>-<topic>
gh pr create --base main --fill          # or open the pull request on GitHub
```

Rules:

- Work inside your own folder. Shared files (`main.py`, `buildozer.spec`, `requirements*.txt`, `repquest/`,
  `tests/`) change only after the team agrees, and the pull request says why.
- A pull request includes your screen, your feature code and at least one passing acceptance test.
- `pytest` passes before you ask for a review.
- Mehmet Arif (integration) and at least one other teammate review and approve before merging.
- If `main` has moved on, run `git pull origin main` on your branch, fix any conflicts and run the tests again.

## Data and privacy

The app has no internet permission. Names, workouts and body weights stay in a local SQLite database in the app's private
storage. A person and all their data can be deleted in Settings. With Android's own backup turned on, the phone can copy
this database to the owner's Google account.

The repository and its tests contain fictional data only. Local databases, build output, keystores and `.env` files are
not committed.

## Fonts

[Barlow](https://github.com/jpt/barlow) (SIL Open Font License 1.1) and
[Material Icons](https://github.com/google/material-design-icons) (Apache License 2.0). The license texts are in
`assets/fonts/`.
