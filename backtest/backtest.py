"""Backtest the Signal Desk rules on real 1-minute prices.

Downloads up to the last ~29 days of regular-hours 1-minute bars from Yahoo
Finance (the most 1-minute history Yahoo serves), runs the same scoring and
trade rules as index.html, and writes a report to backtest/results/.

Differences from the app, all stated in the report:
  * No news component (no historical headlines), so the composite score is
    technicals only.
  * Positions are closed at the last minute of each trading day, since the
    rules are built for day trading and holding overnight adds gap risk.
  * 5 and 15 minute indicators are computed from completed bars plus the
    partly formed current bar, as the app does live.

Usage:  python backtest/backtest.py            (download from Yahoo)
        python backtest/backtest.py --synthetic (offline smoke test)
"""
import argparse
import datetime as dt
import json
import math
import os
import sys
import zlib

import numpy as np
import pandas as pd

TICKERS = ["ARM", "NVDA", "TSLA", "AAPL", "SOFI", "MARA", "OSCR", "IONQ"]
CAPITAL = 15_000.0
ENTRY, EXIT = 30.0, -20.0
RISK, STOP_ATR, TARGET_ATR, TRAIL_START, TRAIL_ATR = 0.01, 1.5, 2.5, 1.0, 1.2
COOLDOWN = 3
SLIPPAGES = {"app (0.01% per side)": 0.0001, "realistic (0.05% per side)": 0.0005}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


# ---------------------------------------------------------------- data
def download(ticker):
    import yfinance as yf

    end = dt.datetime.now(dt.timezone.utc)
    start = end - dt.timedelta(days=29)
    parts, s = [], start
    while s < end:
        e = min(s + dt.timedelta(days=7), end)
        df = yf.Ticker(ticker).history(start=s, end=e, interval="1m", prepost=False, auto_adjust=False)
        if len(df):
            parts.append(df)
        s = e
    if not parts:
        return None
    df = pd.concat(parts)
    df = df[~df.index.duplicated()].sort_index()
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df.index = df.index.tz_convert("America/New_York")
    df = df.between_time("09:30", "15:59")
    return df


def synthetic(ticker, days=20, seed=1):
    rng = np.random.default_rng(seed + zlib.crc32(ticker.encode()))
    idx = []
    d = pd.Timestamp("2026-11-02", tz="America/New_York")
    while len(idx) < days * 390:
        if d.weekday() < 5:
            idx += list(pd.date_range(d + pd.Timedelta("9h30min"), periods=390, freq="1min"))
        d += pd.Timedelta("1D")
    n = len(idx)
    sig = 0.6 / math.sqrt(252 * 390)
    r = rng.normal(0, sig, n) + np.repeat(rng.choice([-1, 0, 0, 1], n // 60 + 1), 60)[:n] * 0.13 * sig
    c = 50 * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, sig / 2, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, sig / 2, n)))
    v = rng.lognormal(8, 0.6, n)
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": v}, index=pd.DatetimeIndex(idx))


# ---------------------------------------------------------------- indicators
def ema_arr(a, n):
    k = 2 / (n + 1)
    out = np.empty_like(a)
    e = a[0]
    for i, x in enumerate(a):
        e = x if i == 0 else x * k + e * (1 - k)
        out[i] = e
    return out


def wilder_rsi_state(c, n=14):
    """Average gain and loss after each completed bar (NaN until bar n)."""
    g = np.full(len(c), np.nan)
    l = np.full(len(c), np.nan)
    ga = la = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        up, dn = max(d, 0.0), max(-d, 0.0)
        if i <= n:
            ga += up / n
            la += dn / n
        else:
            ga = (ga * (n - 1) + up) / n
            la = (la * (n - 1) + dn) / n
        if i >= n:
            g[i], l[i] = ga, la
    return g, l


def wilder_atr(h, l, c, n=14):
    out = np.full(len(c), np.nan)
    a = None
    for i in range(1, len(c)):
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        a = tr if a is None else (a * (n - 1) + tr) / n
        out[i] = a
    return out


