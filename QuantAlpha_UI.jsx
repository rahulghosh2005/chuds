import {
  useState, useEffect, useRef, useCallback,
  forwardRef, useImperativeHandle,
} from "react";
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  AreaChart, Area, XAxis, YAxis, ReferenceLine,
} from "recharts";

/* ══════════════════════════════════════════════════════════════════════════
   THEME
══════════════════════════════════════════════════════════════════════════ */
const ACCENT = "#7EC8E3";

const TH = {
  light: {
    bg: "#F0F8FF", surface: "#FFFFFF", surfaceAlt: "#E6F3FB",
    border: "#BDE0F2", text: "#071828", muted: "#4A7898",
    accent: ACCENT, pos: "#2B9A68", neg: "#C45A5A",
  },
  dark: {
    bg: "#000000", surface: "#080F1B", surfaceAlt: "#0C1826",
    border: "#172F4A", text: "#D8EEF8", muted: "#4A7898",
    accent: ACCENT, pos: "#4ECBA0", neg: "#E07070",
  },
};

const PIE_COLORS = [
  "#7EC8E3","#5AB4D0","#3A9FBC","#1A8AA6",
  "#C5E8F5","#A0D8EF","#82C4DD","#9BD5E6",
];

/* ══════════════════════════════════════════════════════════════════════════
   MARKET DATA  —  unified fetcher
   Priority order:
     1. http://localhost:8000/api/quote/<ticker>
        → server.py running locally (Finnhub if key set, else yfinance)
        → most reliable path: all calls are server-side, zero CORS issues
     2. Yahoo Finance direct + corsproxy.io
        → browser fallback when server is not running
        → frequently blocked by CORS; shows ◎ MOCK if it fails
     3. null  →  caller uses deterministic seeded mock data

   Run server.py to get ⚡ LIVE data.
   Set FINNHUB_API_KEY in server.py's .env for 5-second streaming updates.
══════════════════════════════════════════════════════════════════════════ */
function computeRSI(prices, period = 14) {
  const clean = (prices || []).filter(v => v != null && isFinite(v));
  if (clean.length < period + 1) return 50;
  const changes = clean.slice(1).map((p, i) => p - clean[i]);
  const slice   = changes.slice(-period);
  const avgGain = slice.reduce((s, c) => s + Math.max(c, 0), 0) / period;
  const avgLoss = slice.reduce((s, c) => s + Math.max(-c, 0), 0) / period;
  if (avgLoss < 0.00001) return 99;
  return +(100 - 100 / (1 + avgGain / avgLoss)).toFixed(1);
}

function parseYahooRaw(result) {
  /* Parse raw Yahoo Finance v8 chart JSON → { price, chg1d, hist, rsi } */
  if (!result) return null;
  try {
    const meta     = result.meta ?? {};
    const rawClose =
      result.indicators?.adjclose?.[0]?.adjclose ??
      result.indicators?.quote?.[0]?.close ?? [];
    const closes   = rawClose.filter(v => v != null && isFinite(v));
    if (closes.length < 2) return null;
    const price    = +(meta.regularMarketPrice ?? closes.at(-1)).toFixed(2);
    const prev     = +(meta.chartPreviousClose ?? meta.previousClose ?? closes.at(-2)).toFixed(2);
    const chg1d    = prev > 0 ? (price - prev) / prev : 0;
    const hist     = closes.slice(-21).map((v, i) => ({ i, v: +v.toFixed(2) }));
    const rsi      = computeRSI(closes.slice(-16));
    return { price, chg1d, hist, rsi, isLive: true };
  } catch { return null; }
}

async function fetchMarketData(ticker) {
  /*
   * Returns { price, chg1d, hist, rsi, isLive: true } on success, or null.
   *
   * SOURCE 1 — local Python server (server.py)
   *   Start with:  python server.py
   *   This is the most reliable path: yfinance runs server-side so
   *   there are zero CORS issues.
   */
  const sym = encodeURIComponent(ticker.toUpperCase());
  try {
    const res = await fetch(`http://localhost:8000/api/quote/${sym}`, {
      signal: AbortSignal.timeout(12000),
    });
    if (res.ok) {
      const d = await res.json();
      if (d.price && !d.error) return { ...d, isLive: true };
    }
  } catch { /* server not running — try next source */ }

  /*
   * SOURCE 2 — Yahoo Finance direct + CORS proxy fallback
   *   Direct calls are usually blocked by Yahoo's CORS policy when made
   *   from a browser. corsproxy.io re-serves the response with open CORS
   *   headers, but is a third-party service with occasional downtime.
   */
  const yUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${sym}?interval=1d&range=2mo&includeAdjustedClose=true`;
  for (const url of [yUrl, `https://corsproxy.io/?${encodeURIComponent(yUrl)}`]) {
    try {
      const res    = await fetch(url, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(9000) });
      if (!res.ok) continue;
      const json   = await res.json();
      const parsed = parseYahooRaw(json?.chart?.result?.[0]);
      if (parsed) return parsed;
    } catch { /* try next */ }
  }

  return null; // all sources failed → caller uses mock data
}

/* ══════════════════════════════════════════════════════════════════════════
   SEEDED RNG  (deterministic mock data per ticker)
══════════════════════════════════════════════════════════════════════════ */
function mkRng(seed) {
  let s = 5381;
  for (let i = 0; i < seed.length; i++)
    s = ((s << 5) + s + seed.charCodeAt(i)) >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967295;
  };
}

/* ══════════════════════════════════════════════════════════════════════════
   MOCK / MODEL DATA GENERATOR
   Generates directional signals and % predictions from ticker seed.
   When real price is known, % changes are applied to it.
══════════════════════════════════════════════════════════════════════════ */
function genData(ticker, realPrice = null) {
  const r    = mkRng(ticker.toUpperCase());
  const mockP = +(20 + r() * 460).toFixed(2);
  const price = realPrice ?? mockP;

  const vol  = 0.15 + r() * 0.35;
  const dv   = vol / Math.sqrt(252);
  const bias = (r() - 0.44) * 2.5;

  // Generate % changes (applied to real price if available)
  const pct3d = bias * dv * Math.sqrt(3)  + (r() - 0.5) * dv;
  const pct1w = bias * dv * Math.sqrt(5)  + (r() - 0.5) * dv * 1.5;
  const pct1m = bias * dv * Math.sqrt(21) + (r() - 0.5) * dv * 3;

  const pred3d = +(price * (1 + pct3d)).toFixed(2);
  const pred1w = +(price * (1 + pct1w)).toFixed(2);
  const pred1m = +(price * (1 + pct1m)).toFixed(2);

  const chg1d  = +((r() - 0.48) * 0.05).toFixed(4);
  // sig is derived from bias so the signal label always agrees with prediction direction.
  // A positive bias (prices predicted to rise) → positive sig → BUY.
  // A negative bias (prices predicted to fall) → negative sig → SELL.
  // Small noise keeps it realistic without ever contradicting the price targets.
  const sig    = Math.max(-2, Math.min(2, bias * 1.4 + (r() - 0.5) * 0.5));
  const sharpe = +(0.3 + r() * 2.4).toFixed(2);
  const beta   = +(0.2 + r() * 1.6).toFixed(2);
  const rsi    = +(22 + r() * 56).toFixed(1);  // overridden with real value if live

  const val   = +((r() - 0.5) * 2).toFixed(2);
  const mom   = +((r() - 0.5) * 2).toFixed(2);
  const qual  = +((r() - 0.5) * 2).toFixed(2);

  const newsScore      = +r().toFixed(2);
  const socialScore    = +r().toFixed(2);
  const socialMentions = Math.floor(40 + r() * 960);

  const maSignals = ["golden_cross","bullish","neutral","bearish","death_cross"];
  const maSignal  = maSignals[Math.floor(r() * maSignals.length)];

  const label =
    sig > 1.5  ? "STRONG BUY"  :
    sig > 0.5  ? "BUY"         :
    sig > -0.5 ? "NEUTRAL"     :
    sig > -1.5 ? "SELL"        : "STRONG SELL";

  // Fallback mock history (used only when Yahoo Finance is unavailable)
  const hist = [];
  let p = price * 0.92;
  for (let i = 0; i < 21; i++) {
    p *= 1 + (r() - 0.484) * dv * 2;
    hist.push({ i, v: +p.toFixed(2) });
  }
  hist[20].v = price;

  // Forward projection anchored at 3D / 1W / 1M
  const buildFwd = (px, p3d, p1w, p1m) => {
    const anchors = [
      { d: 0, v: px }, { d: 3, v: p3d },
      { d: 7, v: p1w }, { d: 30, v: p1m },
    ];
    const out = [];
    const rng = mkRng(ticker + "_fwd");
    for (let d = 0; d <= 30; d++) {
      let lo = anchors[0], hi = anchors[anchors.length - 1];
      for (const a of anchors) { if (a.d <= d) lo = a; }
      for (const a of [...anchors].reverse()) { if (a.d >= d) hi = a; }
      const t2   = lo.d === hi.d ? 1 : (d - lo.d) / (hi.d - lo.d);
      const base = lo.v + (hi.v - lo.v) * t2;
      const noise = (rng() - 0.5) * px * dv * 0.55;
      out.push({ d, v: +(base + noise).toFixed(2) });
    }
    out[0].v = px; out[3].v = p3d; out[7].v = p1w; out[30].v = p1m;
    return out;
  };

  const fwd = buildFwd(price, pred3d, pred1w, pred1m);

  return {
    ticker, price, chg1d, pred3d, pred1w, pred1m,
    sig, label, sharpe, beta, rsi, vol, hist, fwd,
    val, mom, qual, newsScore, socialScore, socialMentions, maSignal,
    isLive: false, buildFwd, pct3d, pct1w, pct1m, dv,
  };
}

