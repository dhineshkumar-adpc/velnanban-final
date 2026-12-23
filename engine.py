# Trade Robo: Nifty 50 / Sensex 5-min signal (Supertrend + Heikin-Ashi/50MA/RSI/SAR + price action), Tamil voice.
# Colab-la mudhalla:  !pip -q install gTTS
# Indication mattum, orders podaadhu.
import time, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

SYMBOLS = {"NIFTY 50": "^NSEI", "SENSEX": "^BSESN"}
ST_PERIOD, ST_MULT = 10, 3
TF = 5                    # candle nimidam
MIN_SCORE = 4             # 6-la evvalavu check othu pogaNum
FIRST_ENTRY = dt.time(9, 30)   # 9:15-la trade edukkanum-na dt.time(9, 15)
LAST_ENTRY = dt.time(15, 0)
SQUARE_OFF = dt.time(15, 15)
RR, MAX_LOSSES = 2.0, 2    # trade limit illa: ella chance-um kaattum; 2 SL-ku mela echcharikkai
REFRESH_SEC = 20
IST = ZoneInfo("Asia/Kolkata")
G, R, Y, X = "\033[92m", "\033[91m", "\033[93m", "\033[0m"


def fetch(ticker):
    import yfinance as yf
    df = yf.Ticker(ticker).history(period="5d", interval="1m")
    if df.empty:
        raise RuntimeError("data varala")
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    return df.tz_convert(IST)


def to_5min(df, now):
    bars = df.resample(f"{TF}min", origin="start_day").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
    return bars[bars.index + pd.Timedelta(minutes=TF) <= now]   # closed candles mattum


_memo = {}


def indicators(b):
    """Data மாறாவிட்டால் மறுபடி கணக்கிடாதே."""
    key = hash((b.index.asi8.tobytes(), b[["Open", "High", "Low", "Close"]].to_numpy().tobytes()))
    out = _memo.get(key)
    if out is None:
        if len(_memo) > 32:
            _memo.clear()
        out = _memo[key] = _indicators(b)
    return out


