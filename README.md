# Undervisited Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/errnex/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/errnex/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Rank the next Roblox breakout by sustained growth, not spikes. A make.fun
bounty entry: `main.py` reads one snapshot of Roblox game records and writes
a ranked shortlist (at most 10) of the games under 25,000 visits most likely
to pass 100,000 visits within the next 30 days.

## Model

A logistic-regression breakout probability, fitted on the 8 tune practice
snapshots (p01–p08) and confirmed on p09–p12 + ex1:

- Robust growth: Theil-Sen slope of log daily visits on a winsorized series
  (each day capped at 3x the median nonzero day), so a one-day spike cannot
  fake sustained growth. Slopes are shrunk by `nz/(nz+3)` because a launch
  with only a few days of history is noisy evidence.
- Level vs the gap: median of the last 7 winsorized days divided by the daily
  visits still needed to reach 100k in 30 days.
- Staying power: favorites/visits share and average session length raise the
  score; a spike ratio (max day / median day) lowers it.
- Age: games older than 40 days are penalised — an old game still under 25k
  visits has already shown it is flat or fading.
- Empty-week gate: when the platform drifts down on both the big games and
  the old games, the answer is the empty list. Any pick in a no-breakout
  week scores 0; the empty list scores 1.
- Picks: ranked by probability, keeping only p >= 0.26 in quiet weeks
  (old-game platform drift < 1.10) and p >= 0.22 otherwise, at most 10.

## How to run

The grader runs the program with one snapshot mounted at `/input/<id>.in`;
the program writes `{"ranked": [...]}` to `/output/<id>.out`:

```
python3 main.py
```

For local testing, input and output paths can be passed explicitly:

```
python3 main.py examples/input/p08.in /tmp/p08.out
```

Python 3.13, standard library only, no network, deterministic.
Runtime is about 0.1 s per case (cap 2 s).

## Validation

Dev total: **92/100 points, 12/13 cases pass** with the kit's official
checker (ex1 bar 1.0, practice cases bar 0.4), mean raw score 0.7523
(round 2; round 1 was 0.7424).

- Tune set p01–p08: 56/64 points, 7/8 pass, mean 0.6334.
- Confirm set p09–p12 + ex1: 36/36 points, 5/5 pass, mean 0.9427.
- Weakest case: p01 (quiet, 0.2346) — its second breakout is a flat
  late-riser nothing in the snapshot predicts.

Full variant table, per-case scores and correctness-gate evidence:
see [VALIDATION.md](VALIDATION.md). Reproduce with `./validate.sh`
(needs the competition kit at `$KIT`).
