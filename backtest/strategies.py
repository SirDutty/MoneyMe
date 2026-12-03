"""Test three common day-trading strategies on real 1-minute prices.

Method (to avoid fooling ourselves):
  * Data: the last ~29 days of regular-hours 1-minute bars from Yahoo Finance.
  * The most recent 5 trading days (including today once the market has
    closed) are held back as the TEST set. Each strategy's settings are chosen
    using only the earlier TRAIN days, with one setting shared by all stocks.
  * The chosen settings are then run once on the TEST days, which they have
    never seen. Only the TEST numbers say anything about the future.

Trading rules shared by all strategies:
  * Signal on a bar's close, entry at the NEXT bar's open (no peeking).
  * Stops and targets fill intrabar from the bar's high/low; if both are hit in
    the same minute, the stop is assumed to hit first.
  * Risk 1% of capital per trade, no margin (shares capped by cash).
  * 0.05% slippage per side, at most 2 trades per stock per day, flat by 3:55 pm.

Usage:  python backtest/strategies.py            (download from Yahoo)
        python backtest/strategies.py --synthetic (offline smoke test)
"""
import argparse
import datetime as dt
import itertools
import json
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backtest import TICKERS, download, synthetic, wilder_atr  # noqa: E402

CAPITAL, RISK, SLIP = 15_000.0, 0.01, 0.0005
MAX_TRADES_DAY, FLAT_MIN, TEST_DAYS = 2, 385, 5  # minute 385 = 3:55 pm
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


# ---------------------------------------------------------------- per-day prep
def prepare(df):
    """Split into days with the arrays every strategy needs."""
    t = df.index.as_unit("s").asi8
    b5 = t // 300
    g5 = df.groupby(b5).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    atr5 = wilder_atr(g5["high"].to_numpy(), g5["low"].to_numpy(), g5["close"].to_numpy())
    _, j5 = np.unique(b5, return_inverse=True)
    atr_all = atr5[np.clip(j5 - 1, 0, None)]  # last completed 5-minute ATR
    days = []
    for d, g in df.groupby(df.index.date):
        if len(g) < 300:
            continue
        idx = np.searchsorted(df.index, g.index)
        o, h, l, c, v = (g[k].to_numpy() for k in ("open", "high", "low", "close", "volume"))
        tp = (h + l + c) / 3
        cv = np.cumsum(v)
        cv = np.where(cv > 0, cv, 1)
        vwap = np.cumsum(tp * v) / cv
        vsd = np.sqrt(np.maximum(np.cumsum(tp * tp * v) / cv - vwap**2, 0))
        mins = ((g.index.hour * 60 + g.index.minute) - 570).to_numpy()
        days.append({"date": d, "o": o, "h": h, "l": l, "c": c, "vwap": vwap, "vsd": vsd,
                     "atr": atr_all[idx], "m": mins, "rsi": rsi_fast(c, 5)})
    return days


def rsi_fast(c, n):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    dn = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    return 100 - 100 / (1 + up / np.where(dn > 0, dn, 1e-9))


# ---------------------------------------------------------------- strategies
# Each returns, for bar i, None or (side, stop, target, max_hold_minutes).
def orb(D, i, st, p):
    """Opening range breakout: trade a break of the first N minutes' range,
    in the direction VWAP agrees with. Stop at the range midpoint."""
    n = p["n"]
    if D["m"][i] < n or D["m"][i] > 150:  # entries until noon
        return None
    if "orh" not in st:
        st["orh"], st["orl"] = D["h"][:n].max(), D["l"][:n].min()
    c, mid = D["c"][i], (st["orh"] + st["orl"]) / 2
    if c > st["orh"] and c > D["vwap"][i] and not st.get("long_done"):
        st["long_done"] = True
        return 1, mid, None, None
    if p["sides"] == "both" and c < st["orl"] and c < D["vwap"][i] and not st.get("short_done"):
        st["short_done"] = True
        return -1, mid, None, None
    return None


def vwap_pullback(D, i, st, p):
    """Trend day pullback: price has held above (below) a rising (falling)
    VWAP for 30 minutes, dips to VWAP, and the bar closes back in trend."""
    m = D["m"][i]
    if m < 30 or m > 330 or i < 30:
        return None
    c, o, vw, a = D["c"][i], D["o"][i], D["vwap"], D["atr"][i]
    if not a or np.isnan(a):
        return None
    above = (D["c"][i - 30:i] > vw[i - 30:i]).mean()
    if above >= 0.9 and vw[i] > vw[i - 30] and D["l"][i] <= vw[i] + p["k"] * a and c > vw[i] and c > o:
        return 1, min(D["l"][i - 4:i + 1].min(), vw[i] - 0.5 * a), None, None
    if p["sides"] == "both" and above <= 0.1 and vw[i] < vw[i - 30] \
            and D["h"][i] >= vw[i] - p["k"] * a and c < vw[i] and c < o:
        return -1, max(D["h"][i - 4:i + 1].max(), vw[i] + 0.5 * a), None, None
    return None