def _indicators(b):
    b = b.copy()
    prev = b.Close.shift()
    tr = pd.concat([b.High - b.Low, (b.High - prev).abs(), (b.Low - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / ST_PERIOD, adjust=False, min_periods=ST_PERIOD).mean()
    mid = (b.High + b.Low) / 2
    up, lo = (mid + ST_MULT * atr).to_numpy(), (mid - ST_MULT * atr).to_numpy()
    close = b.Close.to_numpy()
    line, trend = np.full(len(b), np.nan), np.zeros(len(b), dtype=int)
    fu, fl, d = np.nan, np.nan, 1
    for i in range(len(b)):
        if np.isnan(up[i]):
            continue
        if np.isnan(fu):
            fu, fl = up[i], lo[i]
        else:
            old_u, old_l = fu, fl
            fu = up[i] if up[i] < old_u or close[i - 1] > old_u else old_u
            fl = lo[i] if lo[i] > old_l or close[i - 1] < old_l else old_l
            if d == -1 and close[i] > old_u:
                d = 1
            elif d == 1 and close[i] < old_l:
                d = -1
        trend[i], line[i] = d, fl if d == 1 else fu
    b["st"], b["trend"], b["ma50"] = line, trend, b.Close.rolling(50).mean()
    b["ha"] = heikin_ashi(b)
    d_ = b.Close.diff()
    gain = d_.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-d_.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    b["rsi"] = (100 * gain / (gain + loss)).fillna(50)
    b["sar"], b["sdir"] = psar(b)
    b["struct"], b["pa"] = price_action(b, atr)
    return b


def heikin_ashi(b):
    """+1 பச்சை, -1 சிவப்பு."""
    o, h, l, c = (b[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    close = (o + h + l + c) / 4
    out, op = np.zeros(len(b), dtype=int), None
    for i in range(len(b)):
        op = (o[0] + c[0]) / 2 if op is None else (op + close[i - 1]) / 2
        out[i] = np.sign(close[i] - op)
    return out


def psar(b, step=0.02, top=0.2):
    """Parabolic SAR: (புள்ளி, பக்கம்)."""
    h, l = b.High.to_numpy(), b.Low.to_numpy()
    n = len(b)
    sar, side = np.full(n, np.nan), np.zeros(n, dtype=int)
    if n < 2:
        return sar, side
    d = 1 if h[1] + l[1] >= h[0] + l[0] else -1
    cur, ep, af = (l[0], h[0], step) if d == 1 else (h[0], l[0], step)
    for i in range(1, n):
        cur += af * (ep - cur)
        lows, highs = l[max(i - 2, 0):i], h[max(i - 2, 0):i]
        cur = min(cur, lows.min()) if d == 1 else max(cur, highs.max())
        if (l[i] < cur) if d == 1 else (h[i] > cur):      # திரும்பியது
            d, cur, ep, af = -d, ep, l[i] if d == 1 else h[i], step
        elif (h[i] > ep) if d == 1 else (l[i] < ep):
            ep, af = h[i] if d == 1 else l[i], min(af + step, top)
        sar[i], side[i] = cur, d
    return sar, side


def price_action(b, atr, k=3):
    """ஒவ்வொரு candle-க்கும்: trend அமைப்பு (HH/HL), S/R rejection அல்லது break & retest.
    அந்த candle-க்கு முன் உறுதியான swing-களை மட்டும் பார்க்கும் (எதிர்கால data இல்லை)."""
    o, h, l, c = (b[x].to_numpy() for x in ("Open", "High", "Low", "Close"))
    atr = atr.to_numpy()
    n = len(b)
    struct, pa = np.zeros(n, dtype=int), np.zeros(n, dtype=int)
    highs = [i for i in range(k, n - k) if h[i] == h[i - k:i + k + 1].max()]
    lows = [i for i in range(k, n - k) if l[i] == l[i - k:i + k + 1].min()]
    for i in range(2, n):
        hs = [j for j in highs if i - 150 <= j <= i - k]
        ls = [j for j in lows if i - 150 <= j <= i - k]
        if len(hs) >= 2 and len(ls) >= 2:
            up = h[hs[-1]] > h[hs[-2]] and l[ls[-1]] > l[ls[-2]]
            down = h[hs[-1]] < h[hs[-2]] and l[ls[-1]] < l[ls[-2]]
            struct[i] = 1 if up else -1 if down else 0
        if np.isnan(atr[i]):
            continue
        tol = 0.5 * atr[i]
        levels = [h[j] for j in hs] + [l[j] for j in ls]
        for s in (1, -1):
            body, rng = (c[i] - o[i]) * s, h[i] - l[i]
            if body <= 0 or rng <= 0:
                continue
            tip = l[i] if s == 1 else h[i]
            prev_body = (c[i - 1] - o[i - 1]) * s
            engulf = prev_body < 0 and body > -prev_body and (c[i] - o[i - 1]) * s > 0
            wick = (min(o[i], c[i]) - l[i]) if s == 1 else (h[i] - max(o[i], c[i]))
            hammer = wick >= 2 * body and wick >= 0.6 * rng
            star = ((c[i - 2] - o[i - 2]) * s < 0 and abs(c[i - 1] - o[i - 1]) <= 0.3 * (h[i - 1] - l[i - 1])
                    and (c[i] - (o[i - 2] + c[i - 2]) / 2) * s > 0)
            zone = any(abs(tip - x) <= tol and (c[i] - x) * s > 0
                       and sum(abs(x - y) <= tol for y in levels) >= 3 for x in levels)   # 3 touches
            swings = [h[j] for j in hs[-3:]] if s == 1 else [l[j] for j in ls[-3:]]
            retest = any(abs(tip - x) <= tol and (c[i] - x) * s > 0
                         and ((c[max(i - 12, 0):i] - x) * s > tol).any()
                         and ((c[max(i - 24, 0):max(i - 6, 0)] - x) * s < 0).any() for x in swings)
            if (zone and (engulf or hammer or star)) or retest:
                pa[i] = s
    return struct, pa


def votes(c, s):
    return [n for n, ok in (("Supertrend", c.trend == s), ("Heikin-Ashi", c.ha == s),
                            ("50 MA", (c.Close - c.ma50) * s > 0), ("RSI", (c.rsi - 50) * s > 0),
                            ("SAR", c.sdir == s), ("HH/HL", c.struct == s)) if ok]


def scalp_ready(c, s):
    return c.ha == s and c.sdir == s and (c.Close - c.ma50) * s > 0 and (c.rsi - 50) * s > 0


def setup_info(b, i):
    """Candle i ஒரு chance-ஆ? (பக்கம், காரணம், ஒத்துப்போகும் check எண்ணிக்கை). இல்லையெனில் பக்கம் 0."""
    c, p = b.iloc[i], b.iloc[i - 1]
    rng = c.High - c.Low
    if rng <= 0:
        return 0, "", 0
    strong = abs(c.Close - c.Open) >= 0.5 * rng
    for s in (1, -1):
        if not ((c.Close - c.ma50) * s > 0 and c.sdir == s):     # 50 MA + SAR கட்டாயம்
            continue
        v = votes(c, s)
        if len(v) < MIN_SCORE:
            continue
        why = []
        if scalp_ready(c, s) and not scalp_ready(p, s):
            why.append("Scalp (HA+MA+RSI+SAR)")
        if (strong and c.trend == s and (c.Close - c.Open) * s > 0
                and (c.Close - (p.High if s == 1 else p.Low)) * s > 0):
            why.append("Breakout")
        if c.pa == s:
            why.append("Price Action")
        if why:
            return s, " + ".join(why), len(v)
    return 0, "", 0


def signal(b, i):
    """+1 Call, -1 Put, 0 இல்லை."""
    return setup_info(b, i)[0]


def replay(b, day, log=None):
    """Inniki candles-a varisaiyaa paarthu trade status kandupidikkum."""
    trades, losses, pos, setup = 0, 0, None, None
    last = "WAIT"
    for i in range(1, len(b)):
        t, c = b.index[i], b.iloc[i]
        if t.date() != day:
            continue
        if setup and not pos:          # mundhina candle setup: indha candle break pannudha?
            s = setup["side"]
            trigger = setup["entry"]
            if (c.High > trigger) if s == 1 else (c.Low < trigger):
                fill = max(trigger, c.Open) if s == 1 else min(trigger, c.Open)
                risk = (fill - setup["sl"]) * s
                pos = dict(setup, entry=fill, target=fill + s * RR * risk)
                trades += 1
            setup = None
        if pos:
            s = pos["side"]
            price, why = None, None
            # orey candle-la rendum thottaa stop-loss nu eduthukkum
            if (c.Low <= pos["sl"]) if s == 1 else (c.High >= pos["sl"]):
                price, why = pos["sl"], "STOP-LOSS"
            elif (c.High >= pos["target"]) if s == 1 else (c.Low <= pos["target"]):
                price, why = pos["target"], "TARGET"
            elif c.sdir != s:
                price, why = c.Close, "SAR FLIP"
            elif t.time() >= SQUARE_OFF:
                price, why = c.Close, "TIME EXIT"
            if why:
                pts = (price - pos["entry"]) * s
                losses += pts < 0
                last = f"EXIT: {why} ({pts:+.1f} pts)"
                pos = None
            continue
        closes_at = (t + pd.Timedelta(minutes=TF)).time()
        if FIRST_ENTRY <= closes_at <= LAST_ENTRY:
            s, why, score = setup_info(b, i)
            if s:
                setup = dict(side=s, entry=c.High if s == 1 else c.Low, sl=c.Low if s == 1 else c.High)
                setup["target"] = setup["entry"] + s * RR * abs(setup["entry"] - setup["sl"])
                setup.update(why=why, score=score)
                if log is not None:
                    log.append(dict(time=f"{t:%H:%M}", side=s, why=why, score=score, entry=float(setup["entry"])))
    return pos, setup, last, trades, losses


NAMES = {"NIFTY 50": "நிஃப்டி", "SENSEX": "சென்செக்ஸ்"}
REASON = {"STOP-LOSS": "ஸ்டாப் லாஸ் அடித்தது", "TARGET": "இலக்கு எட்டியது",
          "SAR FLIP": "SAR திரும்பியது", "TIME EXIT": "நேரம் முடிந்தது"}
COLOR = {"call": "#2ee59d", "put": "#ff6b7a", "wait": "#f5c451"}
spoken = {}
heard = set()


def bias(gap):
    if gap > 1: return "call", "பலமான ஏற்றம், கால் பக்கம்"
    if gap > 0.3: return "call", "லேசான ஏற்றம், கால் பக்கம்"
    if gap >= -0.3: return "wait", "தெளிவு இல்லை, டிரேட் வேண்டாம்"
    if gap >= -1: return "put", "லேசான இறக்கம், புட் பக்கம்"
    return "put", "பலமான இறக்கம், புட் பக்கம்"


# ---- Cheat sheet patterns -------------------------------------------------
def candle_patterns(b):
    """கடைசி candle-களில் உள்ள pattern-கள்: [(பெயர், பக்கம் +1/-1/0)]"""
    if len(b) < 10:
        return []
    avg = (b.High - b.Low).iloc[-20:].mean()
    a, p, c = (b.iloc[i] for i in (-3, -2, -1))
    body = lambda k: abs(k.Close - k.Open)
    rng = lambda k: max(k.High - k.Low, 1e-9)
    up = lambda k: k.Close > k.Open
    dn = lambda k: k.Close < k.Open
    top = lambda k: k.High - max(k.Open, k.Close)
    bot = lambda k: min(k.Open, k.Close) - k.Low
    big = lambda k: body(k) >= 0.6 * rng(k) and rng(k) >= 0.8 * avg
    small = lambda k: body(k) <= 0.3 * rng(k)
    mid = lambda k: (k.Open + k.Close) / 2
    hi, lo = lambda k: max(k.Open, k.Close), lambda k: min(k.Open, k.Close)
    near = 0.1 * avg
    before = b.Close.iloc[-2] - b.Close.iloc[-8]     # முந்தைய போக்கு
    fell, rose = before < -avg, before > avg
    out = []
    add = lambda n, s: out.append((n, s))

    # மூன்று candle
    if fell and dn(a) and big(a) and small(p) and up(c) and c.Close > mid(a):
        add("Morning Doji Star" if body(p) <= 0.1 * rng(p) else "Morning Star", 1)
    if rose and up(a) and big(a) and small(p) and dn(c) and c.Close < mid(a):
        add("Evening Doji Star" if body(p) <= 0.1 * rng(p) else "Evening Star", -1)
    if all(up(k) and big(k) for k in (a, p, c)) and a.Close < p.Close < c.Close:
        add("Three White Soldiers", 1)
    if all(dn(k) and big(k) for k in (a, p, c)) and a.Close > p.Close > c.Close:
        add("Three Black Crows", -1)
    if dn(a) and up(p) and hi(p) < hi(a) and lo(p) > lo(a) and up(c) and c.Close > a.Open:
        add("Three Inside Up", 1)
    if up(a) and dn(p) and hi(p) < hi(a) and lo(p) > lo(a) and dn(c) and c.Close < a.Open:
        add("Three Inside Down", -1)
    if dn(a) and up(p) and hi(p) > hi(a) and lo(p) < lo(a) and up(c) and c.Close > p.Close:
        add("Three Outside Up", 1)
    if up(a) and dn(p) and hi(p) > hi(a) and lo(p) < lo(a) and dn(c) and c.Close < p.Close:
        add("Three Outside Down", -1)
    # இரண்டு candle
    if dn(p) and up(c) and hi(c) >= hi(p) and lo(c) <= lo(p) and body(c) > body(p):
        add("Bullish Engulfing", 1)
    if up(p) and dn(c) and hi(c) >= hi(p) and lo(c) <= lo(p) and body(c) > body(p):
        add("Bearish Engulfing", -1)
    if big(p) and dn(p) and up(c) and hi(c) < hi(p) and lo(c) > lo(p):
        add("Bullish Harami", 1)
    if big(p) and up(p) and dn(c) and hi(c) < hi(p) and lo(c) > lo(p):
        add("Bearish Harami", -1)
    if fell and dn(p) and big(p) and up(c) and c.Open <= p.Close and mid(p) < c.Close < p.Open:
        add("Piercing Line", 1)
    if rose and up(p) and big(p) and dn(c) and c.Open >= p.Close and p.Open < c.Close < mid(p):
        add("Dark Cloud Cover", -1)
    if fell and dn(p) and up(c) and abs(p.Low - c.Low) <= near:
        add("Tweezer Bottom", 1)
    if rose and up(p) and dn(c) and abs(p.High - c.High) <= near:
        add("Tweezer Top", -1)
    # ஒரு candle
    if rng(c) >= 0.6 * avg:
        if body(c) <= 0.1 * rng(c):
            if bot(c) >= 0.65 * rng(c): add("Dragonfly Doji", 1)
            elif top(c) >= 0.65 * rng(c): add("Gravestone Doji", -1)
            else: add("Doji", 0)
        elif bot(c) >= 2 * body(c) and top(c) <= 0.15 * rng(c):
            if fell: add("Hammer", 1)
            elif rose: add("Hanging Man", -1)
        elif top(c) >= 2 * body(c) and bot(c) <= 0.15 * rng(c):
            if fell: add("Inverted Hammer", 1)
            elif rose: add("Shooting Star", -1)
        elif body(c) >= 0.9 * rng(c):
            add("Bull Marubozu" if up(c) else "Bear Marubozu", 1 if up(c) else -1)
        elif small(c) and top(c) > body(c) and bot(c) > body(c):
            add("Spinning Top", 0)
    return out[:2]


def pivots(b, k=3):
    """swing high / low: [(index, விலை, +1 high | -1 low)], மாறி மாறி."""
    h, l, out = b.High.to_numpy(), b.Low.to_numpy(), []
    for i in range(k, len(b) - k):
        for val, kind, hit in ((h[i], 1, h[i] == h[i-k:i+k+1].max()), (l[i], -1, l[i] == l[i-k:i+k+1].min())):
            if not hit:
                continue
            if out and out[-1][1 + 1] == kind:
                if (val - out[-1][1]) * kind > 0:
                    out[-1] = (i, val, kind)
            else:
                out.append((i, val, kind))
    return out


def chart_patterns(b):
    """[(பெயர், பக்கம், entry, stop-loss, target)] - இன்னும் உடையாதவை, அல்லது இப்போது உடைந்தவை."""
    b = b.iloc[-80:]
    if len(b) < 30:
        return []
    atr = (b.High - b.Low).iloc[-20:].mean()
    tol, pv, close, n = 0.6 * atr, pivots(b), b.Close.to_numpy(), len(b)
    out = []

    def add(name, s, entry, sl, height, since):
        # ஏற்கனவே பழைய candle-ல் உடைந்திருந்தால் விட்டுவிடு; SL தாண்டினால் pattern செல்லாது
        if any((x - entry) * s > 0 for x in close[since + 1:n - 1]) or (close[-1] - sl) * s <= 0:
            return
        if abs(close[-1] - entry) <= 3 * atr:
            out.append((name, s, entry, sl, entry + s * height))

    for s in (1, -1):      # +1: bottom pattern (Call), -1: top pattern (Put)
        kind = -s
        seq = pv[-6:] if pv and pv[-1][2] == kind else pv[-7:-1]
        if len(seq) < 3 or seq[-1][2] != kind:
            continue
        ext = [x for x in seq if x[2] == kind][-3:]
        neck = [x for x in seq if x[2] == s]
        lows, last = [x[1] for x in ext], ext[-1][0]
        if len(ext) == 3 and neck:
            e1, e2, e3 = lows
            level = (max if s == 1 else min)(x[1] for x in neck[-2:])
            if (e1 - e2) * s > tol and (e3 - e2) * s > tol and abs(e1 - e3) <= 2 * tol:
                add("Inverted Head & Shoulders" if s == 1 else "Head & Shoulders", s, level, e3, abs(level - e2), last)
                continue
            if max(lows) - min(lows) <= tol and abs(level - e3) > 2 * atr:
                add("Triple Bottom" if s == 1 else "Triple Top", s, level, e3 - s * tol, abs(level - e3), last)
                continue
        if len(ext) >= 2:
            e2, e3 = lows[-2:]
            between = [x[1] for x in neck if ext[-2][0] < x[0] < last]
            if between and abs(e2 - e3) <= tol and abs(between[-1] - e3) > 2 * atr:
                add("Double Bottom" if s == 1 else "Double Top", s, between[-1], e3 - s * tol, abs(between[-1] - e3), last)

    hs = [x for x in pv if x[2] == 1][-3:]
    ls = [x for x in pv if x[2] == -1][-3:]
    if len(hs) == 3 and len(ls) == 3 and max(hs[0][0], ls[0][0]) >= n - 45:
        mh, ch = np.polyfit([x[0] for x in hs], [x[1] for x in hs], 1)
        ml, cl = np.polyfit([x[0] for x in ls], [x[1] for x in ls], 1)
        top, bot = mh * (n - 1) + ch, ml * (n - 1) + cl
        first = min(hs[0][0], ls[0][0])
        width = (mh * first + ch) - (ml * first + cl)
        flat = 0.04 * atr
        if 0 < top - bot < 0.8 * width:       # கோடுகள் குறுகுகின்றன
            name, sides = None, ()
            if abs(mh) <= flat and ml > flat: name, sides = "Ascending Triangle", (1,)
            elif abs(ml) <= flat and mh < -flat: name, sides = "Descending Triangle", (-1,)
            elif mh < -flat and ml > flat: name, sides = "Symmetrical Triangle", (1, -1)
            elif mh > flat and ml > flat: name, sides = "Rising Wedge", (-1,)
            elif mh < -flat and ml < -flat: name, sides = "Falling Wedge", (1,)
            since = max(hs[-1][0], ls[-1][0])
            for s in sides:
                add(name, s, top if s == 1 else bot, ls[-1][1] if s == 1 else hs[-1][1], width, since)

    for flag in range(5, 13):      # Flag: வேகமான நகர்வு (pole) + சிறிய எதிர் ஓய்வு
        pole, rest = b.iloc[-flag - 10:-flag], b.iloc[-flag:-1]
        move = pole.Close.iloc[-1] - pole.Open.iloc[0]
        s = 1 if move > 0 else -1
        drift = (rest.Close.iloc[-1] - rest.Close.iloc[0]) * s
        if abs(move) >= 4 * atr and drift < 0 and rest.High.max() - rest.Low.min() <= 0.5 * abs(move):
            entry = rest.High.iloc[-3:].max() if s == 1 else rest.Low.iloc[-3:].min()
            sl = rest.Low.min() if s == 1 else rest.High.max()
            out.append(("Bullish Flag" if s == 1 else "Bearish Flag", s, entry, sl, entry + s * abs(move)))
            break
    return out[:2]


def forming_candle(raw, now):
    """இன்னும் முடியாத 5 நிமிட candle, அது முடிய மீதி விநாடி."""
    start = now.replace(second=0, microsecond=0) - dt.timedelta(minutes=(now.hour * 60 + now.minute - 555) % TF)
    part = raw[raw.index >= start]
    if part.empty:
        return None, 0
    bar = pd.DataFrame({"Open": part.Open.iloc[0], "High": part.High.max(), "Low": part.Low.min(),
                        "Close": part.Close.iloc[-1]}, index=[pd.Timestamp(start)])
    return bar, max(0, int(TF * 60 - (now - start).total_seconds()))


def analyse_patterns(name, raw, now, b):
    """card-ல் காட்ட வரிகள், புதிதாக பேச வேண்டியவை [(key, வாக்கியம்)]."""
    who, lines, says = NAMES[name], [], []
    trend = b.trend.iloc[-1]
    trend_word = "ஏற்றம்" if trend == 1 else "இறக்கம்"
    ma = "மேலே" if b.Close.iloc[-1] > b.ma50.iloc[-1] else "கீழே"
    lines.append(("wait", f"டிரெண்ட் {trend_word} · விலை 50 MA-க்கு {ma}"))
    kind = {1: "call", -1: "put", 0: "wait"}
    word = {1: "கால் பக்கம்", -1: "புட் பக்கம்", 0: "தெளிவு இல்லை"}

    def fit(s):
        if not s: return ""
        return "டிரெண்டுடன் ஒத்துப்போகிறது" if s == trend else "டிரெண்டுக்கு எதிர், கவனம்"

    closed = b[["Open", "High", "Low", "Close"]]
    last_t = closed.index[-1]
    for pat, s in (candle_patterns(closed) if last_t.date() == now.date() else []):
        lines.append((kind[s], f"Candle: <b>{pat}</b> · {word[s]} {fit(s)}"))
        says.append(((name, pat, last_t), f"{who}. {pat} candle வந்துள்ளது. {word[s]}. {fit(s)}."))

    bar, left = forming_candle(raw, now)
    if bar is not None and left <= TF * 30:
        for pat, s in candle_patterns(pd.concat([closed, bar])):
            lines.append((kind[s], f"உருவாகிறது ({left} விநாடி): <b>{pat}</b> · இன்னும் உறுதி இல்லை"))
            says.append(((name, pat, bar.index[0], "forming"),
                         f"கவனம். {who}. {pat} candle உருவாகலாம். இன்னும் உறுதி இல்லை."))

    ltp = raw.Close.iloc[-1]
    for pat, s, entry, sl, target in chart_patterns(closed[closed.index.date == now.date()]):
        broke = (ltp - entry) * s > 0
        where = "மேலே" if s == 1 else "கீழே"
        status = "உடைந்தது, துரத்த வேண்டாம்" if broke else f"{entry:,.1f} {where} போனால்"
        lines.append((kind[s], f"Chart: <b>{pat}</b> · {status}<br>SL {sl:,.1f} · இலக்கு {target:,.1f}"))
        text = (f"{who}. {pat} pattern உடைந்தது." if broke else
                f"தயாராகுங்கள். {who}. {pat} உருவாகிறது. {entry:.0f} {where} போனால் {word[s]}. "
                f"ஸ்டாப் லாஸ் {sl:.0f}. இலக்கு {target:.0f}.")
        says.append(((name, pat, round(entry / 20), broke), text))
    return lines, says


def state(name, raw, now):
    """ஒரு index-இன் இப்போதைய நிலை."""
    s = dict(name=name, kind="wait", title="காத்திருங்கள்", text="இன்னும் சிக்னல் இல்லை.",
             price=None, levels=None, say=None, note="", lines=[], psay=[])
    day = now.date()
    today, before = raw[raw.index.date == day], raw[raw.index.date < day]
    if today.empty or before.empty:
        if len(before):
            s["price"] = before.Close.iloc[-1]      # market மூடியிருந்தால் கடைசி close
        s["text"] = "இன்றைய data இன்னும் வரவில்லை. காட்டுவது கடைசி close விலை."
        return s
    prev_close, ltp = before.Close.iloc[-1], today.Close.iloc[-1]
    gap = (today.Open.iloc[0] - prev_close) / prev_close * 100
    s["price"] = ltp
    s["note"] = f"Gap {gap:+.2f}% · {bias(gap)[1]}"
    if (now - today.index[-1]).total_seconds() > 300:
        s.update(title="Data பழையது", text="டிரேட் எடுக்க வேண்டாம்.")
        return s
    b = indicators(to_5min(raw, now))
    if len(b) < 60:
        s["text"] = "Data போதவில்லை."
        return s
    s["lines"], s["psay"] = analyse_patterns(name, raw, now, b)
    pos, setup, last, trades, losses = replay(b, day)
    p = pos or setup
    who = NAMES[name]
    if p:
        side = "கால்" if p["side"] == 1 else "புட்"
        word = "மேலே" if p["side"] == 1 else "கீழே"
        s["kind"] = "call" if p["side"] == 1 else "put"
        s["levels"] = (p["entry"], p["sl"], p["target"])
        since = today[today.index >= b.index[-1] + pd.Timedelta(minutes=TF)]
        hit_sl = hit_tg = False
        if pos and len(since):
            worst = since.Low.min() if p["side"] == 1 else since.High.max()
            best = since.High.max() if p["side"] == 1 else since.Low.min()
            hit_sl = (worst - p["sl"]) * p["side"] <= 0
            hit_tg = not hit_sl and (best - p["target"]) * p["side"] >= 0
        if hit_sl or hit_tg:
            reason = "ஸ்டாப் லாஸ் அடித்தது" if hit_sl else "இலக்கு எட்டியது"
            s.update(title=reason, text="வெளியேறுங்கள்.")
            s["say"] = f"{who}. {reason}. வெளியேறுங்கள்."
        elif pos:
            s.update(title=f"{side} டிரேட் ஓடுகிறது",
                     text="Entry ஏற்கனவே ஆகிவிட்டது. புதிதாக நுழைய வேண்டாம்.")
            s["say"] = f"{who}. {side} டிரேட் ஓடுகிறது. ஸ்டாப் லாஸ் {p['sl']:.0f}."
        elif (ltp - p["entry"]) * p["side"] > 0:
            if abs(ltp - p["entry"]) <= 0.25 * abs(p["entry"] - p["sl"]):
                s.update(title="இப்போ டிரேட் எடுக்கலாம்", text=f"{side}: {p['entry']:,.1f} உடைந்தது. SL கண்டிப்பா போடு.")
                s["say"] = f"{who}. இப்போ {side} எடுக்கலாம். ஸ்டாப் லாஸ் {p['sl']:.0f}. இலக்கு {p['target']:.0f}."
            else:
                s.update(title="விலை தாண்டிவிட்டது", text="துரத்தி வாங்க வேண்டாம்.")
                s["say"] = f"{who}. விலை தாண்டிவிட்டது. துரத்த வேண்டாம்."
        else:
            s.update(title=f"{side} டிரேட் வரப்போகிறது",
                     text=f"விலை {p['entry']:,.1f} {word} போனால் மட்டும் எடுங்கள்.")
            s["say"] = (f"தயாராகுங்கள். {who}. {side} டிரேட் வரப்போகிறது. "
                        f"{p['entry']:.0f} {word} போனால் எடுங்கள். ஸ்டாப் லாஸ் {p['sl']:.0f}. "
                        f"இலக்கு {p['target']:.0f}.")
    elif now.time() < FIRST_ENTRY:
        s["text"] = f"{FIRST_ENTRY:%H:%M} வரை சந்தையை கவனியுங்கள்."
    elif now.time() > LAST_ENTRY:
        s["text"] = "புதிய டிரேட் வேண்டாம்."
    if not p and FIRST_ENTRY <= now.time() <= LAST_ENTRY:    # candle முடியும் முன் முன்னெச்சரிக்கை
        bar, left = forming_candle(raw, now)
        if bar is not None and 0 < left <= 240:
            f = indicators(pd.concat([to_5min(raw, now)[list(bar.columns)].tail(220), bar]))
            d, why, _ = setup_info(f, len(f) - 1)
            if d:
                side, word = ("கால்", "மேலே") if d == 1 else ("புட்", "கீழே")
                s.update(kind="call" if d == 1 else "put", title=f"ரெடியா இரு: {side}",
                         text=f"{why} உருவாகிறது. இன்னும் உறுதி இல்லை, இப்போ எடுக்காதே.")
                s["say"] = f"ரெடியா இரு. {who}. {side} வாய்ப்பு உருவாகுது. இன்னும் உறுதி இல்லை. candle முடியட்டும்."
    if p:
        s["text"] += f" · {p['why']} · வலிமை {p['score']}/6"
    if losses >= MAX_LOSSES:
        s["note"] += f" · இன்று {losses} ஸ்டாப் லாஸ் — கவனம்"
    if last.startswith("EXIT"):
        reason = next(v for k, v in REASON.items() if k in last)
        s["note"] += f" · கடைசி: {reason}"
        if not p and not s["say"]:
            s["say"] = f"{who}. {reason}. வெளியேறுங்கள்."
    return s


def card(s):
    c = COLOR[s["kind"]]
    price = f"{s['price']:,.2f}" if s["price"] is not None else "—"
    levels = ""
    if s["levels"]:
        cells = "".join(
            f"<div style='flex:1;background:#0d1120;border-radius:12px;padding:8px;text-align:center'>"
            f"<div style='font-size:11px;color:#8b93a7'>{label}</div>"
            f"<div style='font-size:16px;font-weight:700;color:{col}'>{v:,.1f}</div></div>"
            for label, v, col in zip(("நுழைவு", "ஸ்டாப் லாஸ்", "இலக்கு"), s["levels"],
                                     ("#f4f6fb", "#ff6b7a", "#2ee59d")))
        levels = f"<div style='display:flex;gap:8px;margin-top:12px'>{cells}</div>"
    found = "".join(f"<div style='border-left:3px solid {COLOR[k]};padding:4px 8px;margin-top:8px;font-size:13px'>{t}</div>"
                    for k, t in s.get("lines", []))
    levels += found
    return (f"<div style='background:linear-gradient(145deg,#1a2036,#121728);border:1px solid {c}55;"
            f"border-left:4px solid {c};border-radius:18px;padding:16px;margin-top:12px;box-shadow:0 8px 24px #0006'>"
            f"<div style='display:flex;justify-content:space-between'><b style='color:#d9b86c;letter-spacing:1px'>{s['name']}</b>"
            f"<span style='font-size:20px;font-weight:700'>{price}</span></div>"
            f"<div style='color:{c};font-size:19px;font-weight:700;margin-top:8px'>{s['title']}</div>"
            f"<div>{s['text']}</div>{levels}"
            f"<div style='font-size:12px;color:#8b93a7;margin-top:10px'>{s['note']}</div></div>")


def page(states, now):
    robot = ("<svg width='56' height='56' viewBox='0 0 60 60'><circle cx='30' cy='6' r='4' fill='#d9b86c'>"
             "<animate attributeName='opacity' values='1;.2;1' dur='1.2s' repeatCount='indefinite'/></circle>"
             "<rect x='29' y='8' width='2' height='8' fill='#d9b86c'/><rect x='6' y='16' width='48' height='38' rx='12' fill='#2a3252' stroke='#d9b86c'/>"
             "<circle cx='21' cy='32' r='4' fill='#6ee7ff'/><circle cx='39' cy='32' r='4' fill='#6ee7ff'/>"
             "<rect x='21' y='42' width='18' height='4' rx='2' fill='#6ee7ff'><animate attributeName='height' values='2;7;2' dur='.6s' repeatCount='indefinite'/></rect></svg>")
    return ("<div style='max-width:460px;font-family:system-ui,sans-serif;color:#f4f6fb;background:#0b0e1a;padding:16px;border-radius:24px'>"
            f"<div style='display:flex;gap:12px;align-items:center'>{robot}<div>"
            "<div style='font-size:22px;font-weight:800;color:#d9b86c'>டிரேட் ரோபோ</div>"
            f"<div style='font-size:12px;color:#8b93a7'>{now:%d-%m-%Y · %H:%M:%S} IST</div></div></div>"
            + "".join(card(s) for s in states) +
            "<div style='font-size:11px;color:#8b93a7;margin-top:12px'>Index points. இது அறிகுறி மட்டும்; லாபம் உறுதி இல்லை.</div></div>")


def speak(text):
    from IPython.display import Audio, display
    try:
        import io
        from gtts import gTTS
        buf = io.BytesIO()
        gTTS(text, lang="ta").write_to_fp(buf)
        display(Audio(buf.getvalue(), autoplay=True))
    except Exception as e:
        print("குரல் வரவில்லை:", e)


GLOBAL = {"அமெரிக்கா (Dow)": "^DJI", "ஜப்பான் (Nikkei)": "^N225", "ஹாங்காங்": "^HSI",
          "கச்சா எண்ணெய்": "BZ=F", "India VIX": "^INDIAVIX"}


def daily(ticker):
    import yfinance as yf
    return yf.Ticker(ticker).history(period="10d", interval="1d").dropna(subset=["Close"])


def morning():
    """9:00 காலை ஆய்வு, பிறகு 9:12 pre-open bias."""
    from IPython.display import HTML, display
    now = dt.datetime.now(IST)
    if now.weekday() > 4 or now.time() >= dt.time(9, 15):
        return
    nine = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if now < nine:
        print("9:00 மணி வரை காத்திருக்கிறேன்...")
        time.sleep((nine - now).total_seconds())
    today = dt.datetime.now(IST).date()
    rows, closes = "", {}
    for name, ticker in {**SYMBOLS, **GLOBAL}.items():
        try:
            d = daily(ticker)
            d = d[d.index.date < today] if name in SYMBOLS else d
            last, prev = d.Close.iloc[-1], d.Close.iloc[-2]
            chg = (last - prev) / prev * 100
            extra = ""
            if name in SYMBOLS:
                closes[name] = last
                extra = f"<br><small>High {d.High.iloc[-1]:,.0f} · Low {d.Low.iloc[-1]:,.0f}</small>"
            col = "#2ee59d" if chg > 0 else "#ff6b7a"
            rows += (f"<tr><td style='padding:6px'>{name}{extra}</td><td style='padding:6px;text-align:right'>{last:,.2f}</td>"
                     f"<td style='padding:6px;text-align:right;color:{col}'>{chg:+.2f}%</td></tr>")
        except Exception:
            rows += f"<tr><td style='padding:6px'>{name}</td><td colspan=2>data இல்லை</td></tr>"
    display(HTML("<div style='max-width:460px;font-family:system-ui;background:#0b0e1a;color:#f4f6fb;padding:16px;border-radius:24px'>"
                 "<div style='font-size:20px;font-weight:800;color:#d9b86c'>காலை ஆய்வு</div>"
                 f"<table style='width:100%;color:#f4f6fb'>{rows}</table></div>"))
    speak("காலை வணக்கம். காலை ஆய்வு தயார். ஒன்பது பன்னிரண்டுக்கு pre open விலையை கொடுங்கள்.")
    ready = nine.replace(minute=12)
    wait = (ready - dt.datetime.now(IST)).total_seconds()
    if wait > 0:
        time.sleep(wait)
    said = []
    for name, prev_close in closes.items():
        try:
            price = float(input(f"{NAMES[name]} pre-open விலை: ").replace(",", ""))
            gap = (price - prev_close) / prev_close * 100
            said.append(f"{NAMES[name]}. {bias(gap)[1]}.")
            print(f"{NAMES[name]}: gap {gap:+.2f}% · {bias(gap)[1]}")
        except ValueError:
            print("விலை சரியில்லை, தவிர்க்கிறேன்.")
    if said:
        speak(" ".join(said))
    wait = (nine.replace(minute=16) - dt.datetime.now(IST)).total_seconds()
    if wait > 0:
        time.sleep(wait)


def main():
    from IPython.display import HTML, clear_output, display
    speak("வணக்கம். டிரேட் ரோபோ தயார்.")
    time.sleep(4)
    morning()
    while True:
        now = dt.datetime.now(IST)
        states = []
        for name, ticker in SYMBOLS.items():
            try:
                states.append(state(name, fetch(ticker), now))
            except Exception as e:
                states.append(dict(name=name, kind="wait", title="பிழை", text=str(e),
                                   price=None, levels=None, say=None, note=""))
        clear_output(wait=True)
        display(HTML(page(states, now)))
        new = [s["say"] for s in states if s["say"] and spoken.get(s["name"]) != s["say"]]
        for s in states:
            if s["say"]:
                spoken[s["name"]] = s["say"]
        for s in states:
            for key, text in s.get("psay", []):
                if key not in heard:
                    heard.add(key)
                    new.append(text)
        if new:
            speak(" ".join(new))
        if now.weekday() > 4 or now.time() >= dt.time(15, 30):
            break
        time.sleep(30 if new else REFRESH_SEC)


if __name__ == "__main__":
    main()
