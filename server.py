#!/usr/bin/env python3
from __future__ import annotations
"""
chud  ·  local market-data server  (v2 — multi-provider)
══════════════════════════════════════════════════════════

Provider priority (configure via .env or environment variable):
  1. Finnhub  — set FINNHUB_API_KEY=<your_key>  (free at https://finnhub.io)
  2. yfinance — free, no key needed (automatic fallback)

Endpoints:
  GET  /api/quote/{ticker}        — single ticker (REST)
  GET  /api/quotes?tickers=A,B,C  — batch (REST)
  GET  /api/provider              — active provider info
  WS   /ws/{ticker}               — real-time price stream
  GET  /                          — serves the chud UI

Run:   python server.py
UI:    http://localhost:8000
Docs:  http://localhost:8000/docs
"""

import asyncio
import hashlib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
import uvicorn
import yfinance as yf
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

# ── load .env if python-dotenv is installed ────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional; install with: pip install python-dotenv

FINNHUB_KEY: str = os.environ.get("FINNHUB_API_KEY", "").strip()
BASE       = Path(__file__).parent
DATA_DIR   = BASE / "data"
USERS_FILE = DATA_DIR / "users.json"
PORTS_FILE = DATA_DIR / "portfolios.json"

# In-memory session store: token → username
_sessions: dict[str, str] = {}

def _load(path: Path, default: Any = None):
    if default is None:
        default = {}
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default

