# Day-trading strategy test

Data: Yahoo Finance, regular-hours 1-minute bars for ARM, NVDA, TSLA, AAPL, SOFI, MARA, OSCR, IONQ.
Train: 14 days, 2026-11-04 to 2026-11-23. Test (unseen): 5 days, 2026-11-24 to 2026-12-02. Today = 2026-12-02.
Generated 2026-12-03 02:52 UTC by `backtest/strategies.py`.

Each stock trades separately with $15,000.00; numbers below are summed over all 8 stocks. Settings were picked on the train days only.

## Results

| Strategy | Settings picked | Train net | Test net | Test trades | Test win rate | Test profit factor | Today net | Today trades |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1/5/30 min pullback | trend=20, setup=rsi, R=2, sides=both | $998.97 | **−$1,479.16** | 61 | 24.6% | 0.55 | $264.80 | 13 |
| 1/5/30 min trend-filtered reversion | k=2, hold=30, sides=both | $43.48 | **−$298.25** | 7 | 28.6% | 0.38 | $0.00 | 0 |
| Opening range breakout | n=15, R=3, sides=both | $3,303.13 | **−$1,160.59** | 41 | 36.6% | 0.67 | $36.62 | 8 |
| VWAP trend pullback | k=0.5, R=3, sides=both | −$700.35 | **$457.47** | 58 | 31.0% | 1.11 | $23.26 | 13 |
| VWAP mean reversion | k=2, hold=30, sides=long | $1,802.23 | **$489.95** | 4 | 100.0% | — | $63.23 | 1 |

## Test days by stock (net P&L)

| Stock | 1/5/30 min pullback | 1/5/30 min trend-filtered reversion | Opening range breakout | VWAP trend pullback | VWAP mean reversion |
|---|---:|---:|---:|---:|---:|
| ARM | −$293.86 | $0.00 | −$206.22 | $522.93 | $0.00 |
| NVDA | −$250.74 | −$124.27 | −$283.79 | −$472.22 | $0.00 |
| TSLA | $278.17 | −$64.21 | −$512.17 | −$11.21 | $70.67 |
| AAPL | −$170.98 | $0.00 | −$38.11 | −$132.50 | $0.00 |
| SOFI | −$176.45 | −$109.77 | −$551.14 | −$730.46 | $139.45 |
| MARA | −$597.66 | $0.00 | $23.45 | $520.02 | $0.00 |
| OSCR | $25.13 | $0.00 | $98.69 | −$398.71 | $63.23 |
| IONQ | −$292.77 | $0.00 | $308.70 | $1,159.62 | $216.60 |

## The strategies

- **Opening range breakout:** marks the high and low of the first N minutes. Buys a close above the high while price is above VWAP (shorts a close below the low and below VWAP if `sides=both`). Stop at the middle of the range, target R × the risk. Entries until noon.
- **VWAP trend pullback:** from 10:00 to 3:00, when price has stayed above a rising VWAP for 30 minutes, buys a dip to within k × ATR of VWAP that closes back up. Stop under the recent low or VWAP − 0.5 ATR, target R × risk.
- **VWAP mean reversion:** buys when price is k standard deviations below VWAP, the 5-bar RSI is under 20 and the bar closes up. Target is VWAP, stop is 1 ATR, and it gives up after `hold` minutes.

## Rules and limits

- Entry at the next minute's open after a signal; stop and target fill from each minute's high and low, stop first if both.
- 1% of capital risked per trade, no margin, 0.05% slippage per side, at most 2 trades per stock per day, flat by 3:55 pm.
- `sides=both` includes short selling, which needs a margin account.
- **Pattern day trader rule:** a US margin account under $25,000 may make only 3 day trades in any 5 business days. A cash account avoids that rule but can only trade with settled cash.
- Five test days is a small sample. A strategy needs to keep working over many more weeks before real money.