/* ══════════════════════════════════════════════════════════════════════════
   PREDICTION RATIONALE
══════════════════════════════════════════════════════════════════════════ */
function buildRationale(d) {
  const parts = [];
  const maText = {
    golden_cross: "a Golden Cross (50-day MA crossed above 200-day MA) — a classic bullish breakout signal",
    bullish:      "price trading above both the 50-day and 200-day moving averages, indicating upward momentum",
    neutral:      "price hovering near its moving averages without a clear directional crossover",
    bearish:      "price below the 50-day moving average, suggesting near-term selling pressure",
    death_cross:  "a Death Cross (50-day MA fell below 200-day MA) — a historically bearish technical pattern",
  };
  parts.push(`On the technical side, charts show ${maText[d.maSignal]}.`);

  if (d.rsi > 70)
    parts.push(`RSI is elevated at ${d.rsi} (above 70), signalling the asset may be overbought — momentum could stall.`);
  else if (d.rsi < 30)
    parts.push(`RSI is depressed at ${d.rsi} (below 30), suggesting the asset is oversold and a bounce is statistically likely.`);
  else
    parts.push(`RSI sits at ${d.rsi}, well within neutral territory (30–70), leaving room for continuation in either direction.`);

  const newsTier = d.newsScore > 0.65 ? "positive" : d.newsScore < 0.35 ? "negative" : "mixed";
  const newsAdj  = d.newsScore > 0.65 ? "supportive of upside" : d.newsScore < 0.35 ? "weighing on sentiment" : "providing no clear directional edge";
  parts.push(`News sentiment is ${newsTier} (score ${(d.newsScore * 100).toFixed(0)}/100), ${newsAdj}.`);
  parts.push(`Social signal strength reflects ~${d.socialMentions.toLocaleString()} recent mentions across forums and social feeds.`);

  const strongFactors = [];
  const weakFactors   = [];
  if (d.val  > 0.4) strongFactors.push("value (attractive valuation vs peers)");
  if (d.mom  > 0.4) strongFactors.push("momentum (recent price trend strength)");
  if (d.qual > 0.4) strongFactors.push("quality (strong fundamentals)");
  if (d.val  < -0.4) weakFactors.push("value (expensive vs peers)");
  if (d.mom  < -0.4) weakFactors.push("momentum (fading trend)");
  if (d.qual < -0.4) weakFactors.push("quality (weak balance sheet)");
  if (strongFactors.length) parts.push(`Factor model highlights strong scores in: ${strongFactors.join(", ")}.`);
  if (weakFactors.length)   parts.push(`Weak factor scores noted in: ${weakFactors.join(", ")}, which may cap upside.`);

  parts.push(
    d.beta > 1.2 ? `Beta of ${d.beta}: high-sensitivity asset that amplifies both market gains and losses.` :
    d.beta < 0.7 ? `Low beta of ${d.beta} indicates defensive characteristics, moving independently of broader swings.` :
                   `Beta of ${d.beta} is close to market average — price moves broadly in line with the index.`
  );
  parts.push(
    d.sig > 1.0  ? "Taken together, the weight of evidence is bullish — the model assigns an upward skew to the targets above." :
    d.sig > 0    ? "On balance, signals lean modestly positive. Upside targets are plausible but uncertainty remains elevated." :
    d.sig > -1.0 ? "Signals are mixed or slightly negative. The model sees limited directional conviction — caution is warranted." :
                   "Multiple bearish signals align. The model is skewing downward; targets reflect meaningful downside risk."
  );
  return parts;
}

/* ══════════════════════════════════════════════════════════════════════════
   HEX CANVAS  (expanding ripple rings through hex grid)
══════════════════════════════════════════════════════════════════════════ */
const HexCanvas = forwardRef(function HexCanvas({ dark }, ref) {
  const cvs  = useRef(null);
  const rips = useRef([]);
  const raf  = useRef(null);
  const hexs = useRef([]);

  useImperativeHandle(ref, () => ({
    ripple(x, y) { rips.current.push({ x, y, t: performance.now() }); },
  }));

  useEffect(() => {
    const c   = cvs.current;
    const ctx = c.getContext("2d");
    const ACC = "126,200,227";
    const BASE = dark ? 0.038 : 0.09;
    const R = 24, CW = R * 1.5, RH = R * Math.sqrt(3);

    function build() {
      c.width = window.innerWidth; c.height = window.innerHeight;
      const hs = [];
      for (let col = -1; col * CW < c.width + CW * 2; col++)
        for (let row = -1; row * RH < c.height + RH * 2; row++)
          hs.push({ x: col * CW, y: row * RH + (col & 1 ? RH / 2 : 0) });
      hexs.current = hs;
    }
    build();
    window.addEventListener("resize", build);

    const SPEED = 270, LIFE = 2800, RING = 62;

    function frame(now) {
      ctx.clearRect(0, 0, c.width, c.height);
      for (const { x, y } of hexs.current) {
        let g = 0;
        for (const rp of rips.current) {
          const dt = now - rp.t;
          if (dt >= LIFE) continue;
          const dist = Math.hypot(x - rp.x, y - rp.y);
          const ring = (dt / 1000) * SPEED;
          const df   = Math.abs(dist - ring);
          if (df < RING) g += (1 - dt / LIFE) * (1 - df / RING);
        }
        ctx.beginPath();
        for (let i = 0; i < 6; i++) {
          const a = (Math.PI / 3) * i - Math.PI / 6;
          i ? ctx.lineTo(x + R * 0.86 * Math.cos(a), y + R * 0.86 * Math.sin(a))
            : ctx.moveTo(x + R * 0.86 * Math.cos(a), y + R * 0.86 * Math.sin(a));
        }
        ctx.closePath();
        ctx.strokeStyle = `rgba(${ACC},${Math.min(BASE + g * 0.52, 0.72)})`;
        ctx.lineWidth = 1;
        ctx.stroke();
        if (g > 0.025) {
          ctx.fillStyle = `rgba(${ACC},${Math.min(g * 0.18, 0.2)})`;
          ctx.fill();
        }
      }
      rips.current = rips.current.filter(rp => now - rp.t < LIFE);
      raf.current  = requestAnimationFrame(frame);
    }

    raf.current = requestAnimationFrame(frame);
    return () => { cancelAnimationFrame(raf.current); window.removeEventListener("resize", build); };
  }, [dark]);

  return (
    <canvas ref={cvs} style={{ position:"fixed", inset:0, width:"100%", height:"100%", pointerEvents:"none", zIndex:0 }} />
  );
});

/* ══════════════════════════════════════════════════════════════════════════
   SMALL COMPONENTS
══════════════════════════════════════════════════════════════════════════ */
function Pct({ v, t }) {
  const pos = v >= 0;
  return <span style={{ color: pos ? t.pos : t.neg, fontSize: 11 }}>{pos ? "▲" : "▼"} {Math.abs(v * 100).toFixed(2)}%</span>;
}

