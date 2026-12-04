# Undervisited Radar — validation

Entry: `main.py` for "Undervisited Radar: Rank the Next Roblox Breakout"
(competition `u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`).
All scores below are from the kit's official checker
(`node examples/reference/checker/pack/main.ts <input> <reference> <answer>`),
run grader-style: one case per run, snapshot read from `/input/<id>.in`
(equivalently passed as argv), answer written to `/output/<id>.out`.
Bars: ex1 needs 1.0 (4 pts); each practice case needs 0.4 (8 pts).
Reproduce with `./validate.sh` (needs the kit at `$KIT`).

## Round 2 revision (2026-12-04)

Round 1 was rejected on exactly one check (`thinking_revised`): `main.py`
took its final content from a single assistant message. The fix was a
genuine two-message revision, baseline first, no score regression.

- Baseline re-run: 92/100 points, 12/13 passes, mean 0.7424 — identical
  to round 1.
- Edit 1 (message 1): pick threshold 0.22 → 0.26 (the V6 value from round 1,
  whose offline mean 0.744 had beaten V5's 0.742). Official checker:
  still 92/100, 12/13, mean 0.7438. p02 gained +0.1287 (0.6367 → 0.7654)
  but p04 lost −0.0648 and p06 −0.0459: the stricter bar helps quiet weeks
  and hurts normal weeks.
- Edit 2 (message 2, after reading edit 1's result): per-week pick bar
  driven by the platform-drift signal — 0.26 when the old-game drift
  < 1.10 (quiet week), 0.22 otherwise. The drift separates cleanly:
  quiet p01/p02/p03 old drift 1.074–1.091, normal p04/p05/p06 1.171–1.501,
  viral higher still; big-game drift does not separate (p02 1.097 vs
  p04 1.056). Official checker: 92/100, 12/13, mean **0.7523** — p02
  keeps its +0.1287 gain, p04/p06 fully restored, every other case
  identical to round 1. Confirm set (p09–p12 + ex1) untouched at 36/36.
- Edit 3 (message 3, docs/naming only): named the normal-week bar
  `PICK_THRESHOLD_NORMAL = 0.22` and documented the per-week bar in the
  module docstring. Re-validated: identical scores (92/100, mean 0.7523).

Variant table additions:

Variant | Hypothesis | Command | Dev points | Passes | Mean score | Correct? | Notes
---|---|---|---|---|---|---|---
V8 round-2 edit 1, T=0.26 flat | V6 threshold on the official checker | official checker | 92 | 12/13 | 0.744 | yes | p02 +0.129, p04 −0.065, p06 −0.046 — threshold effect is week-dependent
V9 round-2 edit 2, per-week bar | 0.26 quiet (old drift < 1.10), 0.22 else | official checker | 92 | 12/13 | 0.752 | yes | SHIPPED: keeps p02 gain, restores p04/p06; best dev mean so far

## Winner (shipped in main.py)

Logistic-regression breakout probability, fitted on the tune set p01–p08
(regularisation lambda 2.0), shipped with full-precision weights:

- Robust growth: Theil-Sen slope of log daily visits on a winsorized series
  (each day capped at 3x the median nonzero day), shrunk by `nz/(nz+3)`
  where `nz` is the number of nonzero days — a launch with 3–4 days of
  history is noisy evidence.
- Level vs the gap: median of the last 7 winsorized days divided by the
  daily visits still needed to reach 100k in 30 days.
- Staying power: favorites/visits share and average session length raise
  the score; a spike ratio (max day / median day) lowers it.
- Age: games older than 40 days are penalised (an old game still under 25k
  visits has already shown it is flat or fading; in the practice data no
  game aged 60+ ever broke out, 0/657).
- Empty-week gate: when the platform drifts down on BOTH the big games
  (visits ≥ 25k, drift < 0.94) and the old games (age ≥ 60, drift < 1.0),
  measured as last-3-days total over first-3-days total, the answer is the
  empty list. Any pick in a no-breakout week scores 0; the empty list scores 1.
- Picks: ranked by probability, keeping only p ≥ 0.26 in quiet weeks
  (old-game drift < 1.10) and p ≥ 0.22 otherwise, at most 10. In quiet
  weeks few games clear the bar (short lists avoid DCG dilution); in viral
  weeks many clear it.

## Variant table

Variant | Hypothesis | Command | Dev points | Passes | Mean score | Correct? | Notes
---|---|---|---|---|---|---|---
V0 baseline projection | project next-30d visits from recent level + OLS log-slope, rank by projected total ≥ 100k | offline harness | 12 | 2/13 | 0.192 | yes | One-day spikes dominate the ranking; new-launch slopes explode; no-breakout weeks get picks and score 0
V1 logit base, T=0.10, no gate | robust-slope logit probability ranking, keep p ≥ 0.10 | offline harness | 36 | 5/13 | 0.380 | yes | Big jump from spike-robust slope + favorites/session priors; still picks in no-breakout weeks
V2 logit base, T=0.18, no gate | stricter pick threshold gives shorter lists in quiet weeks | offline harness | 60 | 8/13 | 0.462 | yes | Threshold is the main lever for DCG dilution
V3 logit base, T=0.18 + drift gate | empty-list gate on platform drift | offline harness | 84 | 11/13 | 0.693 | yes | Gate fires on all 3 no-breakout weeks, none of the breakout weeks
V4 logit + ts7, T=0.18 + gate | add recent-7d Theil-Sen slope | offline harness | 84 | 11/13 | 0.694 | yes | No real gain over V3
V5 WINNER shrink, T=0.22 + gate | shrink both slopes by nz/(nz+3) for short histories | official checker | 92 | 12/13 | 0.742 | yes | Promoted: best tune set, confirm set unchanged at full marks
V6 shrink, T=0.26 + gate | same, stricter threshold | offline harness | 92 | 12/13 | 0.744 | yes | Tie on points/passes with V5; T=0.22 kept (better p04/p06, more inclusive in viral weeks)
V7 shrink, dynamic rule + gate | include a pick only while it raises expected DCG | offline harness | 92 | 12/13 | 0.695 | yes | Same passes, lower mean — fixed threshold wins

Features tested and rejected: last-3-day level instead of last-7 median
(spike at the end inflates it); OLS slope instead of Theil-Sen (spike
sensitive); interaction slope×favorites (fitted weight ~0); a binary
few-days flag instead of slope shrinkage (worse); log-linear vs decaying
projection (the logit ranking beat every projection shape tried).

## Per-case scores (winner, official checker)

| Case | Week kind | Score | Bar | Result | Picks |
|---|---|---|---|---|---|
| ex1 | example | 1.0000 | 1.0 | pass | g114 |
| p01 | quiet | 0.2346 | 0.4 | fail | g60941, g61486, g45301 |
| p02 | quiet | 0.7654 | 0.4 | pass | g245, g59995, g80392 |
| p03 | quiet | 0.7654 | 0.4 | pass | g60072, g33998 |
| p04 | normal | 0.5500 | 0.4 | pass | g22937, g12019, g93164, g63740, g93851, g83729 |
| p05 | normal | 0.6367 | 0.4 | pass | g70374, g53640, g36035 |
| p06 | normal | 0.6005 | 0.4 | pass | g13643, g30221, g18287, g50733, g24556, g43886, g9671, g75206 |
| p07 | viral | 0.6442 | 0.4 | pass | g28487, g44995, g34699, g20847, g62104, g55002, g88768, g84815, g21806, g87333 |
| p08 | viral | 0.8701 | 0.4 | pass | g71577, g12557, g1831, g30685, g34519, g21666, g52528, g79002, g97321, g57600 |
| p09 | viral | 0.7133 | 0.4 | pass | g71162, g34892, g65397, g74719, g27755, g38835, g21034, g94327, g56002, g33681 |
| p10 | no-breakout | 1.0000 | 0.4 | pass | (empty) |
| p11 | no-breakout | 1.0000 | 0.4 | pass | (empty) |
| p12 | no-breakout | 1.0000 | 0.4 | pass | (empty) |

Dev total: 92/100 points, 12/13 passes, mean raw score 0.7523 (round 2;
round 1 was 0.7424).

## Tune / confirm split

- Tune set p01–p08 (weights fitted here): 56/64 points, 7/8 passes, mean 0.6334 (round 2; was 0.6173 in round 1, p02 gain only).
- Confirm set p09–p12 + ex1 (never used for fitting or threshold choice):
  36/36 points, 5/5 passes, mean 0.9427.
- The confirm set is strong, so no second iteration on the mechanism was needed.

## Weakest case

p01 (quiet, 2 breakouts) scores 0.2346 and fails. Its second breakout
(g91975) is a flat late-riser: daily visits 1195, 954, 810 and falling at the
snapshot, yet it reached 108,644 — nothing in the snapshot predicts it, and
the rules say such games are unpredictable and should not be chased. Its
first breakout (g45301) is ranked 3rd, behind two false positives: g60941,
a 4-day-old launch whose climb looks exactly like a real breakout's, and
g61486. No mechanism fix was found that helps p01 without hurting other
cases, so it is left as is.

## Correctness gate

- Determinism: the program was run twice over all 13 cases; output bytes
  (sha256) were identical for every case in both runs.
- Runtime: 0.07–0.14 s per case on this VM (Python 3.12; grader uses 3.13),
  worst observed 0.40 s under load — well inside the 2 s cap. The
  `/input/<id>.in` → `/output/<id>.out` discovery path was verified end to
  end in a bind-mount namespace (p08, 0.081 s).
- Edge cases: empty games list → `[]`; all games ineligible → `[]`;
  all-zero daily series → `[]`; single strong grower → picked; 7-day
  series (ex1 shape) → picked.
- Validity: every output is `{"ranked": [...]}` with at most 10 ids, each
  once, each an eligible game id of the snapshot (the official checker
  accepts all 13 outputs).
