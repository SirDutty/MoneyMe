# Signal Desk

An AI paper-trading coach that runs in the browser. Pick a stock, press **Start session**, and it calls every buy and sell ("Buying 58 ARM at $182.34", "Selling 58 ARM at $186.61") until you press **End session**, then shows the session's profit and loss.

> **Demo only.** Prices come from a simulated feed (one simulated minute is about 1.5 seconds) and the headlines are samples. The app places no real trades, connects to no broker, and is not financial advice.

## What it shows

- **Chart**: 1, 5 or 15 minute candlesticks with EMA 9, EMA 21, VWAP, Bollinger Bands (20, 2σ), volume and RSI.
- **AI call**: BUY, HOLD or SELL with a −100 to +100 score and the reasons behind it.
- **Signals table**: trend, RSI, MACD, Bollinger z-score and a call for each timeframe.
- **Trade feed**: every simulated buy and sell, with its stop, target and reason.
- **News**: headlines rated Positive, Neutral or Negative, plus a bull vs bear scan of technicals and news tone.
- **Profit and loss**: net P&L, return, win rate, average win and loss, max drawdown, a trade list and an equity curve.

## How the signals work

The signals are rules, not a model trained to predict prices. Each timeframe gets a score from six inputs:

| Input | Effect on the score |
|---|---|
| EMA 9 vs EMA 21 | ±25 |
| MACD histogram sign and slope | ±23 |
| RSI (oversold below 30, overbought above 70) | ±18 |
| Bollinger z-score beyond ±2σ (mean reversion) | ±14 |
| 10-bar momentum in standard deviations | ±14 |
| Price vs VWAP | ±10 |

The composite score is 25% of the 1 minute score, 40% of the 5 minute and 35% of the 15 minute, plus a small news-tone adjustment.

- **Entry**: long only. Buys when the composite reaches +30 and the 1 minute score is positive.
- **Position size**: risks 1% of capital per trade, with the stop 1.5 × ATR (5 minute) below entry.
- **Exits**: stop loss, a trailing stop once the trade is up 1 × ATR, a target at 2.5 × ATR, or the composite falling to −20.

## Run it

Open `index.html` in a browser; there is no build step. It loads one library from a CDN: [lightweight-charts 4.1.3](https://github.com/tradingview/lightweight-charts) (Apache-2.0).

To host it, turn on GitHub Pages under **Settings → Pages**, source **main** branch, root folder. GitHub Pages on a private repository needs a paid GitHub plan.

## Going live (not built yet)

1. A market-data API (for example Polygon, Alpaca or Finnhub) for real-time bars and news.
2. A small backend to hold the API key and stream data, since browsers cannot keep secrets.
3. A backtest on real historical 1 minute data before trusting any signal.