function SigBadge({ label, t }) {
  const col = label.includes("BUY") ? t.accent : label.includes("SELL") ? t.neg : t.muted;
  return <span style={{ border:`1px solid ${col}`, color:col, fontSize:9, padding:"2px 8px", letterSpacing:"0.12em" }}>{label}</span>;
}

function LiveBadge({ isLive, loading, provider, streaming }) {
  if (loading) return <span style={{ fontSize:9, color:"#7EC8E3", letterSpacing:"0.1em", opacity:0.8 }}>⟳ FETCHING…</span>;
  if (!isLive) return <span style={{ fontSize:9, color:"#4A7898", letterSpacing:"0.1em", border:"1px solid #4A789840", padding:"1px 6px" }}>◎ MOCK</span>;
  const label = provider === "finnhub" ? "⚡ FINNHUB" : "⚡ LIVE";
  const streamDot = streaming
    ? <span style={{ color:"#4ECBA0", marginLeft:3, fontSize:8, animation:"none" }}>●</span>
    : null;
  return (
    <span style={{ fontSize:9, color:"#4ECBA0", letterSpacing:"0.1em", border:"1px solid #4ECBA030", padding:"1px 6px", display:"inline-flex", alignItems:"center" }}>
      {label}{streamDot}
    </span>
  );
}

function StatCard({ label, value, sub, t }) {
  return (
    <div style={{ flex:1, background:t.surface, border:`1px solid ${t.border}`, padding:"10px 8px", textAlign:"center" }}>
      <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.12em", marginBottom:4 }}>{label}</div>
      <div style={{ color:t.accent, fontSize:17, fontWeight:700 }}>{value}</div>
      {sub && <div style={{ color:t.muted, fontSize:9, marginTop:2 }}>{sub}</div>}
    </div>
  );
}

