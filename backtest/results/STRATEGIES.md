# Day-trading strategy test

Data: Yahoo Finance, regular-hours 1-minute bars for ARM, NVDA, TSLA, AAPL, SOFI, MARA, OSCR, IONQ.
Train: 14 days, 2026-11-04 to 2026-11-23. Test (unseen): 5 days, 2026-11-24 to 2026-12-02. Today = 2026-12-02.
Generated 2026-12-03 02:24 UTC by `backtest/strategies.py`.

Each stock trades separately with $15,000.00; numbers below are summed over all 8 stocks. Settings were picked on the train days only.

## Results

| Strategy | Settings picked | Train net | Test net | Test trades | Test win rate | Test profit factor | Today net | Today trades |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Opening range breakout | n=15, R=3, sides=both | $3,293.27 | **−$1,193.67** | 41 | 36.6% | 0.66 | $36.27 | 8 |
| VWAP trend pullback | k=0.5, R=3, sides=both | −$705.49 | **$611.39** | 59 | 32.2% | 1.14 | −$381.95 | 13 |
| VWAP mean reversion | k=2, hold=30, sides=long | $1,495.01 | **$489.94** | 4 | 100.0% | — | $63.23 | 1 |

## Test days by stock (net P&L)

| Stock | Opening range breakout | VWAP trend pullback | VWAP mean reversion |
|---|---:|---:|---:|
| ARM | −$208.29 | $522.91 | $0.00 |
| NVDA | −$313.24 | −$493.80 | $0.00 |
| TSLA | −$510.55 | −$193.75 | $70.67 |
| AAPL | −$41.25 | −$58.82 | $0.00 |
| SOFI | −$551.14 | −$460.37 | $139.44 |
| MARA | $23.45 | $519.62 | $0.00 |
| OSCR | $98.69 | −$492.90 | $63.23 |
| IONQ | $308.66 | $1,268.50 | $216.60 |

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
