# Friends and Weekly Leaderboard

**Student:** Kelvin Chukwukelu
**Folder:** `team/kelvin/`
**In the app:** **Progress → Friends & Weekly Leaderboard**

Connect the two demo profiles as friends and rank them by XP earned in the selected week.

## Files

| File | Purpose |
|---|---|
| `assignment.py` | Feature name, your name and the assignment texts on the screen. |
| `social.py` | Friend requests, weeks and the weekly leaderboard. |
| `screen.py` | The screen, `FriendsLeaderboardScreen`: profile, friends, leaderboard and assignment. |
| `test_social.py` | The acceptance test and detail tests. |
| `README.md` | This file. |

## Expected behavior

- Send a friend request from the active demo profile and accept it from the other profile.
- A week runs Monday to Sunday. The leaderboard uses XP earned in the selected week, not total XP.
- The leaderboard shows the active profile and their friends.

## Rules

- Only one request between two people is possible, whoever asks first. Only the person who was asked can accept it.
- A pending request does not show the other person on the leaderboard.
- Equal XP in a week gives an equal rank.

## Acceptance example

After Deniz and Ece become friends, both appear on each other's leaderboard, and XP earned last week does not change this week's ranking.

## How to work

1. Create your branch from the latest `main`:
   `git switch main && git pull && git switch -c feature/kelvin-<topic>`
2. Run the app on your computer with `python main.py` and open your screen: Progress tab → Friends & Weekly Leaderboard.
3. Change files in this folder only. Shared files (`main.py`, `repquest/`, `tests/`, `buildozer.spec`,
   `requirements*.txt`) change only after the team agrees in a pull request.
4. Run `pytest`, push your branch and open a pull request to `main`.