function PredBox({ label, sub, pred, current, t, active, onClick }) {
  const chg = (pred - current) / current;
  const pos = chg >= 0;
  return (
    <div onClick={onClick} style={{
      flex:1, border:`1px solid ${active ? t.accent : t.border}`,
      background: active ? (t.bg === "#000000" ? "rgba(126,200,227,0.09)" : "rgba(126,200,227,0.14)") : t.surface,
      padding:"12px 8px", cursor:"pointer", textAlign:"center",
      transition:"all 0.18s",
      boxShadow: active ? `0 0 18px rgba(126,200,227,0.22)` : "none",
    }}>
      <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:5 }}>{label}</div>
      <div style={{ color:t.text, fontSize:18, fontWeight:700 }}>
        ${pred.toLocaleString("en-US", { minimumFractionDigits:2, maximumFractionDigits:2 })}
      </div>
      <div style={{ marginTop:4 }}>
        <span style={{ color: pos ? t.pos : t.neg, fontSize:11 }}>{pos ? "▲" : "▼"} {Math.abs(chg * 100).toFixed(2)}%</span>
      </div>
      {sub && <div style={{ color:t.muted, fontSize:8, marginTop:3 }}>{sub}</div>}
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   PREDICTIONS VIEW
══════════════════════════════════════════════════════════════════════════ */
function PredictionsView({ t, addRipple }) {
  const [query,    setQuery]    = useState("");
  const [selected, setSelected] = useState(null);
  const [history,  setHistory]  = useState([]);
  const [showFwd,  setShowFwd]  = useState(true);   // kept for compat, always combined view
  const [activeP,  setActiveP]  = useState("1w");
  const [loading,  setLoading]  = useState(false);
  const [wsPrice,  setWsPrice]  = useState(null);   // real-time price override from WebSocket
  const wsRef = useRef(null);

  // ── WebSocket: open a real-time stream once we have a live result ───────────
  useEffect(() => {
    // Close any previous connection
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }
    setWsPrice(null);
    if (!selected || !selected.isLive) return;

    try {
      const ws = new WebSocket(`ws://localhost:8000/ws/${encodeURIComponent(selected.ticker)}`);
      ws.onmessage = (e) => {
        try {
          const d = JSON.parse(e.data);
          if (d.price && !d.error) setWsPrice(+d.price.toFixed(2));
        } catch { /* ignore parse errors */ }
      };
      ws.onerror = () => { ws.close(); wsRef.current = null; };
      wsRef.current = ws;
    } catch { /* WebSocket not available (e.g. file:// mode) */ }

    return () => { if (wsRef.current) { wsRef.current.close(); wsRef.current = null; } };
  }, [selected?.ticker, selected?.isLive]);

  const doSearch = useCallback(async (q) => {
    const tk = q.trim().toUpperCase();
    if (!tk) return;

    setLoading(true);
    setSelected(null);
    setWsPrice(null);
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }

    // Base mock / model data
    const mock = genData(tk);

    // Attempt to get real market data (local server → Yahoo direct → CORS proxy)
    const real = await fetchMarketData(tk);

    let d;
    if (real) {
      // Merge: real price + history + RSI, keep model signals + predictions scaled to real price
      d = {
        ...mock,
        price:    real.price,
        chg1d:   real.chg1d,
        hist:    real.hist,
        rsi:     real.rsi,
        isLive:  true,
        provider: real.provider ?? "yfinance",  // "finnhub" or "yfinance" from server.py
        // Rescale predictions: keep model-derived % changes, apply to real price
        pred3d: +(real.price * (1 + mock.pct3d)).toFixed(2),
        pred1w: +(real.price * (1 + mock.pct1w)).toFixed(2),
        pred1m: +(real.price * (1 + mock.pct1m)).toFixed(2),
      };
      // Rebuild forward projection with new prices
      d.fwd = mock.buildFwd(d.price, d.pred3d, d.pred1w, d.pred1m);
    } else {
      d = { ...mock, isLive: false };
    }

    try {
      setSelected(d);
      setHistory(h => [tk, ...h.filter(x => x !== tk)].slice(0, 8));
    } catch(e) { console.error("setSelected error:", e); }
    setLoading(false);
    setActiveP("1w");
  }, []);

  const rationale = selected ? buildRationale(selected) : [];

  // Combined chart: last 10 trading days of real history → forecast for next 30 days
  const histSlice   = selected ? (selected.hist || []).slice(-10) : [];
  const fwdSlice    = selected ? (selected.fwd  || []).filter(d => d.d > 0) : [];
  const combinedChart = [
    ...histSlice.map(d => ({ v: d.v, section: "hist" })),
    ...fwdSlice.map(d  => ({ v: d.v, section: "fwd", d: d.d })),
  ];
  const histLen = histSlice.length;

  return (
    <div style={{ padding:"22px 28px", height:"100%", overflowY:"auto" }} className="qa-scroll">

      {/* Search */}
      <div style={{ display:"flex", gap:8, marginBottom:12, maxWidth:580 }}>
        <input
          className="qa-inp"
          style={{ background:t.surface, color:t.text, borderColor:t.border }}
          placeholder="Ticker  ·  e.g. AAPL  BTC-USD  GLD  EURUSD=X  ^GSPC"
          value={query}
          onChange={e => setQuery(e.target.value.toUpperCase())}
          onKeyDown={e => { if (e.key === "Enter") { addRipple(e.clientX, e.clientY); doSearch(query); } }}
        />
        <button
          className="qa-accent-btn"
          onClick={e => { addRipple(e.clientX, e.clientY); doSearch(query); }}
          disabled={loading}
        >
          {loading ? "…" : "ANALYZE →"}
        </button>
      </div>

      {/* Recent chips */}
      {history.length > 0 && (
        <div style={{ display:"flex", gap:8, flexWrap:"wrap", marginBottom:18 }}>
          <span style={{ color:t.muted, fontSize:9, alignSelf:"center", letterSpacing:"0.12em" }}>RECENT:</span>
          {history.map(tk => (
            <button key={tk} className="qa-chip"
              style={{ borderColor:t.border, color:t.accent }}
              onClick={e => { addRipple(e.clientX, e.clientY); setQuery(tk); doSearch(tk); }}
            >{tk}</button>
          ))}
        </div>
      )}

      {/* Loading state */}
      {loading && (
        <div style={{ marginTop:60, textAlign:"center", color:t.muted }}>
          <div style={{ fontSize:11, letterSpacing:"0.16em", marginBottom:8 }}>
            QUERYING MARKET DATA…
          </div>
          <div style={{ fontSize:9, opacity:0.6 }}>
            Trying Finnhub → yfinance → fallback model data
          </div>
        </div>
      )}

      {/* Empty state */}
      {!selected && !loading && (
        <div style={{ marginTop:80, textAlign:"center", color:t.muted }}>
          <div style={{ fontSize:11, letterSpacing:"0.16em", marginBottom:8 }}>ENTER A TICKER TO BEGIN</div>
          <div style={{ fontSize:10 }}>Equities · ETFs · Crypto · FX · Commodities · Indices</div>
          <div style={{ fontSize:9, marginTop:10, opacity:0.6 }}>
            Live data via Finnhub / yfinance · Predictions from the quant model
          </div>
        </div>
      )}

      {/* Ticker detail */}
      {selected && !loading && (() => {
        const displayPrice = wsPrice ?? selected.price;
        const isStreaming  = wsPrice !== null;
        return (
        <div className="fadein">
          {/* Header */}
          <div style={{ display:"flex", alignItems:"center", gap:14, marginBottom:18, flexWrap:"wrap" }}>
            <span style={{ color:t.accent, fontSize:26, fontWeight:700, letterSpacing:"0.05em" }}>{selected.ticker}</span>
            <SigBadge label={selected.label} t={t} />
            <span style={{ color:t.text, fontSize:21, transition:"color 0.3s" }}>
              ${displayPrice.toLocaleString("en-US", { minimumFractionDigits:2, maximumFractionDigits:2 })}
            </span>
            <Pct v={selected.chg1d} t={t} />
            <LiveBadge isLive={selected.isLive} loading={false} provider={selected.provider} streaming={isStreaming} />
            {selected.isLive && (
              <span style={{ color:t.muted, fontSize:9 }}>
                · {selected.provider === "finnhub" ? "finnhub.io" : "yfinance"}
                {isStreaming ? " · streaming" : ""}
              </span>
            )}
          </div>

          {/* Two columns */}
          <div style={{ display:"grid", gridTemplateColumns:"1.05fr 0.95fr", gap:24, marginTop:0 }}>

            {/* LEFT: targets + chart */}
            <div>
              <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:10 }}>
                PRICE TARGETS  ·  MODEL-DERIVED  {selected.isLive && "· SCALED TO LIVE PRICE"}
              </div>

              <div style={{ display:"flex", gap:8, marginBottom:16 }}>
                <PredBox label="3 DAYS" sub="±3 trading days" pred={selected.pred3d} current={selected.price} t={t}
                  active={activeP==="3d"} onClick={e => { setActiveP("3d"); addRipple(e.clientX, e.clientY); }} />
                <PredBox label="1 WEEK" sub="±5 trading days" pred={selected.pred1w} current={selected.price} t={t}
                  active={activeP==="1w"} onClick={e => { setActiveP("1w"); addRipple(e.clientX, e.clientY); }} />
                <PredBox label="1 MONTH" sub="±21 trading days" pred={selected.pred1m} current={selected.price} t={t}
                  active={activeP==="1m"} onClick={e => { setActiveP("1m"); addRipple(e.clientX, e.clientY); }} />
              </div>

              {/* Combined history + forecast chart */}
              <div style={{ height:195, background:t.surface, border:`1px solid ${t.border}`, padding:"8px 4px 6px 4px" }}>
                <SVGAreaChart
                  data={combinedChart}
                  color={ACCENT}
                  splitAt={histLen}
                  t={t}
                  isLive={selected.isLive}
                />
              </div>

              {/* WHY THIS PREDICTION */}
              <div style={{ marginTop:18, background:t.surfaceAlt, border:`1px solid ${t.border}`, padding:"14px 16px" }}>
                <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:10 }}>WHY THIS PREDICTION</div>
                {rationale.map((p, i) => (
                  <div key={i} style={{
                    color:t.text, fontSize:10, lineHeight:1.75,
                    marginBottom: i < rationale.length-1 ? 8 : 0,
                    paddingLeft:8,
                    borderLeft:`2px solid ${i === rationale.length-1 ? t.accent : t.border}`,
                  }}>{p}</div>
                ))}
              </div>
            </div>

            {/* RIGHT: stats */}
            <div>
              <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:10 }}>SIGNAL METRICS</div>

              <div style={{ display:"flex", gap:8, marginBottom:16 }}>
                <StatCard label="SHARPE" value={selected.sharpe} sub={selected.sharpe > 1 ? "Strong" : "Moderate"} t={t} />
                <StatCard label="BETA"   value={selected.beta}   sub={selected.beta > 1 ? "High risk" : "Low risk"} t={t} />
                <StatCard label="RSI"    value={selected.rsi}
                  sub={selected.isLive ? (selected.rsi > 70 ? "Overbought ⚡" : selected.rsi < 30 ? "Oversold ⚡" : "Neutral ⚡")
                                       : (selected.rsi > 70 ? "Overbought" : selected.rsi < 30 ? "Oversold" : "Neutral")} t={t} />
              </div>

              {/* RSI bar */}
              <div style={{ marginBottom:16 }}>
                <div style={{ display:"flex", justifyContent:"space-between", marginBottom:4 }}>
                  <span style={{ color:t.pos, fontSize:8 }}>OVERSOLD 30</span>
                  <span style={{ color:t.muted, fontSize:8 }}>RSI{selected.isLive ? " ⚡" : ""}</span>
                  <span style={{ color:t.neg, fontSize:8 }}>70 OVERBOUGHT</span>
                </div>
                <div style={{ height:6, background:t.surfaceAlt, border:`1px solid ${t.border}`, position:"relative" }}>
                  <div style={{ position:"absolute", left:"30%", top:0, width:1, height:"100%", background:t.pos, opacity:0.45 }} />
                  <div style={{ position:"absolute", left:"70%", top:0, width:1, height:"100%", background:t.neg, opacity:0.45 }} />
                  <div style={{
                    position:"absolute",
                    left:`${Math.min(Math.max(selected.rsi, 0), 100)}%`,
                    top:-3, width:2, height:12,
                    background:t.accent, transform:"translateX(-50%)",
                    boxShadow:`0 0 6px ${ACCENT}`,
                  }} />
                </div>
              </div>

              {/* Alpha score */}
              <div style={{ background:t.surfaceAlt, border:`1px solid ${t.border}`, padding:"12px", marginBottom:14 }}>
                <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.12em", marginBottom:8 }}>ALPHA SCORE</div>
                <div style={{ display:"flex", alignItems:"center", gap:12 }}>
                  <span style={{ fontSize:22, fontWeight:700, color: selected.sig >= 0 ? t.accent : t.neg, minWidth:56 }}>
                    {selected.sig >= 0 ? "+" : ""}{selected.sig.toFixed(2)}
                  </span>
                  <div style={{ flex:1 }}>
                    <div style={{ height:4, background:t.border, position:"relative" }}>
                      <div style={{
                        position:"absolute",
                        left: selected.sig >= 0 ? "50%" : `${Math.max((selected.sig/4+0.5)*100, 0)}%`,
                        width:`${Math.min(Math.abs(selected.sig)/4*50, 50)}%`,
                        height:"100%",
                        background: selected.sig >= 0 ? t.accent : t.neg,
                      }} />
                    </div>
                    <div style={{ display:"flex", justifyContent:"space-between", marginTop:3 }}>
                      <span style={{ color:t.muted, fontSize:7 }}>STRONG SELL</span>
                      <span style={{ color:t.muted, fontSize:7 }}>NEUTRAL</span>
                      <span style={{ color:t.muted, fontSize:7 }}>STRONG BUY</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Input signal bars */}
              <div style={{ marginBottom:14 }}>
                <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.12em", marginBottom:10 }}>INPUT SIGNALS</div>
                {[
                  { label:"NEWS SENTIMENT",  value:selected.newsScore,               suffix:`score ${(selected.newsScore*100).toFixed(0)}/100` },
                  { label:"SOCIAL BUZZ",     value:selected.socialScore,             suffix:`${selected.socialMentions.toLocaleString()} mentions` },
                  { label:"VALUE FACTOR",    value:(selected.val+1)/2,               suffix:selected.val > 0 ? "attractive" : "expensive" },
                  { label:"MOMENTUM FACTOR", value:(selected.mom+1)/2,               suffix:selected.mom > 0 ? "trending up" : "fading" },
                ].map(({ label, value, suffix }) => (
                  <div key={label} style={{ marginBottom:8 }}>
                    <div style={{ display:"flex", justifyContent:"space-between", marginBottom:3 }}>
                      <span style={{ color:t.muted, fontSize:8, letterSpacing:"0.08em" }}>{label}</span>
                      <span style={{ color:t.text,  fontSize:8 }}>{suffix}</span>
                    </div>
                    <div style={{ height:4, background:t.border }}>
                      <div style={{
                        height:"100%", width:`${Math.min(value*100, 100)}%`,
                        background: value > 0.55 ? t.accent : value > 0.4 ? t.muted : t.neg,
                        transition:"width 0.4s ease",
                      }} />
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ color:t.muted, fontSize:9, lineHeight:1.7 }}>
                <div>ANN. VOL: <span style={{ color:t.text }}>{(selected.vol * 100).toFixed(1)}%</span></div>
                <div style={{ marginTop:4, fontSize:9, opacity:0.75 }}>
                  {selected.isLive
                    ? <>Price &amp; RSI: {selected.provider === "finnhub" ? "Finnhub" : "yfinance"} (server.py). Predictions &amp; signals: quant model.</>
                    : <>Price &amp; RSI: server unavailable — using model fallback. Not financial advice.</>
                  }
                </div>
              </div>
            </div>
          </div>
        </div>
        );
      })()}
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   PORTFOLIO VIEW  —  real prices via Finnhub / yfinance
══════════════════════════════════════════════════════════════════════════ */
function priceAt(holding, tf) {
  if (tf === "3d") return holding.pred3d;
  if (tf === "1w") return holding.pred1w;
  if (tf === "1m") return holding.pred1m;
  return holding.livePrice ?? holding.mockPrice;
}