def vwap_revert(D, i, st, p):
    """Mean reversion: price stretched k standard deviations from VWAP with
    a washed-out 5-bar RSI turns back; target is VWAP, time stop applies."""
    m = D["m"][i]
    if m < 30 or m > 360:
        return None
    c, vw, sd, a = D["c"][i], D["vwap"][i], D["vsd"][i], D["atr"][i]
    if not a or np.isnan(a) or sd <= 0:
        return None
    if c < vw - p["k"] * sd and D["rsi"][i] < 20 and c > D["o"][i]:
        return 1, c - a, vw, p["hold"]
    if p["sides"] == "both" and c > vw + p["k"] * sd and D["rsi"][i] > 80 and c < D["o"][i]:
        return -1, c + a, vw, p["hold"]
    return None


STRATS = {
    "Opening range breakout": (orb, {"n": [5, 15, 30], "R": [1.5, 2, 3], "sides": ["long", "both"]}),
    "VWAP trend pullback": (vwap_pullback, {"k": [0.1, 0.25, 0.5], "R": [1.5, 2, 3], "sides": ["long", "both"]}),
    "VWAP mean reversion": (vwap_revert, {"k": [2, 2.5, 3], "hold": [30, 60], "R": [0], "sides": ["long", "both"]}),
}


# ---------------------------------------------------------------- execution
def run_day(D, fn, p):
    trades, st, pos, n = [], {}, None, 0
    N = len(D["c"])
    for i in range(N):
        if pos:
            s, h, l = pos["side"], D["h"][i], D["l"][i]
            px, why = None, None
            if (s == 1 and l <= pos["stop"]) or (s == -1 and h >= pos["stop"]):
                px = min(D["o"][i], pos["stop"]) if s == 1 else max(D["o"][i], pos["stop"])
                why = "stop"
            elif pos["target"] is not None and ((s == 1 and h >= pos["target"]) or (s == -1 and l <= pos["target"])):
                px, why = pos["target"], "target"
            elif pos["hold"] and i - pos["i"] >= pos["hold"]:
                px, why = D["c"][i], "time"
            elif D["m"][i] >= FLAT_MIN or i == N - 1:
                px, why = D["c"][i], "end of day"
            if px is not None:
                fill = px * (1 - SLIP * s)
                trades.append({"date": str(D["date"]), "side": "long" if s == 1 else "short",
                               "entry": round(pos["entry"], 4), "exit": round(fill, 4), "qty": pos["qty"],
                               "pnl": round(pos["qty"] * (fill - pos["entry"]) * s, 2), "why": why})
                pos = None
            continue
        if n >= MAX_TRADES_DAY or i + 1 >= N or D["m"][i] >= FLAT_MIN - 5:
            continue
        sig = fn(D, i, st, p)
        if not sig:
            continue
        side, stop, target, hold = sig
        entry = D["o"][i + 1] * (1 + SLIP * side)
        risk = (entry - stop) * side
        if risk <= entry * 0.0005:  # stop already passed or too tight to be real
            continue
        if target is None:
            target = entry + side * p["R"] * risk
        elif (target - entry) * side <= 0:
            continue
        qty = int(min(CAPITAL * RISK / risk, CAPITAL / entry))
        if qty < 1:
            continue
        pos = {"side": side, "entry": entry, "stop": stop, "target": target, "hold": hold, "qty": qty, "i": i + 1}
        n += 1
    return trades


def evaluate(days_by_tk, fn, p, which):
    out = []
    for tk, days in days_by_tk.items():
        for D in which(days):
            for t in run_day(D, fn, p):
                out.append({"stock": tk, **t})
    return out


def summarize(tr):
    pnl = np.array([t["pnl"] for t in tr]) if tr else np.zeros(0)
    w, ls = pnl[pnl > 0], pnl[pnl <= 0]
    return {"trades": len(pnl), "net": round(float(pnl.sum()), 2),
            "win_rate": round(len(w) / len(pnl) * 100, 1) if len(pnl) else None,
            "profit_factor": round(float(w.sum() / -ls.sum()), 2) if len(ls) and ls.sum() < 0 else None,
            "avg_trade": round(float(pnl.mean()), 2) if len(pnl) else None}


# ---------------------------------------------------------------- report
def money(v):
    return ("−$" if v < 0 else "$") + f"{abs(v):,.2f}"


