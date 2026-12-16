"""Local simulator: python3 backtest.py <kit-dir>

Next-open fills, 15 bps/side (10 fee + 5 slippage), flatten at the end.
Compares this bot's rule, the predecessor rule (equal-weight cold start,
2-7% floor, EMA12/48, no washout sleeve) and buy-and-hold on:
  * the kit dev window (136 bars, a falling market),
  * a mirrored copy (close log-returns negated: a melt-up proxy),
  * cold-start 72-bar windows (the final window's shape: 72 bars, no
    warm-up) rolled every 8 bars through both.
The simulator was validated by reproducing the predecessor's published
numbers exactly (dev -$395, mirrored +$1,029) before any candidate was
measured with it. The official number is the kit's grade-local.
"""

import gzip
import json
import math
import os
import sys

SYMS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
FEE = 0.0015


def load(kit, mirror=False):
    data = {}
    for s in SYMS:
        path = os.path.join(kit, "dataset", "bars", s + ".ndjson.gz")
        rows = [json.loads(l) for l in gzip.open(path, "rt")]
        o = [float(r["o"]) for r in rows]
        c = [float(r["c"]) for r in rows]
        if mirror:
            c = [c[0] * (c[0] / x) for x in c]
            o = [c[0]] + c[:-1]
        data[s] = (o, c)
    return data


def ema_last(values, n):
    k = 2.0 / (n + 1)
    e = values[0]
    for x in values[1:]:
        e = x * k + e * (1.0 - k)
    return e


class Rule:
    def __init__(self, probe, floor_lo, floor_hi, ema_f, ema_s, wash):
        self.probe, self.floor_lo, self.floor_hi = probe, floor_lo, floor_hi
        self.ema_f, self.ema_s, self.wash = ema_f, ema_s, wash


POLAR = Rule(0.05, 0.00, 0.05, 9, 36, 0.24)
PREDECESSOR = Rule(1 / 7, 0.02, 0.07, 12, 48, 0.0)


def targets(rule, hist, t):
    if t < 12:
        return {s: rule.probe for s in SYMS}
    mom, ef, es = {}, {}, {}
    for s in SYMS:
        c = hist[s]
        mom[s] = c[t] / c[t - 12] - 1
        ef[s] = ema_last(c[: t + 1], rule.ema_f)
        es[s] = ema_last(c[: t + 1], rule.ema_s)
    breadth = sum(1 for s in SYMS if mom[s] > 0) / len(SYMS)
    floor = rule.floor_lo + (rule.floor_hi - rule.floor_lo) * breadth
    w = {}
    for s in SYMS:
        f = floor
        if ef[s] < 0.99 * es[s] and mom[s] < -0.02:
            f = min(f, 0.01)
        w[s] = f
    confirmed = sorted((s for s in SYMS if ef[s] > es[s] and mom[s] > 0),
                       key=lambda s: mom[s], reverse=True)
    for s, tw in zip(confirmed, (0.24, 0.22, 0.20, 0.18)):
        w[s] = max(w[s], tw)
    if rule.wash and t > 24:
        cand = []
        for s in SYMS:
            c = hist[s]
            drop = c[t] / c[t - 24] - 1
            if drop < -0.06 and c[t] / c[t - 3] > 1 and c[t] > ef[s]:
                cand.append((drop, s))
        for _, s in sorted(cand)[:2]:
            w[s] = max(w[s], rule.wash)
    total = sum(w.values())
    if total > 0.99:
        w = {s: x * 0.99 / total for s, x in w.items()}
    return {s: min(x, 0.245) for s, x in w.items()}


