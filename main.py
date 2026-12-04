#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout by sustained growth, not spikes.

Reads one snapshot from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out. Python 3.13, standard library only, no network, deterministic.

Model (fitted by logistic regression on the 8 tune practice snapshots p01-p08,
validated on p09-p12 + ex1):
  - Robust growth: Theil-Sen slope of log daily visits on a winsorized series
    (each day capped at 3x the median nonzero day), so a one-day spike cannot
    fake sustained growth. The slope is shrunk by nz/(nz+3) because a launch
    with only a few days of history is noisy evidence.
  - Level vs the gap: median of the last 7 winsorized days divided by the daily
    visits still needed to reach 100k in 30 days.
  - Staying power: favorites/visits share and average session length raise the
    score; a spike ratio (max day / median day) lowers it.
  - Age: games older than 40 days are penalised; an old game still under 25k
    visits has already shown it is flat or fading.
  - Empty-week gate: when the whole platform drifts down (both the big games'
    and the old games' daily totals fall from the first 3 days to the last 3),
    nothing is breaking out, so the answer is the empty list. Any pick in a
    no-breakout week scores 0; the empty list scores 1.
  - Picks: games ranked by breakout probability, at most 10. The pick bar
    is per-week: 0.26 in quiet weeks (old-game platform drift < 1.10),
    0.22 otherwise. In quiet weeks few games clear the stricter bar, which
    keeps the list short (extra picks dilute the DCG score); in viral weeks
    many clear the looser bar.
"""

import json
import math
import os
import statistics
import sys

# Logistic-regression weights, fitted on practice snapshots p01-p08
# (regularisation lambda 2.0). Feature order:
#   1, shrunk Theil-Sen slope x10, log(level/need), favorites share x10,
#   session minutes / 10, max(0, age-40) / 20, spike ratio / 10,
#   shrunk recent (last-7) Theil-Sen slope x10.
WEIGHTS = (
    -2.3415877946969497,
    1.1673370722000276,
    0.8468592938758456,
    0.8615069761680748,
    0.36417536776422754,
    -0.560942389824988,
    -0.6326254023463445,
    0.587630644939221,
)
PICK_THRESHOLD = 0.26        # quiet-week bar (old-game drift < 1.10)
PICK_THRESHOLD_NORMAL = 0.22  # normal/viral-week bar
MAX_PICKS = 10
ELIGIBLE_VISITS = 25000
BREAKOUT_VISITS = 100000
FORECAST_DAYS = 30
WINSOR_MULT = 3.0
DRIFT_BIG_MAX = 0.94   # big-game platform drift below this = platform falling
DRIFT_OLD_MAX = 1.0    # old-game platform drift below this = platform falling


def winsorize(daily):
    """Cap each day at WINSOR_MULT times the median nonzero day."""
    nonzero = [v for v in daily if v > 0]
    if not nonzero:
        return list(daily)
    cap = WINSOR_MULT * max(1, statistics.median(nonzero))
    return [v if v < cap else cap for v in daily]


def theil_sen(series):
    """Median pairwise slope of log visits; robust to spikes and noise."""
    pts = [(i, math.log(v)) for i, v in enumerate(series) if v > 0]
    if len(pts) < 3:
        return 0.0
    slopes = []
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            slopes.append((pts[b][1] - pts[a][1]) / (pts[b][0] - pts[a][0]))
    return statistics.median(slopes)


def breakout_probability(game):
    """Estimated P(game reaches 100k visits within 30 days)."""
    daily = game["daily_visits"]
    visits = game["visits"]
    clean = winsorize(daily)
    nonzero_days = sum(1 for v in daily if v > 0)
    shrink = nonzero_days / (nonzero_days + 3.0)

    slope = theil_sen(clean) * shrink
    recent_slope = theil_sen(clean[-7:]) * shrink

    level = statistics.median(clean[-7:]) if clean else 0
    need = (BREAKOUT_VISITS - visits) / float(FORECAST_DAYS)
    ratio = level / need if need > 1 else level
    log_ratio = math.log(ratio if ratio > 0.02 else 0.02)

    fav_share = game["favorites"] / visits if visits > 0 else 0.0
    session = game["avg_session_min"]
    age_penalty = (game["days_since_release"] - 40) / 20.0
    if age_penalty < 0.0:
        age_penalty = 0.0

    nonzero = [v for v in daily if v > 0]
    typical = statistics.median(nonzero) if nonzero else 1
    spike = (max(daily) / typical) if daily else 0.0
    if spike > 10.0:
        spike = 10.0

    feats = (
        1.0,
        slope * 10.0,
        log_ratio,
        fav_share * 10.0,
        session / 10.0,
        age_penalty,
        spike / 10.0,
        recent_slope * 10.0,
    )
    logit = sum(w * x for w, x in zip(WEIGHTS, feats))
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    e = math.exp(logit)
    return e / (1.0 + e)


def platform_drift(games, keep):
    """Last-3-days total over first-3-days total for a subset of games.

    Returns 1.0 (no signal) when the subset is empty or too short.
    """
    subset = [g for g in games if keep(g)]
    if not subset:
        return 1.0
    n = min(len(g["daily_visits"]) for g in subset)
    if n < 6:
        return 1.0
    totals = [sum(g["daily_visits"][i] for g in subset) for i in range(n)]
    first = sum(totals[:3])
    if first <= 0:
        return 1.0
    return sum(totals[-3:]) / float(first)


def rank(snapshot):
    games = snapshot["games"]
    # No-breakout weeks are slower and weaker still: the platform drifts
    # down on both the established (big) games and the old games.
    big_drift = platform_drift(games, lambda g: g["visits"] >= ELIGIBLE_VISITS)
    old_drift = platform_drift(games, lambda g: g["days_since_release"] >= 60)
    if big_drift < DRIFT_BIG_MAX and old_drift < DRIFT_OLD_MAX:
        return []

    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_VISITS:
            continue
        scored.append((breakout_probability(game), game["id"]))
    scored.sort(reverse=True)
    # Per-week pick bar: in quiet weeks the established games are flat
    # (old-game drift < 1.10), so a pick needs stronger evidence (0.26 —
    # the stricter bar gained +0.13 on quiet p02); in normal/viral weeks
    # the looser 0.22 bar keeps the mid-probability breakouts p04/p06 need.
    threshold = PICK_THRESHOLD if old_drift < 1.10 else PICK_THRESHOLD_NORMAL
    return [gid for prob, gid in scored[:MAX_PICKS] if prob >= threshold]


def main():
    in_path = None
    out_path = None
    if len(sys.argv) >= 3:
        in_path, out_path = sys.argv[1], sys.argv[2]
    else:
        in_dir = "/input"
        names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
        if not names:
            raise SystemExit("no .in file in /input")
        case_id = names[0][:-3]
        in_path = os.path.join(in_dir, names[0])
        out_path = os.path.join("/output", case_id + ".out")

    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)

    ranked = rank(snapshot)

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}))


if __name__ == "__main__":
    main()