def _save(path: Path, data: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")

def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

app = FastAPI(title="chud", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── RSI helper ─────────────────────────────────────────────────────────────────
def _rsi(prices: list, period: int = 14) -> float:
    """14-period Wilder RSI."""
    clean = [p for p in prices if p is not None and p == p]
    if len(clean) < period + 1:
        return 50.0
    deltas = [clean[i] - clean[i - 1] for i in range(1, len(clean))]
    recent = deltas[-period:]
    avg_g = sum(max(d, 0.0) for d in recent) / period
    avg_l = sum(max(-d, 0.0) for d in recent) / period
    if avg_l < 1e-9:
        return 99.0
    return round(100.0 - 100.0 / (1.0 + avg_g / avg_l), 1)


# ── Finnhub provider ───────────────────────────────────────────────────────────
async def _finnhub_quote(ticker: str) -> dict | None:
    """
    Fetch current quote + daily candle history from Finnhub REST API.
    Returns None if no key is set or the ticker is unavailable on the free tier.

    Finnhub free-tier coverage:
      - US equities (AAPL, MSFT, SPY, QQQ …)  — full coverage
      - Crypto via exchange prefix              — BINANCE:BTCUSDT, COINBASE:ETH-USD
      - FX pairs                                — OANDA:USD_CAD, etc.
      - Non-US equities (VFV.TO, etc.)          — may return empty; falls back to yfinance
    """
    if not FINNHUB_KEY:
        return None

    async with httpx.AsyncClient(timeout=8.0) as client:
        # ── Current quote ──────────────────────────────────────────────────────
        try:
            qr = await client.get(
                "https://finnhub.io/api/v1/quote",
                params={"symbol": ticker, "token": FINNHUB_KEY},
            )
            if qr.status_code != 200:
                return None
            q = qr.json()
            price = q.get("c")        # current price
            prev_close = q.get("pc")  # previous close
            if not price or price == 0:
                return None
            chg1d = round((price - prev_close) / prev_close, 6) if prev_close else 0.0
        except Exception:
            return None

        # ── Daily candle history ───────────────────────────────────────────────
        closes: list = []
        try:
            now_ts = int(time.time())
            from_ts = now_ts - 60 * 24 * 3600  # 60 calendar days back
            cr = await client.get(
                "https://finnhub.io/api/v1/stock/candle",
                params={
                    "symbol": ticker,
                    "resolution": "D",
                    "from": from_ts,
                    "to": now_ts,
                    "token": FINNHUB_KEY,
                },
            )
            if cr.status_code == 200:
                cd = cr.json()
                if cd.get("s") == "ok" and cd.get("c"):
                    closes = [round(float(v), 4) for v in cd["c"]]
        except Exception:
            pass  # return quote without history if candles fail

        last21 = [round(v, 2) for v in closes[-21:]] if closes else []
        rsi_val = _rsi(closes[-16:]) if len(closes) >= 16 else 50.0

        return {
            "price":    round(float(price), 2),
            "chg1d":   chg1d,
            "hist":    [{"i": i, "v": v} for i, v in enumerate(last21)],
            "rsi":     rsi_val,
            "isLive":  True,
            "provider": "finnhub",
        }


# ── yfinance provider ──────────────────────────────────────────────────────────
def _yfinance_quote(ticker: str) -> dict:
    """
    Fetch price + history via yfinance (runs in thread pool — no CORS issues).
    Supports US/CA/global equities, ETFs, crypto (BTC-USD), FX (EURUSD=X), indices (^GSPC).
    """
    tk = yf.Ticker(ticker)
    hist = tk.history(period="2mo", interval="1d")
    if hist.empty:
        raise HTTPException(status_code=404, detail=f"No data found for '{ticker}'")
    closes = [round(float(v), 4) for v in hist["Close"].dropna()]
    if len(closes) < 2:
        raise HTTPException(status_code=422, detail="Insufficient price history")
    price = round(closes[-1], 2)
    prev  = closes[-2]
    chg1d = round((price - prev) / prev, 6) if prev else 0.0
    last21 = [round(v, 2) for v in closes[-21:]]
    return {
        "price":    price,
        "chg1d":   chg1d,
        "hist":    [{"i": i, "v": v} for i, v in enumerate(last21)],
        "rsi":     _rsi(closes[-16:]),
        "isLive":  True,
        "provider": "yfinance",
    }


# ── unified async fetch ────────────────────────────────────────────────────────
async def _fetch_one(ticker: str) -> dict:
    """Try Finnhub first; fall back to yfinance automatically."""
    if FINNHUB_KEY:
        try:
            result = await _finnhub_quote(ticker)
            if result:
                return result
        except Exception:
            pass  # fall through to yfinance
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _yfinance_quote, ticker)


# ── REST endpoints ─────────────────────────────────────────────────────────────
@app.get("/api/quote/{ticker}", summary="Single ticker quote")
async def quote(ticker: str):
    """Returns price, 1-day change, 21-day history, RSI, and active provider."""
    try:
        return JSONResponse(await _fetch_one(ticker.upper().strip()))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/quotes", summary="Batch ticker quotes")
async def quotes(tickers: str = Query(..., description="Comma-separated ticker symbols")):
    """Fetch multiple tickers in parallel — e.g. /api/quotes?tickers=AAPL,VFV.TO,BTC-USD"""
    syms = [t.strip().upper() for t in tickers.split(",") if t.strip()]
    results = await asyncio.gather(*[_fetch_one(s) for s in syms], return_exceptions=True)
    out = {}
    for sym, res in zip(syms, results):
        out[sym] = {"error": str(res)} if isinstance(res, Exception) else res
    return JSONResponse(out)


# ── auth endpoints ─────────────────────────────────────────────────────────────
@app.post("/api/auth/register", summary="Create a new account")
async def register(req: Request):
    body = await req.json()
    username = (body.get("username") or "").strip().lower()
    password = (body.get("password") or "").strip()
    if not username or not password:
        raise HTTPException(status_code=400, detail="Username and password are required")
    if len(username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")
    if len(password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters")
    users = _load(USERS_FILE)
    if username in users:
        raise HTTPException(status_code=409, detail="Username already taken")
    users[username] = {"pw": _hash(password)}
    _save(USERS_FILE, users)
    token = str(uuid.uuid4())
    _sessions[token] = username
    return {"token": token, "username": username}


@app.post("/api/auth/login", summary="Log into an existing account")
async def login(req: Request):
    body = await req.json()
    username = (body.get("username") or "").strip().lower()
    password = (body.get("password") or "").strip()
    users = _load(USERS_FILE)
    user  = users.get(username)
    if not user or user.get("pw") != _hash(password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    token = str(uuid.uuid4())
    _sessions[token] = username
    return {"token": token, "username": username}


# ── portfolio persistence ───────────────────────────────────────────────────────
@app.get("/api/portfolio", summary="Load saved portfolio for logged-in user")
async def get_portfolio(req: Request):
    token    = req.headers.get("x-session-token", "")
    username = _sessions.get(token)
    if not username:
        raise HTTPException(status_code=401, detail="Not authenticated")
    portfolios = _load(PORTS_FILE)
    return JSONResponse(portfolios.get(username, []))


@app.post("/api/portfolio", summary="Save portfolio for logged-in user")
async def save_portfolio(req: Request):
    token    = req.headers.get("x-session-token", "")
    username = _sessions.get(token)
    if not username:
        raise HTTPException(status_code=401, detail="Not authenticated")
    body = await req.json()
    portfolios = _load(PORTS_FILE)
    portfolios[username] = body.get("holdings", [])
    _save(PORTS_FILE, portfolios)
    return {"saved": True}


@app.get("/api/provider", summary="Active data provider info")
def provider_info():
    """Returns which provider is active and the WebSocket polling interval."""
    return {
        "provider": "finnhub" if FINNHUB_KEY else "yfinance",
        "websocket_interval_s": 5 if FINNHUB_KEY else 15,
        "key_set": bool(FINNHUB_KEY),
    }


@app.get("/health")
def health():
    return {"status": "ok", "provider": "finnhub" if FINNHUB_KEY else "yfinance"}


# ── WebSocket real-time price stream ───────────────────────────────────────────
@app.websocket("/ws/{ticker}")
async def ws_price(websocket: WebSocket, ticker: str):
    """
    Streams price updates for a ticker over WebSocket.
      - With Finnhub key : polls Finnhub quote endpoint every 5 seconds
      - Without key      : polls yfinance every 15 seconds

    Message format: {"price": float, "chg1d": float, "symbol": str, "provider": str}
    Error format:   {"error": str, "symbol": str}
    """
    await websocket.accept()
    sym = ticker.upper().strip()
    interval = 5 if FINNHUB_KEY else 15

    try:
        while True:
            try:
                data = await _fetch_one(sym)
                await websocket.send_json({
                    "price":    data["price"],
                    "chg1d":   data.get("chg1d", 0),
                    "symbol":  sym,
                    "provider": data.get("provider", "unknown"),
                })
            except HTTPException:
                await websocket.send_json({"error": f"No data for {sym}", "symbol": sym})
            except Exception:
                pass  # keep connection alive through transient errors

            await asyncio.sleep(interval)

    except WebSocketDisconnect:
        pass


# ── UI serving ─────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def ui():
    """Serve the chud React UI by injecting QuantAlpha_UI.jsx into a Babel HTML shell."""
    jsx_path = BASE / "QuantAlpha_UI.jsx"
    if not jsx_path.exists():
        return HTMLResponse(
            "<body style='font:16px monospace;padding:40px'>"
            "<b>QuantAlpha_UI.jsx not found.</b><br>"
            "Place <code>server.py</code> and <code>QuantAlpha_UI.jsx</code> "
            "in the same folder, then restart."
            "</body>",
            status_code=404,
        )
    jsx = jsx_path.read_text(encoding="utf-8")
    # Strip ES-module import/export lines (Babel Standalone uses CDN globals)
    jsx = re.sub(r'^\s*import\s+[\s\S]*?from\s+["\'].*?["\'];?\s*$', "", jsx, flags=re.MULTILINE)
    jsx = jsx.replace("export default function App()", "function App()")
    return HTMLResponse(_html_shell(jsx))


def _html_shell(jsx_code: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>chud</title>
  <script src="https://cdn.jsdelivr.net/npm/react@18.3.1/umd/react.development.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/react-dom@18.3.1/umd/react-dom.development.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/@babel/standalone@7.23.10/babel.min.js"></script>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ height: 100%; }}
  </style>
</head>
<body>
  <div id="root" style="height:100vh"></div>
  <script type="text/babel" data-presets="react">
    const {{ useState, useEffect, useRef, useCallback,
             forwardRef, useImperativeHandle }} = React;
    {jsx_code}
    try {{
      ReactDOM.createRoot(document.getElementById("root"))
              .render(React.createElement(App));
    }} catch(e) {{ console.error('Render error:', e); }}
  </script>
</body>
</html>"""


# ── entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    prov = "Finnhub  (FINNHUB_API_KEY ✓)" if FINNHUB_KEY else "yfinance (set FINNHUB_API_KEY to upgrade)"
    ws_iv = "5 s (Finnhub)" if FINNHUB_KEY else "15 s (yfinance)"
    print()
    print("  ╔════════════════════════════════════════════════════════╗")
    print("  ║   chud  ·  market-data server  ·  port 8000           ║")
    print(f"  ║   Provider    : {prov:<40} ║")
    print(f"  ║   WS interval : {ws_iv:<40} ║")
    print("  ║                                                        ║")
    print("  ║   UI    →  http://localhost:8000                       ║")
    print("  ║   REST  →  http://localhost:8000/api/quote/AAPL        ║")
    print("  ║   WS    →  ws://localhost:8000/ws/AAPL                 ║")
    print("  ║   Docs  →  http://localhost:8000/docs                  ║")
    print("  ╚════════════════════════════════════════════════════════╝")
    print()
    if not FINNHUB_KEY:
        print("  ℹ  Get a free Finnhub key → https://finnhub.io/register")
        print("     Then run:  FINNHUB_API_KEY=your_key python server.py")
        print("     Or add to a .env file:  FINNHUB_API_KEY=your_key")
        print()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
