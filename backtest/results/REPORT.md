# Backtest report

- **app (0.01% per side):** 596 trades, net −$4,029.73 across 8 stocks ($15,000.00 paper capital each).
- **realistic (0.05% per side):** 595 trades, net −$11,330.74 across 8 stocks ($15,000.00 paper capital each).

Data: Yahoo Finance, regular-hours 1-minute bars, 2026-11-04 to 2026-12-02.
Generated 2026-12-03 02:24 UTC by `backtest/backtest.py`.

## Results with app (0.01% per side) trading costs

| Stock | Days | Trades | Win rate | Net P&L | Return | Profit factor | Max drawdown | Buy and hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ARM | 20 | 74 | 44.6% | $346.95 | +2.31% | 1.09 | −$1,004.98 | -14.38% |
| NVDA | 20 | 55 | 34.5% | −$1,377.38 | -9.18% | 0.62 | −$2,003.22 | -25.84% |
| TSLA | 20 | 90 | 38.9% | $91.81 | +0.61% | 1.03 | −$1,642.51 | +11.70% |
| AAPL | 20 | 87 | 32.2% | −$987.01 | -6.58% | 0.56 | −$1,021.34 | +2.64% |
| SOFI | 20 | 62 | 30.6% | −$1,469.45 | -9.80% | 0.61 | −$2,089.08 | -19.33% |
| MARA | 20 | 78 | 44.9% | $685.01 | +4.57% | 1.16 | −$1,080.31 | -6.72% |
| OSCR | 20 | 72 | 34.7% | −$894.52 | -5.96% | 0.8 | −$2,039.24 | -29.08% |
| IONQ | 20 | 78 | 35.9% | −$425.14 | -2.83% | 0.93 | −$2,555.80 | -4.70% |

## Results with realistic (0.05% per side) trading costs

| Stock | Days | Trades | Win rate | Net P&L | Return | Profit factor | Max drawdown | Buy and hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ARM | 20 | 74 | 40.5% | −$688.93 | -4.59% | 0.85 | −$1,180.21 | -14.38% |
| NVDA | 20 | 53 | 35.8% | −$2,030.65 | -13.54% | 0.47 | −$2,488.82 | -25.84% |
| TSLA | 20 | 91 | 33.0% | −$1,025.99 | -6.84% | 0.74 | −$2,262.99 | +11.70% |
| AAPL | 20 | 85 | 25.9% | −$2,112.14 | -14.08% | 0.26 | −$2,112.88 | +2.64% |
| SOFI | 20 | 63 | 27.0% | −$2,146.20 | -14.31% | 0.49 | −$2,365.61 | -19.33% |
| MARA | 20 | 77 | 42.9% | −$247.00 | -1.65% | 0.95 | −$1,534.11 | -6.72% |
| OSCR | 20 | 71 | 33.8% | −$1,586.48 | -10.58% | 0.67 | −$2,537.88 | -29.08% |
| IONQ | 20 | 81 | 33.3% | −$1,493.35 | -9.96% | 0.77 | −$2,874.15 | -4.70% |

## How exits happened (realistic costs)

| Stock | Target | Trailing stop | Stop loss | Signal flipped | End of day |
|---|---:|---:|---:|---:|---:|
| ARM | 12 | 15 | 23 | 18 | 6 |
| NVDA | 6 | 8 | 18 | 14 | 7 |
| TSLA | 15 | 19 | 24 | 26 | 7 |
| AAPL | 7 | 17 | 35 | 23 | 3 |
| SOFI | 10 | 9 | 19 | 20 | 5 |
| MARA | 13 | 24 | 20 | 16 | 4 |
| OSCR | 12 | 15 | 27 | 13 | 4 |
| IONQ | 19 | 9 | 33 | 16 | 4 |

## What this test does and doesn't cover

- Same entry, sizing and exit rules as the app: buy at a composite score of +30 or more with the 1-minute score positive; risk 1% of capital with a stop 1.5 × the 5-minute ATR; trailing stop once up 1 × ATR; target at 2.5 × ATR; exit if the score falls to −20.
- **No news input.** Historical headlines aren't available, so scores are technicals only.
- **Positions close at 3:59 pm** every day. The app doesn't do this, but it's how day traders avoid overnight gaps.
- Fills are at the 1-minute close plus the stated slippage. Real fills on fast moves can be worse.
- About a month of data is a small sample. A good or bad month can be luck. Treat this as a first check, not proof.
