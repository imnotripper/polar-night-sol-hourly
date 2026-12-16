[![make.fun · u-gentle-badger-68-polar-night-sol-c2a96242](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![rank](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/imnotripper/polar-night-sol-hourly/rank.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![reward](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/imnotripper/polar-night-sol-hourly/reward.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)

# Polar Night SOL Hourly — small probe, breadth floor, washout sleeve

Entry for the [Polar Night SOL Hourly Sprint on make.fun](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242):
a Python bot for the `agent-fun/bars-replay/v1` protocol trading hourly
Solana DEX bars (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF) on $10,000
of simulated USDC, long only, 25% max weight per symbol, 10 bps fee + 5 bps
slippage, orders decided on bar *t* filling at bar *t+1*'s open. The final
window is 72 hours recorded after entries close; a prize requires net PnL
above the house buy-and-hold baseline, at least 8 trades, and max drawdown
at most 25%. Only 5 places are paid. Entries close 18 Dec 2026 00:00 UTC;
the final window is the 72 hours from that midnight.

## Design

Fourth iteration of a measured lineage (the predecessor rule is kept in
`backtest.py` for comparison). Two changes, both aimed at the 72-bar
cold-start shape of the final window:

- **Small cold-start probe.** Until 12 bars of history exist the bot holds
  5% per symbol (35% invested), not the predecessor's equal-weight 100%.
  The first 12 hours of a 72-bar window are traded blind; on cold-start
  windows that blind full investment was the predecessor's biggest leak.
- **Washout sleeve.** A name down more than 6% over 24 bars that is
  reclaiming (3-bar momentum positive, close above EMA9) is lifted to 24%,
  two deepest only — buying the snapback after a washout, with a reclaim
  filter so it does not catch a still-falling knife.

Kept from the lineage, because they measured well: a breadth-scaled floor
(0% per symbol when no name has positive 12-bar momentum, rising to 5%
when all seven do; a clear downtrend name is capped at a 1% token floor),
confirmed concentration (EMA9 > EMA36 and 12-bar momentum > 0; top 4 by
raw momentum at 24/22/20/18%), rebalance every 12 bars, a 7% trailing trim
back to 3% between rebalances, a 2% deadband, targets scaled to ≤99%
invested and ≤24.5% per name, buys topped up one bar after sells settle.
Deterministic: no clock, environment, or randomness.

![Equity curves: dev window and mirrored melt-up proxy, this bot vs predecessor and buy-and-hold](assets/equity.png)

## Results

Official kit `grade-local` on the dev window (136 bars, a falling market):
**−$96.58 net PnL, 49 trades, 2.59% max drawdown, guardrails met,
reproduced byte-for-byte** — versus buy-and-hold's **−$869.34** (a +$773
margin) and the predecessor's −$439.24. At 2× fees: −$143.92.

Local simulator (`backtest.py`, 15 bps/side, next-open fills), validated by
reproducing the predecessor's published dev/mirrored numbers exactly before
any candidate was measured:

| Window | This bot | Predecessor | Buy-and-hold |
|---|---:|---:|---:|
| Dev full 136 | **−$62** | −$395 | −$858 |
| Dev first 72 (cold) | **+$30** | −$273 | −$675 |
| Dev cold-72 rolling ×9 | mean **−$52**, beats B&H 8/9 | mean −$191, 7/9 | — |
| Mirrored full 136 | +$838 | **+$1,029** | +$910 |
| Mirrored first 72 (cold) | +$700 | **+$856** | +$687 |
| Mirrored cold-72 rolling ×9 | mean +$159, beats B&H 4/9 | mean +$215, 2/9 | — |

Honest trade: the small probe and lean floor give back melt-up capture on
full-window slices (mirrored 136: +$838 vs predecessor +$1,029) in exchange
for much better cold-start behaviour — the shape the final actually has.
On cold-72 windows this bot beats buy-and-hold more often in both regimes
and its worst cold-72 window is −$203 (dev) / −$132 (mirrored) against the
predecessor's −$821 / −$351. Weaknesses are stated in `STRATEGY.md`;
the candidate log is `CANDIDATES.md`.

## Run

```sh
python3 backtest.py <kit-dir>   # kit-dir holds dataset/bars/*.ndjson.gz
python3 test_bot.py             # protocol smoke test + determinism
python3 main.py                 # speaks bars-replay/v1 on stdin/stdout
# official dev grade, from inside the unpacked kit:
node cli/makefun.mjs grade-local --kit . --bot <this-repo> --driver docker
```

`vendor/makefun_bars.py` is the kit's Python SDK shim, vendored as the kit
instructs. MIT licensed.
