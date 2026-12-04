#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot from /input/<id>.in and writes a ranked shortlist of
at most ten eligible game ids (visits under 25,000) to /output/<id>.out.

Model
-----
A hand-built logistic regression over nine standardized features per game:

  1. log projected total -- the log of (visits + forecast 30-day visits)
     divided by the 100,000 breakout bar.  The forecast grows the recent
     level (median of the last 7 daily visits) exponentially at the
     game's robust trend for 30 days.
  2. robust trend -- the Theil-Sen slope of log daily visits, computed
     on a winsorized daily series (each day clipped to three times the
     median nonzero day, so one spike cannot dominate), shrunk toward
     zero by nz / (nz + 3) where nz is the count of nonzero days.
  3. recent level -- log of (median last-7 daily visits + 1) over the
     daily visits still needed to reach the bar, (100000 - visits) / 30.
  4. last-day level -- log of (last daily visits + 1) over the same need.
  5. staying power, favorites -- favorites / visits.
  6. staying power, session -- average session length in minutes.
  7. spike penalty -- log of (largest single day + 1) over
     (median nonzero day + 1).
  8. age penalty -- max(0, days_since_release - 40) / 20.
  9. log total visits / 10.

The trend used inside the forecast is the shrunk slope with a small
age decay subtracted (0.05 per 100 days past age 40), clipped to
[-0.05, 0.20] per day, so old games cannot project runaway growth.

The weights below were fitted offline by gradient descent (learning
rate 0.1, 300 epochs, L2 0.1, class-balanced) on the twelve public
practice snapshots, with the features standardized by the pooled
practice means and standard deviations.  The program itself only
scores; it trains nothing at run time, takes no network, uses no
randomness and no wall clock, so repeated runs write identical bytes.

Platform regime
---------------
Two week-over-week drifts are measured from the snapshot itself:
the drift of total daily visits among the 50 largest games (by total
visits) and among games at least 60 days old (week 2 total / week 1
total).  A week is treated as a no-breakout week -- and the answer is
the empty list -- when the big-game drift is below 0.94 and the
old-game drift is below 1.04.  Otherwise the pick cap and the
probability threshold depend on the regime: a viral week (big-game
drift at least 1.05) may pick up to 10, a quiet week (old-game drift
below 1.10) picks at most 3 at a 0.26 threshold, and a normal week
picks at most 4 at a 0.22 threshold.  Every pick must also have a
projected total of at least 100,000 visits.  Small snapshots (fewer
than 50 games, or daily series shorter than 14 days, as in the
two-game example) skip the empty-week gate.

Usage: python3 main.py [input_path [output_path]]
With no arguments the program takes the first *.in file in /input
and writes the matching *.out file in /output.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX = 25000
BREAKOUT_BAR = 100000
FORECAST_DAYS = 30

# Logistic weights, fitted by gradient descent on the practice data.
WEIGHTS = [0.390447, 0.560981, -0.162412, 0.579093, 0.320177,
           0.187739, -0.290008, -0.290441, -0.051881]
BIAS = -1.135775
MEANS = [-2.626911, 0.006521, -3.961324, -3.318269, 0.052467,
         13.89871, 0.667311, 3.54914, 0.805943]
STDEVS = [1.611859, 0.061141, 1.964718, 1.601201, 0.029847,
          7.748136, 0.801776, 6.08732, 0.131632]

GATE_BIG = 0.94
GATE_OLD = 1.04
VIRAL_BIG = 1.05
QUIET_OLD = 1.10
QUIET_THRESHOLD = 0.26
NORMAL_THRESHOLD = 0.22
QUIET_CAP = 3
NORMAL_CAP = 4
VIRAL_CAP = 10


def median(values):
    """Median of a non-empty list, 0.0 for an empty one."""
    return float(statistics.median(values)) if values else 0.0


def theil_sen_slope(daily):
    """Shrunk Theil-Sen slope of log daily visits on winsorized data.

    Returns (slope, nonzero_count).  Days are clipped to three times
    the median nonzero day before taking logs, and the slope is
    shrunk by nz / (nz + 3) so a game with only a day or two of
    history cannot claim a steep trend.
    """
    nonzero = [v for v in daily if v > 0]
    count = len(nonzero)
    if count == 0:
        return 0.0, 0
    cap = 3.0 * median(nonzero)
    clipped = [min(v, cap) for v in daily]
    points = [(i, math.log(max(1.0, clipped[i])))
              for i in range(len(clipped)) if clipped[i] > 0]
    slopes = []
    for a in range(len(points)):
        for b in range(a + 1, len(points)):
            slopes.append((points[b][1] - points[a][1])
                          / (points[b][0] - points[a][0]))
    slope = median(slopes) if slopes else 0.0
    return slope * count / (count + 3.0), count