def frame_scores(df, minutes, vwap):
    """Score every 1-minute bar on a `minutes` timeframe, using completed
    frame bars plus the partly formed current one (as the live app does)."""
    t = df.index.as_unit("s").asi8
    bucket = t // (minutes * 60)
    ub, j = np.unique(bucket, return_inverse=True)
    C = df["close"].groupby(bucket).last().to_numpy()
    c = df["close"].to_numpy()
    p = j - 1  # last completed frame bar
    ok = p >= 50

    pp = np.clip(p, 0, None)
    k = lambda n: 2 / (n + 1)
    E = {n: ema_arr(C, n) for n in (9, 21, 12, 26)}
    e = {n: k(n) * c + (1 - k(n)) * E[n][pp] for n in E}
    M = E[12] - E[26]
    SIG = ema_arr(M, 9)
    HIST = M - SIG
    m = e[12] - e[26]
    sg = k(9) * m + (1 - k(9)) * SIG[pp]
    h, hp = m - sg, HIST[pp]

    G, L = wilder_rsi_state(C)
    d = c - C[pp]
    g = (G[pp] * 13 + np.maximum(d, 0)) / 14
    lo = (L[pp] * 13 + np.maximum(-d, 0)) / 14
    rsi = 100 - 100 / (1 + g / np.where(lo > 0, lo, 1e-9))

    cs, qs = np.r_[0, np.cumsum(C)], np.r_[0, np.cumsum(C * C)]
    a0 = np.clip(pp - 18, 0, None)
    S, Q = cs[pp + 1] - cs[a0], qs[pp + 1] - qs[a0]
    mean = (S + c) / 20
    sd = np.sqrt(np.maximum((Q + c * c) / 20 - mean**2, 0))
    z = (c - mean) / np.where(sd > 0, sd, 1e-9)

    lr = np.r_[0, np.diff(np.log(C))]
    rstd = pd.Series(lr).rolling(50, min_periods=10).std(ddof=0).to_numpy()
    mz = np.log(c / C[np.clip(pp - 9, 0, None)]) / (np.where(rstd[pp] > 0, rstd[pp], 1e-9) * math.sqrt(10))

    parts = {
        "trend": np.where(e[9] > e[21], 25, -25),
        "macd": np.where(h > 0, 15, -15) + np.where(h > hp, 8, -8),
        "rsi": np.where(rsi < 30, 18, np.where(rsi > 70, -18, np.clip((rsi - 50) * 0.6, -12, 12))),
        "band": np.where(z < -2, 14, np.where(z > 2, -14, 0)),
        "mom": np.clip(mz * 6, -14, 14),
        "vwap": np.where(c > vwap, 10, -10),
    }
    score = np.clip(sum(parts.values()), -100, 100)
    return np.where(ok, score, np.nan)


def analyze(df):
    day = df.index.date
    tp = (df["high"] + df["low"] + df["close"]) / 3
    pv = (tp * df["volume"]).groupby(day).cumsum()
    vv = df["volume"].groupby(day).cumsum()
    vwap = (pv / vv.replace(0, np.nan)).fillna(df["close"]).to_numpy()
    s1, s5, s15 = (frame_scores(df, m, vwap) for m in (1, 5, 15))
    comp = np.clip(0.25 * s1 + 0.4 * s5 + 0.35 * s15, -100, 100)

    t = df.index.as_unit("s").asi8
    b5 = t // 300
    g5 = df.groupby(b5).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    atr5 = wilder_atr(g5["high"].to_numpy(), g5["low"].to_numpy(), g5["close"].to_numpy())
    _, j5 = np.unique(b5, return_inverse=True)
    atr = atr5[np.clip(j5 - 1, 0, None)]
    return comp, s1, atr