def run(rule, data, start, length, fee=FEE, want_curve=False):
    cash, pos, peak, hist = 10000.0, {s: 0.0 for s in SYMS}, {}, {s: [] for s in SYMS}
    pending, trades, curve = None, 0, []
    for i in range(length):
        t = start + i
        if pending is not None:
            eq = cash + sum(pos[s] * data[s][0][t] for s in SYMS)
            for s in SYMS:
                want, have = pending[s] * eq, pos[s] * data[s][0][t]
                if have - want > 0.02 * eq and have > 0:
                    sell = min(have - want, have)
                    pos[s] -= sell / data[s][0][t]
                    cash += sell * (1 - fee)
                    trades += 1
            for s in SYMS:
                want, have = pending[s] * eq, pos[s] * data[s][0][t]
                if want - have > 0.02 * eq:
                    spend = min(want - have, cash)
                    if spend > 1:
                        pos[s] += spend * (1 - fee) / data[s][0][t]
                        cash -= spend
                        trades += 1
                        peak[s] = data[s][1][t]
            pending = None
        for s in SYMS:
            hist[s].append(data[s][1][t])
        eq = cash + sum(pos[s] * data[s][1][t] for s in SYMS)
        curve.append(eq)
        if i == length - 1:
            break
        cur_w = {s: (pos[s] * hist[s][-1] / eq if eq else 0) for s in SYMS}
        for s in SYMS:
            if pos[s] > 0:
                peak[s] = max(peak.get(s, hist[s][-1]), hist[s][-1])
        if i % 12 == 0:
            pending = targets(rule, hist, i)
            for s in SYMS:
                peak[s] = hist[s][-1]
        else:
            trim = {s: 0.03 for s in SYMS
                    if pos[s] > 0 and hist[s][-1] < peak.get(s, hist[s][-1]) * 0.93
                    and cur_w[s] > 0.05}
            if trim:
                pending = {s: trim.get(s, cur_w[s]) for s in SYMS}
    end = cash + sum(pos[s] * data[s][1][start + length - 1] * (1 - fee) for s in SYMS)
    peak_eq, dd = 10000.0, 0.0
    for e in curve:
        peak_eq = max(peak_eq, e)
        dd = max(dd, 1 - e / peak_eq)
    if want_curve:
        return end - 10000.0, trades, dd, curve
    return end - 10000.0, trades, dd


def buy_hold(data, start, length, fee=FEE):
    pnl = 0.0
    for s in SYMS:
        spend = 10000.0 / 7
        qty = spend * (1 - fee) / data[s][0][start + 1]
        pnl += qty * data[s][1][start + length - 1] * (1 - fee) - spend
    return pnl


def main():
    kit = sys.argv[1] if len(sys.argv) > 1 else "."
    for name, mirror in [("dev (falling)", False), ("mirrored (melt-up proxy)", True)]:
        data = load(kit, mirror)
        print(f"== {name} ==")
        for label, rule in [("polar-night", POLAR), ("predecessor", PREDECESSOR)]:
            pnl, trades, dd = run(rule, data, 0, 136)
            rolls = [run(rule, data, a, 72)[0] for a in range(0, 65, 8)]
            bhs = [buy_hold(data, a, 72) for a in range(0, 65, 8)]
            beat = sum(1 for r, b in zip(rolls, bhs) if r > b)
            print(f"{label:12s} full136 {pnl:+8.0f} ({trades} trades, DD {dd:.1%})  "
                  f"first72 {run(rule, data, 0, 72)[0]:+7.0f}  "
                  f"cold72 mean {sum(rolls)/len(rolls):+7.0f} beat B&H {beat}/9 "
                  f"best {max(rolls):+7.0f} worst {min(rolls):+7.0f}")
        print(f"{'buy-and-hold':12s} full136 {buy_hold(data, 0, 136):+8.0f}  "
              f"first72 {buy_hold(data, 0, 72):+7.0f}")
    print("stress: polar-night at 2x fees, dev/mirrored full136:",
          f"{run(POLAR, load(kit), 0, 136, 0.003)[0]:+.0f} /",
          f"{run(POLAR, load(kit, True), 0, 136, 0.003)[0]:+.0f}")


if __name__ == "__main__":
    main()
