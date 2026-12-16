# Strategy notes — Polar Night SOL Hourly

## The problem

72 hourly bars in the final window (recorded after entries close, so no
fitting to it is possible), 7 Solana symbols, $10,000 simulated USDC, long
only, 25% max weight, 15 bps/side all-in, next-open fills. Guardrails: at
least 8 trades, max drawdown ≤ 25%. A prize requires net PnL above house
buy-and-hold (equal-weight all 7 from the first tradable bar) and a top-5
finish in a field of thousands, so both tails matter: a bot that only
protects loses a melt-up edition; a bot that only participates loses a
liquidation edition.

The dev window (136 bars) is a falling market: an −11% equal-weight crash
in the first 25 hours, a bounce, then drift (buy-and-hold −$869 official).
It contains no sustained rally, so participation is tested on a mirrored
copy (close log-returns negated — same volatility and correlation, an
uptrend instead). The final's shape is a **cold-start 72-bar window**: no
warm-up is promised, so the first 12 hours are traded with no momentum
history. Candidates were therefore selected on cold-start 72-bar windows
rolled through both regimes, not on the full 136.

## What the lineage taught

- **Sprint I** (pure trend filter, cash when nothing confirms) beat
  buy-and-hold on dev but starved in melt-ups.
- **Sprint II** added a flat 5% participation floor; mirrored capture rose
  above buy-and-hold, but the flat floor bled into declines.
- **Sprint III** made the floor breadth-scaled (2–7%) with graduated
  confirmed weights: grade-local −$439 vs buy-and-hold −$869, mirrored
  full-window +$1,029. Its cold start, though, was equal-weight — 100%
  invested blind for 12 bars. On cold-72 windows that was its worst leak:
  worst window −$821 (dev regime).
- **Polar Night (this entry)** attacks the cold start and adds the
  washout snapback the dev crash rewarded, and leans the floor down
  (0–5%) because the probe + washout sleeve now provide participation.

## Chosen rule (main.py)

Rebalance every 12 tradable bars:

1. **Probe:** <12 bars of history ⇒ 5% per symbol (35% invested).
2. **Breadth floor:** 0% + 5% × breadth (fraction of symbols with positive
   12-bar momentum); downtrend names (EMA9 < 0.99×EMA36, momentum12 < −2%)
   capped at 1%.
3. **Confirm:** EMA9 > EMA36 and momentum12 > 0; top 4 by raw momentum12
   get 24/22/20/18%.
4. **Washout sleeve:** 24-bar return < −6%, 3-bar return > 0, close above
   EMA9 ⇒ 24%, two deepest washouts only.
5. Targets scaled to ≤99% invested, ≤24.5% per name. Between rebalances,
   a 7% trailing trim back to 3%; 2% deadband; buys topped up one bar
   after sells settle (sell cash does not fund same-reply buys).

## Validation

Simulator validated against the predecessor's published numbers (dev −$395,
mirrored +$1,029 reproduced exactly), then candidates measured on dev +
mirrored, full 136 and cold-72 rolling ×9 (step 8). Full log in
`CANDIDATES.md`.

| Window | Polar Night | Predecessor | Buy-and-hold |
|---|---:|---:|---:|
| Dev full 136 (sim) | **−$62** | −$395 | −$858 |
| Dev first 72 cold | **+$30** | −$273 | −$675 |
| Dev cold-72 mean / beat | **−$52 / 8 of 9** | −$191 / 7 of 9 | — |
| Dev cold-72 worst | **−$203** | −$821 | — |
| Mirrored full 136 | +$838 | **+$1,029** | +$910 |
| Mirrored first 72 cold | +$700 | **+$856** | +$687 |
| Mirrored cold-72 mean / beat | +$159 / **4 of 9** | +$215 / 2 of 9 | — |
| Official grade-local dev | **−$96.58**, 49 trades, 2.59% DD | −$439.24 | −$869.34 |

Stress: at 2× fees grade-local falls to −$143.92 (simulator mirrored
+$736); guardrails still met. A drawdown brake and staged probe resizing
were tested and rejected (see CANDIDATES.md).

Winner-bar set before building: grade-local dev must beat buy-and-hold
(−$869) with a clear margin and improve on the predecessor (−$439)
without surrendering cold-start melt-up participation (mirrored first-72
at or above buy-and-hold's +$687). Result: −$97 (+$773 over buy-and-hold,
+$343 over predecessor), mirrored first-72 +$700. Bar met.

## Known weaknesses (stated plainly)

- **Melt-up from bar one still favours full investment.** Mirrored
  full-136 capture is +$838 vs the predecessor's +$1,029 and buy-and-hold's
  +$910. The probe is a deliberate insurance premium; in a vertical final
  window it costs a paid place.
- **Phase sensitivity.** Cold-72 windows starting 4 bars into the dev
  crash (step-4 roll) include a −$746 window: probe, then a confirmed
  bounce-buy, then the second leg down. Rebalance phase (every 12 bars
  from midnight) is aligned with the dev window's shape; the final also
  starts at midnight UTC, but nothing guarantees the same intraday rhythm.
- **One real regime.** Dev is one falling market; the mirrored window is a
  constructed proxy preserving volatility/correlation but not return
  asymmetry or gap structure. Rolling windows overlap heavily — 9 windows
  is weak evidence, and parameters were selected with dev in view, though
  neighbours of the chosen point move results by tens of dollars, not
  hundreds (CANDIDATES.md).
- **Washout sleeve is crash-shaped.** It fires rarely (only after a >6%
  24-bar drop with reclaim) and contributed most of the dev improvement;
  in a slow bleed with no snapback it buys falling names at 24%.
- **More trades, more fees.** 49 grade-local trades, $48.00 fees; in a
  choppier final window churn cost grows.