# ---------------------------------------------------------------- engine
def run(df, comp, s1, atr, slip):
    c = df["close"].to_numpy()
    days = np.array(df.index.date)
    last_of_day = np.r_[days[1:] != days[:-1], True]
    cash, pos, cool = CAPITAL, None, 0
    trades, eq = [], []
    for i in range(len(c)):
        px = c[i]
        if pos:
            pos["peak"] = max(pos["peak"], px)
            if pos["peak"] > pos["entry"] + pos["atr"] * TRAIL_START:
                pos["stop"] = max(pos["stop"], pos["peak"] - TRAIL_ATR * pos["atr"])
            why = None
            if px <= pos["stop"]:
                why = "trailing stop" if pos["stop"] > pos["entry"] else "stop loss"
            elif px >= pos["target"]:
                why = "target"
            elif comp[i] <= EXIT:
                why = "signal flipped"
            elif last_of_day[i]:
                why = "end of day"
            if why:
                fill = px * (1 - slip)
                cash += pos["qty"] * fill
                trades.append({"in": str(pos["t"]), "out": str(df.index[i]), "qty": pos["qty"],
                               "entry": round(pos["entry"], 4), "exit": round(fill, 4),
                               "pnl": round(pos["qty"] * (fill - pos["entry"]), 2), "why": why})
                pos, cool = None, COOLDOWN
        elif cool > 0:
            cool -= 1
        elif not last_of_day[i] and not np.isnan(comp[i]) and not np.isnan(atr[i]) and atr[i] > 0 \
                and comp[i] >= ENTRY and s1[i] > 0:
            fill = px * (1 + slip)
            stop_d = STOP_ATR * atr[i]
            qty = max(1, min(int(CAPITAL * RISK / stop_d), int(cash * 0.98 / fill)))
            if qty * fill <= cash:
                cash -= qty * fill
                pos = {"qty": qty, "entry": fill, "t": df.index[i], "stop": fill - stop_d,
                       "target": fill + TARGET_ATR * atr[i], "peak": fill, "atr": atr[i]}
        eq.append(cash + (pos["qty"] * px if pos else 0))
    return trades, np.array(eq)


def stats(trades, eq, df):
    pnl = np.array([t["pnl"] for t in trades]) if trades else np.array([])
    wins, losses = pnl[pnl > 0], pnl[pnl <= 0]
    peak = np.maximum.accumulate(eq) if len(eq) else np.array([CAPITAL])
    c = df["close"].to_numpy()
    days = sorted(set(df.index.date))
    return {
        "trades": len(trades),
        "win_rate": round(len(wins) / len(pnl) * 100, 1) if len(pnl) else None,
        "net": round(float(pnl.sum()), 2),
        "return_pct": round(float(pnl.sum()) / CAPITAL * 100, 2),
        "avg_win": round(float(wins.mean()), 2) if len(wins) else None,
        "avg_loss": round(float(losses.mean()), 2) if len(losses) else None,
        "profit_factor": round(float(wins.sum() / -losses.sum()), 2) if len(losses) and losses.sum() < 0 else None,
        "max_drawdown": round(float((peak - eq).max()), 2) if len(eq) else 0.0,
        "buy_hold_pct": round((c[-1] / c[0] - 1) * 100, 2),
        "days": len(days),
        "first_day": str(days[0]),
        "last_day": str(days[-1]),
    }


# ---------------------------------------------------------------- report
def money(v):
    return ("−$" if v < 0 else "$") + f"{abs(v):,.2f}"