def game_features(game):
    """Return (features, projected_total) for one eligible game."""
    daily = [float(v) for v in game.get("daily_visits", [])]
    visits = float(game.get("visits", 0))
    need = max(1.0, (BREAKOUT_BAR - visits) / 30.0)
    age = float(game.get("days_since_release", 1))

    slope, _nz = theil_sen_slope(daily)
    # Age decay on the trend used for the forecast only.
    trend = slope - 0.05 * max(0.0, age - 40.0) / 100.0
    trend = max(-0.05, min(0.20, trend))

    recent = median(daily[-7:])
    if recent > 0:
        future = recent * sum(math.exp(trend * t)
                              for t in range(1, FORECAST_DAYS + 1))
    else:
        future = 0.0
    projected = visits + future

    nonzero = [v for v in daily if v > 0]
    med_nonzero = median(nonzero)
    last = daily[-1] if daily else 0.0
    favorites = float(game.get("favorites", 0))
    session = float(game.get("avg_session_min", 0.0))
    spike = math.log((max(daily) + 1.0) / (med_nonzero + 1.0)) if nonzero else 0.0

    features = [
        math.log(max(1.0, projected) / BREAKOUT_BAR),
        slope,
        math.log((recent + 1.0) / need),
        math.log((last + 1.0) / need),
        favorites / max(1.0, visits),
        session,
        spike,
        max(0.0, age - 40.0) / 20.0,
        math.log(max(1.0, visits)) / 10.0,
    ]
    return features, projected


def breakout_probability(features):
    """Logistic score of a standardized feature vector."""
    total = BIAS
    for weight, value, mean, std in zip(WEIGHTS, features, MEANS, STDEVS):
        total += weight * (value - mean) / std
    if total >= 0:
        return 1.0 / (1.0 + math.exp(-total))
    exp_total = math.exp(total)
    return exp_total / (1.0 + exp_total)


def week_drift(games):
    """Week-2 / week-1 total daily visits for a group of games."""
    first = sum(sum(g.get("daily_visits", [])[0:7]) for g in games)
    second = sum(sum(g.get("daily_visits", [])[7:14]) for g in games)
    if first <= 0:
        return 1.0
    return second / first


def regime(games):
    """(big-game drift, old-game drift) of the snapshot."""
    biggest = sorted(games, key=lambda g: -float(g.get("visits", 0)))[:50]
    oldest = [g for g in games if float(g.get("days_since_release", 0)) >= 60]
    return week_drift(biggest), week_drift(oldest)


def rank_games(snapshot):
    """Return the ranked list of eligible game ids for one snapshot."""
    games = snapshot.get("games", [])
    eligible = [g for g in games if float(g.get("visits", 0)) < ELIGIBLE_MAX]
    if not eligible:
        return []

    big_drift, old_drift = regime(games)
    small = len(games) < 50 or any(
        len(g.get("daily_visits", [])) < 14 for g in games)
    if not small and big_drift < GATE_BIG and old_drift < GATE_OLD:
        return []

    if big_drift >= VIRAL_BIG:
        cap = VIRAL_CAP
        threshold = NORMAL_THRESHOLD
    elif old_drift < QUIET_OLD:
        cap = QUIET_CAP
        threshold = QUIET_THRESHOLD
    else:
        cap = NORMAL_CAP
        threshold = NORMAL_THRESHOLD

    scored = []
    for game in eligible:
        features, projected = game_features(game)
        if projected < BREAKOUT_BAR:
            continue
        prob = breakout_probability(features)
        if prob < threshold:
            continue
        scored.append((prob, str(game["id"])))
    # Highest probability first; id breaks ties deterministically.
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _prob, game_id in scored[:cap]]


def find_paths(argv):
    """Resolve (input_path, output_path) from argv or /input, /output."""
    if len(argv) >= 3:
        return argv[1], argv[2]
    if len(argv) == 2:
        stem = os.path.basename(argv[1])
        if stem.endswith(".in"):
            stem = stem[:-3]
        return argv[1], os.path.join("/output", stem + ".out")
    names = sorted(name for name in os.listdir("/input")
                   if name.endswith(".in"))
    if not names:
        raise SystemExit("no .in file found in /input")
    return os.path.join("/input", names[0]), os.path.join(
        "/output", names[0][:-3] + ".out")


def main(argv):
    input_path, output_path = find_paths(argv)
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_games(snapshot)
    parent = os.path.dirname(output_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
