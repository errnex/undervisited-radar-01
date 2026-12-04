# Undervisited Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/errnex/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/errnex/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the make.fun bounty "Undervisited Radar: Rank the Next Roblox
Breakout". The program reads one snapshot of Roblox game records and
ranks the games under 25,000 total visits most likely to pass 100,000
visits within the following 30 days.

## Model

A hand-built logistic regression over nine standardized features per
game: the log of the projected 30-day total (recent level grown
exponentially at the game's robust trend), the Theil-Sen slope of log
daily visits on a winsorized series (clipped to three times the median
nonzero day, shrunk by nz / (nz + 3)), the recent level and the
last-day level against the daily visits still needed to reach the
breakout bar, favorites share and average session length, a spike
penalty (largest day over median day), an age penalty past 40 days,
and log total visits. The weights were fitted by gradient descent on
the twelve public practice snapshots. A platform regime measured from
the snapshot itself (week-over-week drift of total daily visits among
the 50 largest games and among games at least 60 days old) gates
no-breakout weeks to an empty list and sets the pick cap and
probability threshold per regime: viral weeks pick up to 10, quiet
weeks at most 3, normal weeks at most 4. Every pick must also project
to at least 100,000 total visits. The program uses only the Python
standard library, no network, no randomness and no wall clock, so
repeated runs write identical bytes.

## How to run

```sh
python3 main.py
```

With no arguments it reads the first `*.in` file in `/input` and writes
the matching `*.out` file in `/output`. For local testing it also
accepts explicit paths:

```sh
python3 main.py <input.in> <output.out>
```

## Validation

Run `./validate.sh` to score all 13 dev cases through the official
checker. Final dev result: **92/100 points, 12/13 passes, mean score
0.785**. Per-case scores are in `VALIDATION.md`. The only failing case
is p01 (0.296), a flat late-riser the competition rules themselves
describe as unpredictable from the snapshot. Runtime is about 65-110
ms per case, far under the 2 s cap, and two runs of every case write
byte-identical outputs.