def report(res, source):
    lines = ["# Backtest report", ""]
    any_t = next(iter(res.values()))
    first = min(r["stats"][next(iter(SLIPPAGES))]["first_day"] for r in res.values())
    last = max(r["stats"][next(iter(SLIPPAGES))]["last_day"] for r in res.values())
    for name in SLIPPAGES:
        tot = sum(r["stats"][name]["net"] for r in res.values())
        n = sum(r["stats"][name]["trades"] for r in res.values())
        lines.append(f"- **{name}:** {n} trades, net {money(tot)} across {len(res)} stocks "
                     f"({money(CAPITAL)} paper capital each).")
    lines += ["", f"Data: {source}, regular-hours 1-minute bars, {first} to {last}.",
              f"Generated {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC by `backtest/backtest.py`.", ""]
    for name in SLIPPAGES:
        lines += [f"## Results with {name} trading costs", "",
                  "| Stock | Days | Trades | Win rate | Net P&L | Return | Profit factor | Max drawdown | Buy and hold |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for tk, r in res.items():
            s = r["stats"][name]
            wr = f"{s['win_rate']}%" if s["win_rate"] is not None else "—"
            pf = s["profit_factor"] if s["profit_factor"] is not None else "—"
            lines.append(f"| {tk} | {s['days']} | {s['trades']} | {wr} | {money(s['net'])} | {s['return_pct']:+.2f}% "
                         f"| {pf} | {money(-s['max_drawdown']) if s['max_drawdown'] else '$0.00'} | {s['buy_hold_pct']:+.2f}% |")
        lines.append("")
    lines += ["## How exits happened (realistic costs)", "",
              "| Stock | Target | Trailing stop | Stop loss | Signal flipped | End of day |", "|---|---:|---:|---:|---:|---:|"]
    real = list(SLIPPAGES)[-1]
    for tk, r in res.items():
        w = [t["why"] for t in r["trades"][real]]
        lines.append(f"| {tk} | " + " | ".join(str(w.count(x)) for x in
                     ["target", "trailing stop", "stop loss", "signal flipped", "end of day"]) + " |")
    lines += ["", "## What this test does and doesn't cover", "",
              "- Same entry, sizing and exit rules as the app: buy at a composite score of +30 or more with the "
              "1-minute score positive; risk 1% of capital with a stop 1.5 × the 5-minute ATR; trailing stop once "
              "up 1 × ATR; target at 2.5 × ATR; exit if the score falls to −20.",
              "- **No news input.** Historical headlines aren't available, so scores are technicals only.",
              "- **Positions close at 3:59 pm** every day. The app doesn't do this, but it's how day traders avoid overnight gaps.",
              "- Fills are at the 1-minute close plus the stated slippage. Real fills on fast moves can be worse.",
              "- About a month of data is a small sample. A good or bad month can be luck. "
              "Treat this as a first check, not proof.", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    res, failed = {}, []
    for tk in TICKERS:
        try:
            df = synthetic(tk) if args.synthetic else download(tk)
        except Exception as ex:  # keep going if one ticker fails
            print(f"{tk}: download failed: {ex}", file=sys.stderr)
            df = None
        if df is None or len(df) < 2000:
            failed.append(tk)
            continue
        comp, s1, atr = analyze(df)
        r = {"stats": {}, "trades": {}}
        for name, slip in SLIPPAGES.items():
            trades, eq = run(df, comp, s1, atr, slip)
            r["stats"][name], r["trades"][name] = stats(trades, eq, df), trades
        res[tk] = r
        s = r["stats"][list(SLIPPAGES)[-1]]
        print(f"{tk}: {len(df)} bars, {s['trades']} trades, net {money(s['net'])}, buy&hold {s['buy_hold_pct']:+.2f}%")
    if not res:
        sys.exit("No data downloaded for any ticker.")
    source = "synthetic test data (NOT real prices)" if args.synthetic else "Yahoo Finance"
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump({tk: r["stats"] for tk, r in res.items()} | {"_failed": failed, "_source": source}, f, indent=2)
    rows = [dict(stock=tk, costs=name, **t) for tk, r in res.items() for name, ts in r["trades"].items() for t in ts]
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "trades.csv"), index=False)
    md = report(res, source)
    if failed:
        md = md.replace("\n\nData:", f"\n\nNo data for: {', '.join(failed)}.\n\nData:", 1)
    with open(os.path.join(OUT, "REPORT.md"), "w") as f:
        f.write(md)
    print(f"Wrote {OUT}/REPORT.md")


if __name__ == "__main__":
    main()
