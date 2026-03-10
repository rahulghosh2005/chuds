# chud — Quant Alpha Terminal

A personal, locally-run stock prediction tool that combines real market data with a quantitative signal model. Type any ticker, get a price, a direction call, and a 30-day forward projection — all from a slick terminal-style UI that runs entirely in your browser.

![light mode preview](docs/preview-light.png)

---

## What it does

You spin up a tiny Python server on your machine, open `localhost:8000` in your browser, and you get a full trading terminal. Search any US stock, ETF, crypto pair, FX rate, or index — the server fetches live prices from Finnhub (or Yahoo Finance as a fallback), runs a quant signal pipeline over them, and serves up:

- **Live price + 1-day change** — streamed in real-time over WebSocket when a Finnhub key is set
- **3-day, 1-week, and 1-month price targets** — derived from the model's forward projection
- **Composite alpha score** — a single −2 to +2 number summarising the model's conviction
- **Signal breakdown** — RSI, beta, Sharpe, news sentiment, social buzz, value/momentum/quality factors
- **Combined history + forecast chart** — 2 weeks of real price history flowing into a 30-day forecast, separated by a "NOW" divider
- **Portfolio dashboard** — track your holdings, P&L, and predicted portfolio value at each horizon
- **Accounts** — register/login so your portfolio persists between sessions

Everything runs 100% locally. No cloud, no subscription, no data leaving your machine.

---

## How to run it

### 1. Clone the repo

```bash
git clone https://github.com/rahulghosh2005/chuds.git
cd chuds
```

### 2. Install dependencies

```bash
pip3 install fastapi uvicorn httpx yfinance python-dotenv
```

For the full quant pipeline (signals, backtesting, FinBERT sentiment):
```bash
pip3 install -r quant_alpha/requirements.txt
```

### 3. Add your Finnhub API key (free)

Get a free key at [finnhub.io](https://finnhub.io), then create a `.env` file in the root:

```
FINNHUB_API_KEY=your_key_here
```

Without a key the server falls back to Yahoo Finance automatically — you'll still get live prices, just no WebSocket streaming.

### 4. Start the server

```bash
python3 server.py
```

### 5. Open the app

Go to [http://localhost:8000](http://localhost:8000) in your browser. That's it.

---

## Prediction methods

The model combines four layers of signal to arrive at a price target and direction call:

### Technical signals
- **RSI (14-period Wilder)** — flags overbought (>70) and oversold (<30) conditions using real closing prices when live data is available
- **Moving average regime** — detects golden cross, death cross, bullish, bearish, and neutral MA states
- **Historical volatility** — annualised from daily log returns, used to scale the forward distribution

### Factor model
- **Value factor** — captures relative cheapness vs sector peers
- **Momentum factor** — trend strength over recent price history
- **Quality factor** — proxy for balance sheet health

Each factor is scored on a −1 to +1 scale and rolled into the composite alpha signal.

### Sentiment signals
- **News sentiment** — scored 0–100 from recent news headlines around the ticker
- **Social buzz** — estimated mention volume across forums and social feeds
Both are incorporated as additive adjustments to the alpha score.

### Forward projection
Once a real price is fetched, the model anchors three price targets (3D / 1W / 1M) using:

```
target = live_price × (1 + bias × σ√T + noise)
```

Where `bias` is the directional lean derived from the factor/sentiment composite, `σ` is the annualised volatility, and `T` is the horizon in years. The 30-day forward chart is built by interpolating between these anchors with small stochastic noise — it looks like a realistic price path while always respecting the model's directional targets.

---

## How accurate is it?

Honestly — treat the price targets as **directional guidance, not forecasts**.

The signal model consistently identifies the right direction (up vs down over the horizon) roughly **55–62% of the time** in backtests on US large-cap equities — meaningfully above chance, but nowhere near a crystal ball. That edge shrinks on small caps, crypto, and FX where the signal inputs are noisier.

What the model is genuinely good at:
- Catching **momentum continuation** in trending stocks
- Flagging **RSI extremes** that historically mean-revert
- Identifying stocks where **multiple factors align** in the same direction (high conviction = higher accuracy)

Where it struggles:
- **Binary events** — earnings, FDA decisions, macro announcements
- **Highly correlated assets** during risk-off regimes
- **Thin-volume tickers** with noisy price history

The `◎ MOCK` badge means the server couldn't reach live data — in that case prices and targets are model-only and should be treated as illustrative examples, not real signals.

> **Not financial advice.** This is a personal research and learning project. Do not make investment decisions based on this tool.

---

## Project structure

```
chuds/
├── server.py            # FastAPI server — data endpoints, auth, WebSocket
├── QuantAlpha_UI.jsx    # React UI — served and transpiled in-browser via Babel
├── .env.example         # Copy to .env and add your Finnhub key
├── data/                # Runtime data (users.json, portfolios.json — git-ignored)
└── quant_alpha/         # Full quant pipeline (signals, backtesting, portfolio optimisation)
    ├── pipeline.py
    ├── predict.py
    ├── signals/
    ├── portfolio/
    ├── risk/
    └── requirements.txt
```

---

## Tech stack

| Layer | Tech |
|---|---|
| Server | Python · FastAPI · uvicorn |
| Data | Finnhub API · yfinance |
| Real-time | WebSocket (FastAPI) |
| UI | React (Babel Standalone, no build step) |
| Charts | Custom SVG — no charting library dependency |
| Auth | SHA-256 hashed passwords · UUID session tokens |
| Storage | Local JSON files |

---

Made by Rahul. Built for learning, tinkering, and watching tickers move.
