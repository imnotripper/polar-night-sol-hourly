# Candidate log — Polar Night SOL Hourly

Every candidate measured in the local simulator (15 bps/side, next-open
fills, 2% deadband) on the kit dev window and its mirrored melt-up proxy:
full 136 bars, first-72 cold, and cold-start 72-bar windows rolled every
8 bars (×9 per regime). Selection rule set before testing: the final is a
cold-start 72, so cold-72 mean / beat-buy-and-hold / worst window in both
regimes decide; a change that only helped one regime was rejected. The
simulator first reproduced the predecessor's published numbers exactly
(dev −$395, mirrored +$1,029).

## Round 1 — one change at a time from the predecessor

Predecessor: equal-weight cold start, floor 2–7%, EMA12/48, top-4
24/22/20/18, rebalance 12, trail 7%. Dev136 −$395, mirrored136 +$1,029,
cold-72 means −$191 (dev, beat 7/9) / +$215 (mirrored, beat 2/9).

| Change | Dev136 | Mir136 | Dev cold-72 mean/beat | Mir cold-72 mean/beat | Verdict |
|---|---:|---:|---:|---:|---|
| Probe 3% | −235 | +787 | −77/7 | +135/3 | cold windows much better |
| Probe 5% | −219 | +813 | −97/7 | +150/3 | chosen region |
| Probe 8% | −276 | +886 | −124/8 | +174/3 | more melt-up, worse worst-case |
| Probe 12% | −352 | +980 | −167/7 | +199/2 | approaching predecessor leak |
| Rebalance 6 | −752 | +165 | −283/4 | +70/0 | rejected: whipsaw churn |
| Rebalance 8 | −499 | +40 | −199/7 | +90/1 | rejected |
| Rebalance 18/24 | −591/−1052 | +696/+566 | worse | worse | rejected: stale targets |
| EMA 6/24 | −476 | +1021 | −197/7 | +229/3 | mixed |
| EMA 9/36 | −472 | +1032 | −192/7 | +229/2 | kept for round 2 |
| Momentum 6 or 9 | −694/−582 | +37/+272 | worse | worse | rejected: noise |
| Momentum 18/24 | −1031/−1051 | +664/+631 | worse | worse | rejected: too slow for 72 |
| Floor 0–5% | −332 | +1027 | −173/7 | +204/2 | leaner floor helps dev |
| Floor 2–10% | −433 | +992 | −207/7 | +220/2 | rejected |
| Top-4 flat 24% | −400 | +1031 | −193/7 | +213/2 | no gain |
| Top-3 concentrated | −400 | +927 | −196/6 | +202/2 | rejected |
| Trail 4% | −412 | +756 | −181/7 | +162/1 | rejected: clips winners |
| No trail | −395 | +1029 | −173/7 | +219/2 | trail kept (final-window insurance) |
| Washout 24% (<−6%/24h, reclaim) | −304 | +1029 | −175/7 | +215/2 | kept: dev-only gain, mirror untouched |
| Washout <−10% | −395 | +1029 | −191/7 | +215/2 | never fires |
| Rank by momentum/vol | −395 | +777 | −192/7 | +189/1 | rejected: promotes sleepy names |
| Deadband 0/1/3% | −414/−419/−413 | +1003/+1003/+983 | worse | worse | 2% kept |

## Round 2 — combining the kept changes

| Candidate | Dev136 | Mir136 | Dev cold-72 mean/beat/worst | Mir cold-72 mean/beat/worst | Verdict |
|---|---:|---:|---:|---:|---|
| Probe5 + floor0–5 + washout24 (EMA12/48) | −51 | +831 | −53/8/−196 | +144/4/−154 | strong |
| **… + EMA9/36 (chosen)** | **−62** | **+838** | **−45/8/−195** | **+159/4/−132** | **chosen** |
| Probe4 variant | −43 | +719 | −36/7 | +150/3 | less melt-up |
| Probe6 variant | −81 | +780 | −58/8 | +167/4 | worse dev |
| Staged probe (resize at bar 6 by 6h momentum) | −68 | +799 | −89/7/−390 | +113/2 | rejected: buys bounce tops |
| Interim washout checks (every 3–6 bars) | −54…−86 | +624…+701 | worse | worse | rejected: early knife-catching |
| Drawdown brake (halve targets at −3…−6% DD) | −62 | +578…+838 | no gain | beat falls | rejected |
| Washout lookback 12/18/36 | −155/−51/−51 | +831 | worse/same | same | 24 kept |
| Washout top-1 / top-3 | −51/−51 | +831 | −60/8, same | same | top-2 kept |

## Why the chosen point, not the dev-maximum

Probe 2–3% with the washout sleeve scores even better on dev (full-136
near $0/positive) but mirrored first-72 falls to +$553–618, below
buy-and-hold's +$687 — it abandons participation in exactly the window
shape that pays. Probe 5% keeps mirrored first-72 at +$700 (above
buy-and-hold) while capturing most of the cold-start protection, and
EMA9/36 over EMA12/48 trades $11 of dev full-window for better cold-72
means and worst windows in both regimes. Neighbouring parameter values
move results by tens of dollars, so this is a flat-region point, not a
spike fit to the dev window.

Final verification: official kit grade-local −$96.58 (49 trades, 2.59% max
drawdown, guardrails met, reproduced byte-for-byte) vs buy-and-hold
−$869.34 and predecessor −$439.24; at 2× fees −$143.92. The simulator's
dev number (−$62) differs from grade-local because the house harness
applies its own fill/impact model and sell-cash timing; candidate ranking
was the same under both.