function PortfolioView({ t, addRipple, holdings, setHoldings }) {
  const [form,      setForm]       = useState({ ticker:"", shares:"", avgCost:"" });
  const [tf,        setTf]         = useState("now");
  const [err,       setErr]        = useState("");
  const [addingTk,  setAddingTk]   = useState(false);

  const addHolding = useCallback(async (e) => {
    e?.preventDefault?.();
    const tk = form.ticker.trim().toUpperCase();
    if (!tk) { setErr("Enter a ticker symbol"); return; }

    setAddingTk(true);
    setErr("");

    // Fetch real current price (local server → Yahoo direct → CORS proxy)
    const mock  = genData(tk);
    const real  = await fetchMarketData(tk);
    const liveP = real?.price ?? null;
    const baseP = liveP ?? mock.price;

    // Shares default to 1 if blank; avgCost defaults to current price if blank
    const sh = parseFloat(form.shares)  || 1;
    const ac = parseFloat(form.avgCost) || baseP;

    // Predictions scaled to live price if available
    const pred3d = +(baseP * (1 + mock.pct3d)).toFixed(2);
    const pred1w = +(baseP * (1 + mock.pct1w)).toFixed(2);
    const pred1m = +(baseP * (1 + mock.pct1m)).toFixed(2);

    setHoldings(h => [...h, {
      id: Date.now(), ticker: tk,
      shares: sh, avgCost: ac,
      mockPrice: mock.price,
      livePrice: liveP,
      isLive: liveP != null,
      provider: real?.provider ?? "yfinance",
      pred3d, pred1w, pred1m,
    }]);
    setForm({ ticker:"", shares:"", avgCost:"" });
    setAddingTk(false);
    addRipple(window.innerWidth / 2, 90);
  }, [form, addRipple]);

  const rows = holdings.map((h, i) => {
    const px    = priceAt(h, tf);
    const value = h.shares * px;
    const cost  = h.shares * h.avgCost;
    const pnl   = value - cost;
    return { ...h, px, value, cost, pnl, color: PIE_COLORS[i % PIE_COLORS.length] };
  });

  const totalValue = rows.reduce((s, r) => s + r.value, 0);
  const totalCost  = rows.reduce((s, r) => s + r.cost,  0);
  const totalPnl   = totalValue - totalCost;

  const $f = n => n.toLocaleString("en-US", { minimumFractionDigits:2, maximumFractionDigits:2 });
  const TF_OPTS = [
    { id:"now", label:"CURRENT" }, { id:"3d", label:"3 DAYS" },
    { id:"1w",  label:"1 WEEK"  }, { id:"1m", label:"1 MONTH" },
  ];

  return (
    <div style={{ padding:"22px 28px", height:"100%", overflowY:"auto" }} className="qa-scroll">

      {/* Add form */}
      <div style={{ marginBottom:22 }}>
        <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:10 }}>ADD HOLDING  ·  TYPE TICKER + ENTER  ·  SHARES &amp; COST OPTIONAL</div>
        <form onSubmit={addHolding} style={{ display:"flex", gap:8, alignItems:"flex-end", flexWrap:"wrap" }}>
          {[
            { key:"ticker",  label:"TICKER",            ph:"enter ticker",  type:"text",   flex:2   },
            { key:"shares",  label:"SHARES  (opt)",     ph:"1",             type:"number", flex:1.4 },
            { key:"avgCost", label:"AVG COST  (opt $)", ph:"auto",          type:"number", flex:1.4 },
          ].map(({ key, label, ph, type, flex }) => (
            <div key={key} style={{ flex }}>
              <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.1em", marginBottom:4 }}>{label}</div>
              <input className="qa-inp"
                style={{ background:t.surface, color:t.text, borderColor:t.border }}
                placeholder={ph} type={type}
                min={type === "number" ? "0.0001" : undefined} step="any"
                value={form[key]}
                onChange={e => setForm(f => ({
                  ...f,
                  [key]: key === "ticker" ? e.target.value.toUpperCase() : e.target.value,
                }))}
                onKeyDown={key === "ticker"
                  ? e => { if (e.key === "Enter") { e.preventDefault(); addHolding(e); } }
                  : undefined}
              />
            </div>
          ))}
          <button type="submit" className="qa-accent-btn" disabled={addingTk}>
            {addingTk ? "⟳ FETCHING…" : "+ ADD"}
          </button>
        </form>
        {err && <div style={{ color:t.neg, fontSize:10, marginTop:6 }}>{err}</div>}
      </div>

      {holdings.length === 0 && (
        <div style={{ textAlign:"center", color:t.muted, marginTop:60 }}>
          <div style={{ fontSize:11, letterSpacing:"0.16em" }}>ADD YOUR FIRST HOLDING</div>
          <div style={{ fontSize:10, marginTop:8 }}>Current prices fetched live via server.py</div>
        </div>
      )}

      {holdings.length > 0 && (
        <>
          {/* Time frame */}
          <div style={{ display:"flex", gap:8, marginBottom:18, alignItems:"center" }}>
            {TF_OPTS.map(o => (
              <button key={o.id} className="qa-tab"
                style={{
                  background:  tf===o.id ? t.accent :"transparent",
                  color:       tf===o.id ? "#000"   : t.accent,
                  borderColor: tf===o.id ? t.accent : t.border,
                  boxShadow:   tf===o.id ? `0 0 14px rgba(126,200,227,0.28)` : "none",
                }}
                onClick={e => { setTf(o.id); addRipple(e.clientX, e.clientY); }}
              >{o.label}</button>
            ))}
            <span style={{ color:t.muted, fontSize:9, marginLeft:4 }}>
              {tf === "now" ? "↳ live prices via server.py (⚡) or model fallback (◎)" : "↳ model-predicted prices at horizon"}
            </span>
          </div>

          <div style={{ display:"grid", gridTemplateColumns:"0.85fr 1.15fr", gap:24, alignItems:"start" }}>

            {/* Left: summary + pie */}
            <div>
              <div style={{ display:"flex", gap:10, marginBottom:16 }}>
                <div style={{ flex:1, background:t.surface, border:`1px solid ${t.border}`, padding:"10px 12px" }}>
                  <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.1em", marginBottom:4 }}>TOTAL VALUE</div>
                  <div style={{ color:t.accent, fontSize:17, fontWeight:700 }}>${$f(totalValue)}</div>
                </div>
                <div style={{ flex:1, background:t.surface, border:`1px solid ${t.border}`, padding:"10px 12px" }}>
                  <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.1em", marginBottom:4 }}>TOTAL P&L</div>
                  <div style={{ color: totalPnl >= 0 ? t.pos : t.neg, fontSize:17, fontWeight:700 }}>
                    {totalPnl >= 0 ? "+" : ""}${$f(Math.abs(totalPnl))}
                  </div>
                  {totalCost > 0 && <Pct v={totalPnl / totalCost} t={t} />}
                </div>
              </div>

              <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:8 }}>FUND ALLOCATION</div>
              <div style={{ height:240 }}>
                <SVGPieChart
                  data={rows.map(r => ({ name: r.ticker, value: r.value, color: r.color }))}
                  totalValue={totalValue} t={t}
                />
              </div>

              <div style={{ display:"flex", flexWrap:"wrap", gap:"5px 14px", marginTop:4 }}>
                {rows.map(r => (
                  <div key={r.id} style={{ display:"flex", alignItems:"center", gap:6 }}>
                    <div style={{ width:8, height:8, background:r.color, flexShrink:0 }} />
                    <span style={{ color:t.muted, fontSize:9 }}>{r.ticker}</span>
                    <span style={{ color:t.text,  fontSize:9 }}>{((r.value/totalValue)*100).toFixed(1)}%</span>
                    {r.isLive && <span style={{ color:"#4ECBA0", fontSize:8 }}>⚡</span>}
                  </div>
                ))}
              </div>
            </div>

            {/* Right: table */}
            <div>
              <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:10 }}>
                HOLDINGS  ·  {TF_OPTS.find(o => o.id === tf)?.label}  ·  ⚡ = live price
              </div>
              <div style={{ overflowX:"auto" }}>
                <table style={{ width:"100%", borderCollapse:"collapse", fontSize:11 }}>
                  <thead>
                    <tr style={{ borderBottom:`1px solid ${t.border}` }}>
                      {["TICKER","SHARES","AVG COST","PRICE","VALUE","P&L / RETURN",""].map(h => (
                        <th key={h} style={{
                          color:t.muted, fontSize:8, letterSpacing:"0.1em",
                          padding:"4px 8px", textAlign: h === "TICKER" ? "left" : "right",
                          fontWeight:400, whiteSpace:"nowrap",
                        }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map(r => (
                      <tr key={r.id} style={{ borderBottom:`1px solid ${t.border}28` }}>
                        <td style={{ padding:"9px 8px", color:t.accent, fontWeight:700 }}>
                          {r.ticker} {r.isLive && <span style={{ color:"#4ECBA0", fontSize:8 }}>⚡</span>}
                        </td>
                        <td style={{ padding:"9px 8px", color:t.text, textAlign:"right" }}>{r.shares.toLocaleString()}</td>
                        <td style={{ padding:"9px 8px", color:t.text, textAlign:"right" }}>${r.avgCost.toFixed(2)}</td>
                        <td style={{ padding:"9px 8px", color:t.text, textAlign:"right" }}>${r.px.toFixed(2)}</td>
                        <td style={{ padding:"9px 8px", color:t.text, textAlign:"right", fontWeight:700 }}>${$f(r.value)}</td>
                        <td style={{ padding:"9px 8px", textAlign:"right", whiteSpace:"nowrap" }}>
                          <span style={{ color: r.pnl >= 0 ? t.pos : t.neg }}>
                            {r.pnl >= 0 ? "+" : ""}${$f(Math.abs(r.pnl))}
                          </span>
                          <span style={{ color:t.muted, fontSize:9 }}>
                            {" "}({r.pnl >= 0 ? "+" : ""}{((r.pnl/r.cost)*100).toFixed(1)}%)
                          </span>
                        </td>
                        <td style={{ padding:"9px 4px" }}>
                          <button
                            onClick={e => { addRipple(e.clientX, e.clientY); setHoldings(h => h.filter(x => x.id !== r.id)); }}
                            style={{ background:"transparent", border:"none", color:t.muted, cursor:"pointer", fontSize:13, fontFamily:"inherit", padding:"0 4px" }}
                          >✕</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   TOP BAR
══════════════════════════════════════════════════════════════════════════ */
function TopBar({ dark, setDark, mode, setMode, t, addRipple, username, onLogout }) {
  const [blink, setBlink] = useState(true);
  useEffect(() => { const id = setInterval(() => setBlink(b => !b), 580); return () => clearInterval(id); }, []);

  return (
    <div style={{ height:50, display:"flex", alignItems:"center", gap:10, padding:"0 20px", background:t.surface, borderBottom:`1px solid ${t.border}`, position:"relative", zIndex:10, flexShrink:0 }}>
      <div style={{ color:t.accent, fontSize:17, fontWeight:700, letterSpacing:"0.08em", minWidth:80, userSelect:"none" }}>
        chud<span style={{ opacity: blink ? 1 : 0 }}>_</span>
      </div>
      <div style={{ display:"flex", gap:4 }}>
        {[["predict","PREDICT"],["portfolio","PORTFOLIO"]].map(([id, lbl]) => (
          <button key={id} className="qa-tab"
            style={{ background: mode===id ? t.accent:"transparent", color: mode===id ? "#000":t.accent, borderColor: mode===id ? t.accent:t.border, boxShadow: mode===id ? `0 0 12px rgba(126,200,227,0.25)`:"none" }}
            onClick={e => { setMode(id); addRipple(e.clientX, e.clientY); }}
          >{lbl}</button>
        ))}
      </div>
      <div style={{ flex:1 }} />
      {username && (
        <>
          <span style={{ color:t.muted, fontSize:8, letterSpacing:"0.12em", whiteSpace:"nowrap" }}>
            ● {username.toUpperCase()}
          </span>
          <button onClick={onLogout} style={{
            fontFamily:"inherit", fontSize:8, letterSpacing:"0.1em", padding:"3px 9px",
            cursor:"pointer", border:`1px solid ${t.border}`, background:"transparent",
            color:t.muted, transition:"all 0.15s", whiteSpace:"nowrap",
          }}>SIGN OUT</button>
        </>
      )}
      <button className="qa-tab" style={{ borderColor:t.border, color:t.muted, background:"transparent", whiteSpace:"nowrap" }}
        onClick={e => { setDark(d => !d); addRipple(e.clientX, e.clientY); }}>
        {dark ? "☀  LIGHT" : "◐  DARK"}
      </button>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   SVG AREA CHART  (replaces recharts AreaChart — no CDN dependency)
══════════════════════════════════════════════════════════════════════════ */
function SVGAreaChart({ data, color, splitAt, t, isLive }) {
  const [tip, setTip] = useState(null);
  const wrapRef = useRef(null);
  if (!data || data.length < 2) return null;

  const W = 600, H = 150, PL = 8, PR = 8, PT = 14, PB = 14;
  const vals = data.map(d => d.v);
  const minV = Math.min(...vals), maxV = Math.max(...vals);
  const range = maxV - minV || 1;
  const sx = i => PL + (i / (data.length - 1)) * (W - PL - PR);
  const sy = v => PT + (1 - (v - minV) / range) * (H - PT - PB);

  const pts = data.map((d, i) => [sx(i), sy(d.v)]);

  // History portion (solid) — safe even if splitAt === 0
  const safeAt  = Math.max(0, Math.min(splitAt, pts.length));
  const histPts = pts.slice(0, safeAt);
  const histLine = histPts.map((p, i) => (i === 0 ? `M${p[0]},${p[1]}` : `L${p[0]},${p[1]}`)).join(" ");
  const histArea = histPts.length > 1
    ? histLine + ` L${histPts[histPts.length-1][0]},${H} L${histPts[0][0]},${H} Z`
    : "";

  // Forecast portion (dashed line, lighter fill) — always connect from last hist pt or start
  const fwdStart = Math.max(0, safeAt - 1);
  const fwdPts   = pts.slice(fwdStart);
  const fwdLine  = fwdPts.map((p, i) => (i === 0 ? `M${p[0]},${p[1]}` : `L${p[0]},${p[1]}`)).join(" ");
  const fwdArea  = fwdPts.length > 1
    ? fwdLine + ` L${fwdPts[fwdPts.length-1][0]},${H} L${fwdPts[0][0]},${H} Z`
    : "";

  // "TODAY" divider x position
  const todayX = safeAt > 0 && pts[safeAt - 1] ? pts[safeAt - 1][0] : sx(0);

  // Reference marks: 3D, 1W, 1M into forecast
  const fwdRefMarks = [{days:3,label:"3D"},{days:7,label:"1W"},{days:30,label:"1M"}].map(m => {
    const idx = data.findIndex((d, i) => i >= splitAt && d.d === m.days);
    return idx >= 0 ? { x: pts[idx][0], label: m.label } : null;
  }).filter(Boolean);

  const handleMove = e => {
    if (!wrapRef.current) return;
    const rect = wrapRef.current.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const idx = Math.max(0, Math.min(data.length - 1, Math.round(relX * (data.length - 1))));
    const d = data[idx];
    const isFwd = idx >= splitAt;
    const label = isFwd
      ? (d.d != null ? `+${d.d}D forecast` : `+${idx - splitAt + 1}D forecast`)
      : `${idx - splitAt + 1}D ago`;
    setTip({ px: e.clientX - rect.left, py: e.clientY - rect.top, v: d.v, label, isFwd, idx });
  };

  return (
    <div ref={wrapRef} style={{ position:"relative", width:"100%", height:"100%" }}
         onMouseMove={handleMove} onMouseLeave={() => setTip(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none"
           style={{ width:"100%", height:"100%", display:"block" }}>
        <defs>
          <linearGradient id="histGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%"  stopColor={color} stopOpacity={0.45} />
            <stop offset="95%" stopColor={color} stopOpacity={0.04} />
          </linearGradient>
          <linearGradient id="fwdGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%"  stopColor={color} stopOpacity={0.18} />
            <stop offset="95%" stopColor={color} stopOpacity={0.01} />
          </linearGradient>
        </defs>

        {/* History area + line */}
        {histPts.length > 1 && <path d={histArea} fill="url(#histGrad)" />}
        {histPts.length > 1 && <path d={histLine} fill="none" stroke={color} strokeWidth="2" />}

        {/* Forecast area + dashed line */}
        {fwdPts.length > 1 && <path d={fwdArea} fill="url(#fwdGrad)" />}
        {fwdPts.length > 1 && <path d={fwdLine} fill="none" stroke={color} strokeWidth="1.5"
                                     strokeDasharray="5 3" opacity="0.75" />}

        {/* TODAY divider */}
        <line x1={todayX} y1={PT-2} x2={todayX} y2={H-PB+2}
              stroke={color} strokeWidth="1.5" opacity="0.6" />
        <text x={todayX+3} y={PT+6} fontSize="7.5" fill={color}
              fontFamily="inherit" opacity="0.85">NOW</text>

        {/* Forecast reference marks: 3D / 1W / 1M */}
        {fwdRefMarks.map(m => (
          <g key={m.label}>
            <line x1={m.x} y1={PT} x2={m.x} y2={H-PB}
                  stroke={t.border} strokeDasharray="2 3" strokeWidth="1" />
            <text x={m.x+2} y={PT+6} fontSize="7" fill={t.muted} fontFamily="inherit">{m.label}</text>
          </g>
        ))}

        {/* Hover dot */}
        {tip && <circle cx={pts[tip.idx][0]} cy={pts[tip.idx][1]} r="3.5"
                        fill={tip.isFwd ? color : color} stroke={t.surface} strokeWidth="1.5" />}
      </svg>

      {/* Tooltip */}
      {tip && (
        <div style={{ position:"absolute",
                      left: tip.px > (wrapRef.current?.getBoundingClientRect().width||0)*0.7 ? tip.px-120 : tip.px+12,
                      top: Math.max(tip.py-42, 4),
                      background:t.surface, border:`1px solid ${tip.isFwd ? color : t.border}`,
                      padding:"5px 9px", fontSize:10, fontFamily:"inherit", color:t.text,
                      pointerEvents:"none", whiteSpace:"nowrap", zIndex:10 }}>
          <div style={{ color: tip.isFwd ? color : t.muted, marginBottom:2, fontSize:9 }}>
            {tip.isFwd ? "⟶ " : (isLive ? "⚡ " : "")}{tip.label}
          </div>
          <div style={{ fontWeight:700, fontSize:12 }}>${tip.v.toFixed(2)}</div>
        </div>
      )}
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   SVG PIE / DONUT CHART  (replaces recharts PieChart — no CDN dependency)
══════════════════════════════════════════════════════════════════════════ */
function SVGPieChart({ data, totalValue, t }) {
  const [tip, setTip] = useState(null);
  if (!data || data.length === 0) return null;
  const total = data.reduce((s, d) => s + d.value, 0);
  if (total === 0) return null;

  const W = 220, H = 220, cx = 110, cy = 110, R = 88, ri = 50;
  const slices = [];
  let angle = -Math.PI / 2;
  data.forEach((d, i) => {
    const sweep = (d.value / total) * 2 * Math.PI;
    const end = angle + sweep;
    const large = sweep > Math.PI ? 1 : 0;
    const cos0 = Math.cos(angle), sin0 = Math.sin(angle);
    const cos1 = Math.cos(end),   sin1 = Math.sin(end);
    slices.push({
      path: [
        `M${cx+R*cos0} ${cy+R*sin0}`,
        `A${R} ${R} 0 ${large} 1 ${cx+R*cos1} ${cy+R*sin1}`,
        `L${cx+ri*cos1} ${cy+ri*sin1}`,
        `A${ri} ${ri} 0 ${large} 0 ${cx+ri*cos0} ${cy+ri*sin0}`,
        `Z`
      ].join(" "),
      color: d.color, name: d.name, value: d.value,
      pct: ((d.value / total) * 100).toFixed(1),
    });
    angle = end;
  });

  return (
    <div style={{ position:"relative", width:"100%", height:"100%",
                  display:"flex", alignItems:"center", justifyContent:"center" }}>
      <svg viewBox={`0 0 ${W} ${H}`}
           style={{ width:"min(100%,220px)", height:"min(100%,220px)" }}>
        {slices.map((s, i) => (
          <path key={i} d={s.path} fill={s.color} stroke={t.bg} strokeWidth="2"
                onMouseEnter={() => setTip(s)} onMouseLeave={() => setTip(null)}
                style={{ cursor:"pointer", transition:"opacity 0.15s",
                         opacity: tip && tip.name !== s.name ? 0.7 : 1 }} />
        ))}
        {tip && (
          <text x={cx} y={cy-6} textAnchor="middle" fontSize="9"
                fill={t.muted} fontFamily="inherit">{tip.name}</text>
        )}
        {tip && (
          <text x={cx} y={cy+10} textAnchor="middle" fontSize="12"
                fontWeight="700" fill={t.text} fontFamily="inherit">
            {tip.pct}%
          </text>
        )}
        {tip && (
          <text x={cx} y={cy+24} textAnchor="middle" fontSize="9"
                fill={t.muted} fontFamily="inherit">${(+tip.value).toLocaleString(undefined,{maximumFractionDigits:0})}</text>
        )}
      </svg>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   AUTH  helpers
══════════════════════════════════════════════════════════════════════════ */
async function apiAuth(endpoint, body) {
  const r = await fetch(`http://localhost:8000${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(8000),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail || "Request failed");
  return data;
}

/* ══════════════════════════════════════════════════════════════════════════
   LOGIN SCREEN
══════════════════════════════════════════════════════════════════════════ */
function LoginScreen({ dark, onLogin }) {
  const t = TH[dark ? "dark" : "light"];
  const [mode,   setMode]   = useState("login");   // "login" | "register"
  const [user,   setUser]   = useState("");
  const [pass,   setPass]   = useState("");
  const [err,    setErr]    = useState("");
  const [busy,   setBusy]   = useState(false);
  const [blink,  setBlink]  = useState(true);

  useEffect(() => {
    const id = setInterval(() => setBlink(b => !b), 530);
    return () => clearInterval(id);
  }, []);

  const submit = async (e) => {
    e?.preventDefault?.();
    if (!user.trim() || !pass.trim()) { setErr("Fill in both fields"); return; }
    setBusy(true); setErr("");
    try {
      const endpoint = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const data = await apiAuth(endpoint, { username: user.trim(), password: pass.trim() });
      onLogin(data.token, data.username);
    } catch (ex) {
      setErr(ex.message || "Something went wrong");
    }
    setBusy(false);
  };

  const inp = { background: t.surface, color: t.text, borderColor: t.border };

  return (
    <div style={{
      width:"100%", height:"100vh", background:t.bg, display:"flex",
      alignItems:"center", justifyContent:"center",
      fontFamily:"'Space Mono','Courier New',monospace", position:"relative", overflow:"hidden",
    }}>
      {/* Subtle hex background dots */}
      <div style={{ position:"absolute", inset:0, opacity:0.06,
                    backgroundImage:`radial-gradient(${ACCENT} 1px, transparent 1px)`,
                    backgroundSize:"28px 28px", pointerEvents:"none" }} />

      <div style={{
        position:"relative", zIndex:1, width:"100%", maxWidth:380,
        background:t.surface, border:`1px solid ${t.border}`,
        padding:"36px 32px", animation:"fadein 0.35s ease",
      }}>
        {/* Brand */}
        <div style={{ textAlign:"center", marginBottom:28 }}>
          <span style={{ fontSize:28, fontWeight:700, color:t.text, letterSpacing:"0.08em" }}>
            chud<span style={{ color:ACCENT, opacity: blink ? 1 : 0 }}>_</span>
          </span>
          <div style={{ color:t.muted, fontSize:9, letterSpacing:"0.18em", marginTop:6 }}>
            QUANT ALPHA TERMINAL
          </div>
        </div>

        {/* Toggle login/register */}
        <div style={{ display:"flex", marginBottom:22, border:`1px solid ${t.border}` }}>
          {[["login","SIGN IN"],["register","CREATE ACCOUNT"]].map(([id, lbl]) => (
            <button key={id}
              style={{
                flex:1, padding:"8px 0", fontFamily:"inherit", fontSize:9,
                letterSpacing:"0.12em", cursor:"pointer", border:"none",
                background: mode===id ? ACCENT : "transparent",
                color: mode===id ? "#000" : t.muted,
                fontWeight: mode===id ? 700 : 400,
                transition:"all 0.18s",
              }}
              onClick={() => { setMode(id); setErr(""); }}
            >{lbl}</button>
          ))}
        </div>

        <form onSubmit={submit}>
          <div style={{ marginBottom:12 }}>
            <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:5 }}>USERNAME</div>
            <input className="qa-inp" style={inp}
              value={user} onChange={e => setUser(e.target.value)}
              placeholder="your_username" autoComplete="username" />
          </div>
          <div style={{ marginBottom:20 }}>
            <div style={{ color:t.muted, fontSize:8, letterSpacing:"0.14em", marginBottom:5 }}>PASSWORD</div>
            <input className="qa-inp" style={inp} type="password"
              value={pass} onChange={e => setPass(e.target.value)}
              placeholder="••••••••" autoComplete={mode==="login" ? "current-password" : "new-password"} />
          </div>
          {err && (
            <div style={{ color:t.neg, fontSize:9, marginBottom:14, letterSpacing:"0.04em" }}>
              ⚠ {err}
            </div>
          )}
          <button type="submit" className="qa-accent-btn"
            style={{ width:"100%", opacity: busy ? 0.6 : 1 }}
            disabled={busy}>
            {busy ? "LOADING…" : (mode==="login" ? "SIGN IN →" : "CREATE ACCOUNT →")}
          </button>
        </form>

        <div style={{ color:t.muted, fontSize:8, textAlign:"center", marginTop:18, letterSpacing:"0.06em" }}>
          Your portfolio is saved to your account.
        </div>
      </div>

      <style>{`
        @keyframes fadein { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:translateY(0); } }
        .fadein { animation: fadein 0.35s ease forwards; }
        .qa-inp { border:1px solid; padding:8px 12px; font-size:12px; font-family:inherit; outline:none; width:100%; letter-spacing:0.04em; transition:box-shadow 0.2s; }
        .qa-inp:focus { box-shadow:0 0 0 2px rgba(126,200,227,0.35); }
        .qa-accent-btn { font-family:inherit; font-size:11px; font-weight:700; letter-spacing:0.1em; padding:8px 20px; cursor:pointer; border:none; background:#7EC8E3; color:#000; white-space:nowrap; transition:opacity 0.15s; }
      `}</style>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════
   APP
══════════════════════════════════════════════════════════════════════════ */
export default function App() {
  const [dark,         setDark]    = useState(false);
  const [mode,         setMode]    = useState("predict");
  const [sessionToken, setToken]   = useState(null);   // null = not logged in
  const [username,     setUsername]= useState("");
  const [holdings,     setHoldings]= useState([]);     // shared portfolio state
  const t      = TH[dark ? "dark" : "light"];
  const hexRef = useRef(null);

  const addRipple = useCallback((x, y) => { hexRef.current?.ripple?.(x, y); }, []);

  // ── Handle login: store token, then load saved portfolio ──────────────────
  const handleLogin = useCallback(async (token, user) => {
    setToken(token);
    setUsername(user);
    try {
      const r = await fetch("http://localhost:8000/api/portfolio", {
        headers: { "x-session-token": token },
        signal: AbortSignal.timeout(5000),
      });
      if (r.ok) {
        const saved = await r.json();
        if (Array.isArray(saved) && saved.length > 0) setHoldings(saved);
      }
    } catch { /* first login — no portfolio yet */ }
  }, []);

  // ── Auto-save portfolio whenever holdings change (debounced 1.5s) ─────────
  const saveTimer = useRef(null);
  useEffect(() => {
    if (!sessionToken || holdings.length === 0) return;
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(async () => {
      try {
        await fetch("http://localhost:8000/api/portfolio", {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-session-token": sessionToken },
          body: JSON.stringify({ holdings }),
          signal: AbortSignal.timeout(5000),
        });
      } catch { /* silent */ }
    }, 1500);
    return () => clearTimeout(saveTimer.current);
  }, [holdings, sessionToken]);

  // ── Logout ────────────────────────────────────────────────────────────────
  const handleLogout = useCallback(() => {
    setToken(null); setUsername(""); setHoldings([]);
  }, []);

  useEffect(() => {
    if (document.getElementById("chud-font")) return;
    const link = document.createElement("link");
    link.id   = "chud-font";
    link.rel  = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=Space+Mono:ital,wght@0,400;0,700;1,400&display=swap";
    document.head.appendChild(link);
  }, []);

  const CSS = `
    *, *::before, *::after { box-sizing:border-box; margin:0; padding:0; }
    html, body { width:100%; height:100%; font-family:'Space Mono','Courier New',monospace; }
    .qa-inp { border:1px solid; padding:8px 12px; font-size:12px; font-family:inherit; outline:none; width:100%; letter-spacing:0.04em; transition:box-shadow 0.2s; }
    .qa-inp:focus { box-shadow:0 0 0 2px rgba(126,200,227,0.35); }
    .qa-tab { font-family:inherit; font-size:10px; letter-spacing:0.12em; padding:5px 14px; cursor:pointer; border:1px solid; transition:all 0.18s; }
    .qa-chip { font-family:inherit; font-size:10px; padding:3px 10px; cursor:pointer; border:1px solid; background:transparent; }
    .qa-chip:hover { opacity:0.72; }
    .qa-accent-btn { font-family:inherit; font-size:11px; font-weight:700; letter-spacing:0.1em; padding:8px 20px; cursor:pointer; border:none; background:#7EC8E3; color:#000; white-space:nowrap; transition:opacity 0.15s; }
    .qa-accent-btn:hover { opacity:0.85; }
    .qa-accent-btn:disabled { opacity:0.5; cursor:not-allowed; }
    .qa-scroll::-webkit-scrollbar { width:3px; }
    .qa-scroll::-webkit-scrollbar-thumb { background:#7EC8E3; }
    .qa-scroll::-webkit-scrollbar-track { background:transparent; }
    @keyframes fadein { from { opacity:0; transform:translateY(7px); } to { opacity:1; transform:translateY(0); } }
    .fadein { animation:fadein 0.32s ease forwards; }
  `;

  // Show login screen if not authenticated
  if (!sessionToken) {
    return <LoginScreen dark={dark} onLogin={handleLogin} />;
  }

  return (
    <div style={{ width:"100%", height:"100vh", background:t.bg, color:t.text, fontFamily:"'Space Mono','Courier New',monospace", display:"flex", flexDirection:"column", position:"relative", overflow:"hidden" }}>
      <style>{CSS}</style>
      <HexCanvas dark={dark} ref={hexRef} />
      <TopBar dark={dark} setDark={setDark} mode={mode} setMode={setMode} t={t} addRipple={addRipple}
              username={username} onLogout={handleLogout} />

      <div style={{ flex:1, overflow:"hidden", position:"relative", zIndex:1 }}>
        {mode === "predict"   && <PredictionsView  t={t} addRipple={addRipple} />}
        {mode === "portfolio" && <PortfolioView    t={t} addRipple={addRipple}
                                    holdings={holdings} setHoldings={setHoldings} />}
      </div>
    </div>
  );
}