def pstr(p):
    return ", ".join(f"{k}={v}" for k, v in p.items() if not (k == "R" and v == 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    days_by_tk = {}
    for tk in TICKERS:
        try:
            df = synthetic(tk) if args.synthetic else download(tk)
        except Exception as ex:
            print(f"{tk}: download failed: {ex}", file=sys.stderr)
            df = None
        if df is not None and len(df) > 2000:
            days_by_tk[tk] = prepare(df)
    if not days_by_tk:
        sys.exit("No data.")
    all_days = sorted({D["date"] for ds in days_by_tk.values() for D in ds})
    test_set = set(all_days[-TEST_DAYS:])
    today = all_days[-1]
    train = lambda ds: [D for D in ds if D["date"] not in test_set]
    test = lambda ds: [D for D in ds if D["date"] in test_set]
    only_today = lambda ds: [D for D in ds if D["date"] == today]

    results, all_test_trades = {}, []
    for name, (fn, grid) in STRATS.items():
        best = None
        for combo in itertools.product(*grid.values()):
            p = dict(zip(grid, combo))
            s = summarize(evaluate(days_by_tk, fn, p, train))
            if best is None or s["net"] > best[1]["net"]:
                best = (p, s)
        p = best[0]
        tt = evaluate(days_by_tk, fn, p, test)
        td = [t for t in tt if t["date"] == str(today)]
        per_stock = {tk: summarize([t for t in tt if t["stock"] == tk]) for tk in days_by_tk}
        results[name] = {"params": p, "train": best[1], "test": summarize(tt), "today": summarize(td),
                         "test_by_stock": per_stock}
        all_test_trades += [{"strategy": name, **t} for t in tt]
        print(f"{name}: {pstr(p)} | train {money(best[1]['net'])} | test {money(results[name]['test']['net'])}"
              f" | today {money(results[name]['today']['net'])}")

    src = "synthetic test data (NOT real prices)" if args.synthetic else "Yahoo Finance"
    ntr = len(all_days) - len(test_set)
    L = ["# Day-trading strategy test", "",
         f"Data: {src}, regular-hours 1-minute bars for {', '.join(days_by_tk)}.",
         f"Train: {ntr} days, {all_days[0]} to {all_days[ntr - 1]}. "
         f"Test (unseen): {TEST_DAYS} days, {all_days[ntr]} to {today}. Today = {today}.",
         f"Generated {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC by `backtest/strategies.py`.", "",
         f"Each stock trades separately with {money(CAPITAL)}; numbers below are summed over all "
         f"{len(days_by_tk)} stocks. Settings were picked on the train days only.", "",
         "## Results", "",
         "| Strategy | Settings picked | Train net | Test net | Test trades | Test win rate | Test profit factor | Today net | Today trades |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, r in results.items():
        te, tdy = r["test"], r["today"]
        L.append(f"| {name} | {pstr(r['params'])} | {money(r['train']['net'])} | **{money(te['net'])}** | {te['trades']} "
                 f"| {te['win_rate'] if te['win_rate'] is not None else '—'}% | {te['profit_factor'] or '—'} "
                 f"| {money(tdy['net'])} | {tdy['trades']} |")
    L += ["", "## Test days by stock (net P&L)", "",
          "| Stock | " + " | ".join(results) + " |", "|---|" + "---:|" * len(results)]
    for tk in days_by_tk:
        L.append(f"| {tk} | " + " | ".join(money(results[n]["test_by_stock"][tk]["net"]) for n in results) + " |")
    L += ["", "## The strategies", "",
          "- **Opening range breakout:** marks the high and low of the first N minutes. Buys a close above the high "
          "while price is above VWAP (shorts a close below the low and below VWAP if `sides=both`). "
          "Stop at the middle of the range, target R × the risk. Entries until noon.",
          "- **VWAP trend pullback:** from 10:00 to 3:00, when price has stayed above a rising VWAP for 30 minutes, "
          "buys a dip to within k × ATR of VWAP that closes back up. Stop under the recent low or VWAP − 0.5 ATR, "
          "target R × risk.",
          "- **VWAP mean reversion:** buys when price is k standard deviations below VWAP, the 5-bar RSI is under 20 "
          "and the bar closes up. Target is VWAP, stop is 1 ATR, and it gives up after `hold` minutes.",
          "", "## Rules and limits", "",
          "- Entry at the next minute's open after a signal; stop and target fill from each minute's high and low, stop first if both.",
          "- 1% of capital risked per trade, no margin, 0.05% slippage per side, at most 2 trades per stock per day, flat by 3:55 pm.",
          "- `sides=both` includes short selling, which needs a margin account.",
          "- **Pattern day trader rule:** a US margin account under $25,000 may make only 3 day trades in any 5 business days. "
          "A cash account avoids that rule but can only trade with settled cash.",
          "- Five test days is a small sample. A strategy needs to keep working over many more weeks before real money.", ""]
    with open(os.path.join(OUT, "STRATEGIES.md"), "w") as f:
        f.write("\n".join(L))
    with open(os.path.join(OUT, "strategies.json"), "w") as f:
        json.dump({k: {kk: vv for kk, vv in v.items()} for k, v in results.items()} | {"_source": src, "_today": str(today)},
                  f, indent=2, default=str)
    pd.DataFrame(all_test_trades).to_csv(os.path.join(OUT, "strategy_test_trades.csv"), index=False)
    print("Wrote", os.path.join(OUT, "STRATEGIES.md"))


if __name__ == "__main__":
    main()
