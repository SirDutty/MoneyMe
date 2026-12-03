# Backtest report

- **app (0.01% per side):** 601 trades, net −$3,863.90 across 8 stocks ($15,000.00 paper capital each).
- **realistic (0.05% per side):** 598 trades, net −$10,972.92 across 8 stocks ($15,000.00 paper capital each).

Data: Yahoo Finance, regular-hours 1-minute bars, 2026-11-04 to 2026-12-02.
Generated 2026-12-03 02:52 UTC by `backtest/backtest.py`.

## Results with app (0.01% per side) trading costs

| Stock | Days | Trades | Win rate | Net P&L | Return | Profit factor | Max drawdown | Buy and hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ARM | 20 | 74 | 44.6% | $341.31 | +2.28% | 1.08 | −$1,007.94 | -14.38% |
| NVDA | 20 | 54 | 37.0% | −$1,293.60 | -8.62% | 0.64 | −$1,963.20 | -25.84% |
| TSLA | 20 | 92 | 38.0% | $66.62 | +0.44% | 1.02 | −$1,648.30 | +11.68% |
| AAPL | 20 | 85 | 32.9% | −$872.37 | -5.82% | 0.59 | −$908.78 | +2.64% |
| SOFI | 20 | 63 | 30.2% | −$1,516.87 | -10.11% | 0.6 | −$2,135.15 | -19.33% |
| MARA | 20 | 78 | 44.9% | $708.25 | +4.72% | 1.16 | −$1,080.46 | -6.72% |
| OSCR | 20 | 75 | 32.0% | −$914.73 | -6.10% | 0.79 | −$2,011.69 | -29.08% |
| IONQ | 20 | 80 | 37.5% | −$382.51 | -2.55% | 0.93 | −$2,604.30 | -4.70% |

## Results with realistic (0.05% per side) trading costs

| Stock | Days | Trades | Win rate | Net P&L | Return | Profit factor | Max drawdown | Buy and hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ARM | 20 | 74 | 40.5% | −$694.47 | -4.63% | 0.85 | −$1,182.64 | -14.38% |
| NVDA | 20 | 53 | 37.7% | −$1,990.87 | -13.27% | 0.48 | −$2,448.68 | -25.84% |
| TSLA | 20 | 93 | 32.3% | −$1,172.82 | -7.82% | 0.72 | −$2,242.40 | +11.68% |
| AAPL | 20 | 83 | 27.7% | −$1,937.09 | -12.91% | 0.28 | −$1,957.53 | +2.64% |
| SOFI | 20 | 64 | 26.6% | −$2,200.83 | -14.67% | 0.48 | −$2,420.50 | -19.33% |
| MARA | 20 | 77 | 42.9% | −$224.69 | -1.50% | 0.95 | −$1,511.93 | -6.72% |
| OSCR | 20 | 74 | 32.4% | −$1,645.21 | -10.97% | 0.66 | −$2,559.55 | -29.08% |
| IONQ | 20 | 80 | 35.0% | −$1,106.94 | -7.38% | 0.82 | −$2,928.25 | -4.70% |

## How exits happened (realistic costs)

| Stock | Target | Trailing stop | Stop loss | Signal flipped | End of day |
|---|---:|---:|---:|---:|---:|
| ARM | 12 | 15 | 23 | 18 | 6 |
| NVDA | 6 | 7 | 19 | 14 | 7 |
| TSLA | 15 | 19 | 25 | 27 | 7 |
| AAPL | 7 | 17 | 29 | 26 | 4 |
| SOFI | 10 | 9 | 19 | 21 | 5 |
| MARA | 13 | 24 | 20 | 16 | 4 |
| OSCR | 12 | 15 | 26 | 17 | 4 |
| IONQ | 18 | 11 | 31 | 16 | 4 |

## What this test does and doesn't cover

- Same entry, sizing and exit rules as the app: buy at a composite score of +30 or more with the 1-minute score positive; risk 1% of capital with a stop 1.5 × the 5-minute ATR; trailing stop once up 1 × ATR; target at 2.5 × ATR; exit if the score falls to −20.
- **No news input.** Historical headlines aren't available, so scores are technicals only.
- **Positions close at 3:59 pm** every day. The app doesn't do this, but it's how day traders avoid overnight gaps.
- Fills are at the 1-minute close plus the stated slippage. Real fills on fast moves can be worse.
- About a month of data is a small sample. A good or bad month can be luck. Treat this as a first check, not proof.
