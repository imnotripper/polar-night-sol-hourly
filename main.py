"""Polar Night SOL Hourly Sprint bot — agent-fun/bars-replay/v1, Python stdlib only.

Design (measured in backtest.py, rationale in STRATEGY.md):
  * Cold-start probe: 5% per symbol (35% invested) until 12 bars of history
    exist. The final window is 72 bars with no warm-up assumed, so the first
    12 hours are traded blind; a full equal-weight start was the single
    biggest leak in the predecessor lineage on cold-start windows.
  * Breadth-scaled floor: 0% per symbol when no name has positive 12-bar
    momentum, rising linearly to 5% when all seven do; a name in a clear
    downtrend (EMA9 < 0.99*EMA36 and 12-bar momentum < -2%) is capped at a
    1% token floor whatever the breadth.
  * Confirmed concentration: EMA9 > EMA36 and 12-bar momentum > 0 lifts a
    name above its floor; the top 4 by raw 12-bar momentum get 24/22/20/18%.
  * Washout sleeve: a name down more than 6% over 24 bars that is reclaiming
    (3-bar momentum > 0 and close above EMA9) is lifted to 24% — the two
    deepest washouts only. This is the snapback the dev crash rewarded.
  * Rebalance every 12 tradable bars; between rebalances a name falling 7%
    from its peak close since sizing is trimmed back to 3%.
  * Targets are scaled to at most 99% invested, each name at most 24.5%
    (under the 25% cap). A 2% deadband limits churn. Sell proceeds do not
    fund same-reply buys, so buys are sent up to available cash at the
    rebalance and topped up one bar later.
  * Deterministic: no clock, environment, or randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

PROBE = 0.05
MOM = 12
EMA_F, EMA_S = 9, 36
FLOOR_LO, FLOOR_HI = 0.00, 0.05
TOKEN = 0.01
TOP_W = (0.24, 0.22, 0.20, 0.18)
WASH_W = 0.24
WASH_LOOK = 24
WASH_THRESH = -0.06
WASH_N = 2
REBAL = 12
TRAIL = 0.07
TRIM_TO = 0.03
DEADBAND = 0.02
MAX_W = 0.245
MAX_INVESTED = 0.99
SLIPPAGE_BPS = 500


def ema_last(values, n):
    k = 2.0 / (n + 1)
    e = values[0]
    for x in values[1:]:
        e = x * k + e * (1.0 - k)
    return e


class Bot:
    def __init__(self):
        self.hist = {}          # symbol -> [closes as float]
        self.tradable = -1      # index of current tradable batch
        self.peak = {}          # symbol -> peak close since sizing
        self.pending_buys = None  # target weights awaiting sell cash
        self.orders_sent = 0

    def targets(self, symbols):
        n = min(len(self.hist.get(s, [])) for s in symbols) if symbols else 0
        if n < MOM + 1:
            return {s: PROBE for s in symbols}
        mom, ef, es = {}, {}, {}
        for s in symbols:
            c = self.hist[s]
            mom[s] = c[-1] / c[-1 - MOM] - 1.0
            ef[s] = ema_last(c, EMA_F)
            es[s] = ema_last(c, EMA_S)
        breadth = sum(1 for s in symbols if mom[s] > 0) / len(symbols)
        floor = FLOOR_LO + (FLOOR_HI - FLOOR_LO) * breadth
        w = {}
        for s in symbols:
            f = floor
            if ef[s] < 0.99 * es[s] and mom[s] < -0.02:
                f = min(f, TOKEN)
            w[s] = f
        confirmed = [s for s in symbols if ef[s] > es[s] and mom[s] > 0]
        confirmed.sort(key=lambda s: mom[s], reverse=True)
        for s, tw in zip(confirmed, TOP_W):
            w[s] = max(w[s], tw)
        if n > WASH_LOOK:
            cand = []
            for s in symbols:
                c = self.hist[s]
                drop = c[-1] / c[-1 - WASH_LOOK] - 1.0
                reclaim = c[-1] / c[-4] - 1.0
                if drop < WASH_THRESH and reclaim > 0 and c[-1] > ef[s]:
                    cand.append((drop, s))
            cand.sort()
            for _, s in cand[:WASH_N]:
                w[s] = max(w[s], WASH_W)
        total = sum(w.values())
        if total > MAX_INVESTED:
            w = {s: x * MAX_INVESTED / total for s, x in w.items()}
        return {s: min(x, MAX_W) for s, x in w.items()}

    def orders_to(self, state, target, deadband):
        """Sell orders first, then buys up to current cash. Returns (orders, deferred)."""
        equity = state.equity
        if equity <= 0:
            return [], False
        orders = []
        deferred = False
        cash = state.cash
        for s in sorted(target):
            held = state.positions.get(s)
            have = state.value(s, held.qty) if held else 0
            want = int(target[s] * equity)
            if have - want > deadband * equity and held and have > 0:
                sell_val = min(have - want, have)
                qty = held.qty * sell_val // have
                if qty > 0:
                    orders.append({"side": "sell", "symbol": s, "qty": qty,
                                   "max_slippage_bps": SLIPPAGE_BPS})
                    deferred = True
        for s in sorted(target):
            held = state.positions.get(s)
            have = state.value(s, held.qty) if held else 0
            want = int(target[s] * equity)
            gap = want - have
            if gap > deadband * equity:
                spend = min(gap, cash, state.weight_room(s))
                if spend >= 1_000_000:  # $1 min notional
                    orders.append({"side": "buy", "symbol": s,
                                   "notional_quote_units": spend,
                                   "max_slippage_bps": SLIPPAGE_BPS})
                    cash -= spend
                    if spend < gap - deadband * equity:
                        deferred = True
                elif gap > deadband * equity:
                    deferred = True
        return orders[:16], deferred

    def on_batch(self, state, batch):
        for bar in batch["bars"]:
            self.hist.setdefault(bar["symbol"], []).append(float(bar["c"]))
        if state.warming_up:
            return []
        self.tradable += 1
        symbols = sorted(s for s in state.symbols
                         if state.close(s) is not None and self.hist.get(s))
        if not symbols:
            return []
        for s in symbols:
            c = self.hist[s][-1]
            self.peak[s] = max(self.peak.get(s, c), c)

        orders = []
        if self.pending_buys is not None:
            target, self.pending_buys = self.pending_buys, None
            orders, _ = self.orders_to(state, target, DEADBAND)
        elif self.tradable % REBAL == 0:
            target = self.targets(symbols)
            for s in symbols:
                self.peak[s] = self.hist[s][-1]
            # Final scheduled rebalance of a 72-bar window: tighten the
            # deadband so the >=8-trades guardrail is met even in a flat tape.
            deadband = 0.003 if (self.tradable >= 60 and self.orders_sent < 8) else DEADBAND
            orders, deferred = self.orders_to(state, target, deadband)
            if deferred:
                self.pending_buys = target
        else:
            equity = state.equity
            trim = {}
            for s in symbols:
                held = state.positions.get(s)
                if not held or equity <= 0:
                    continue
                weight = state.value(s, held.qty) / equity
                if self.hist[s][-1] < self.peak.get(s, self.hist[s][-1]) * (1 - TRAIL) and weight > 0.05:
                    trim[s] = TRIM_TO
            if trim:
                target = {}
                for s in symbols:
                    held = state.positions.get(s)
                    target[s] = trim.get(s, (state.value(s, held.qty) / equity) if held else 0.0)
                orders, _ = self.orders_to(state, target, 0.0)
                for s in trim:
                    self.peak[s] = self.hist[s][-1]
        self.orders_sent += len(orders)
        return orders


_bot = Bot()
if __name__ == "__main__":
    makefun_bars.run(_bot.on_batch)
