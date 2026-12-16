"""Protocol smoke test: python3 test_bot.py

Feeds synthetic hello/batch/done lines through main.py as a subprocess and
checks one reply per batch, probe sizing, order shape, and determinism
(two runs byte-identical, as the grader requires).
"""

import json
import subprocess
import sys

SYMS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]


def hello():
    return {
        "type": "hello", "protocol": "agent-fun/bars-replay/v1", "seed": "7",
        "capital": {"quote": "USDC", "quote_scale": 6, "quote_units": "10000000000"},
        "symbols": [{"symbol": s, "qty_scale": 6, "price_scale": 7} for s in SYMS],
        "caps": {"max_open_positions": 10, "max_orders_per_bar": 16, "max_weight_bps": 2500},
        "fees": {"fee_bps": 10, "slippage_bps": 5, "min_notional_quote_units": "1000000"},
        "warmup_bars": 0,
    }


def batch(seq, drift):
    bars = []
    for i, s in enumerate(SYMS):
        price = int(1_000_000_000 * (1 + drift * seq) * (1 + 0.01 * i))
        bars.append({"symbol": s, "t": seq * 3600000, "o": str(price), "h": str(price),
                     "l": str(price), "c": str(price), "o_depth": ["9000000000000"],
                     "c_depth": ["9000000000000"]})
    return {"type": "batch", "seq": seq, "t": seq * 3600000, "bars": bars, "fills": [],
            "account": {"cash_quote_units": "10000000000", "positions": [],
                        "equity_quote_units": "10000000000"}}


def run_once(drift):
    lines = [json.dumps(hello())]
    lines += [json.dumps(batch(i, drift)) for i in range(30)]
    lines.append(json.dumps({"type": "done", "seq": 30,
                              "account": {"cash_quote_units": "10000000000", "positions": [],
                                          "equity_quote_units": "10000000000"}}))
    proc = subprocess.run([sys.executable, "main.py"], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    replies = [json.loads(l) for l in proc.stdout.strip().splitlines()]
    assert len(replies) == 30, len(replies)
    assert [r["seq"] for r in replies] == list(range(30))
    return proc.stdout, replies


def main():
    out1, replies = run_once(0.004)   # rising tape
    out2, _ = run_once(0.004)
    assert out1 == out2, "not deterministic"
    first = replies[0]["orders"]
    assert len(first) == 7 and all(o["side"] == "buy" for o in first), first
    # probe: 5% of $10,000 = $500 = 500,000,000 quote units per symbol
    assert all(o["notional_quote_units"] == "500000000" for o in first), first
    _, down = run_once(-0.004)        # falling tape: still probes, then floors to ~0
    assert len(down[0]["orders"]) == 7
    assert all(o["max_slippage_bps"] == 500 for r in replies for o in r["orders"])
    total_orders = sum(len(r["orders"]) for r in replies)
    assert total_orders >= 8
    print(f"ok: 30 replies, probe 7x$500, deterministic, {total_orders} orders on rising tape")


if __name__ == "__main__":
    main()
