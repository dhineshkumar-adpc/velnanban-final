"""Zerodha Kite Connect: data படிக்க மட்டும். Order function எதுவும் இல்லை."""
import datetime as dt, json, os, time
from pathlib import Path
import pandas as pd
import engine as E
import angel as N

DIR = Path(os.environ.get("APPDATA", Path.home())) / "VelNanban"
KEYS, SESSION = DIR / "kite.json", DIR / "kite_session.json"
TOKENS = {"^NSEI": 256265, "^BSESN": 265}
client = None
enabled = False


def _new():
    from kiteconnect import KiteConnect
    keys = json.loads(KEYS.read_text(encoding="utf-8-sig"))
    return KiteConnect(api_key=keys["api_key"]), keys["api_secret"]


def start():
    """இன்றைய session இருந்தால் எடு; இல்லையெனில் login URL கொடு. Key இல்லையெனில் None."""
    global client
    try:
        if not KEYS.exists():
            DIR.mkdir(parents=True, exist_ok=True)
            KEYS.write_text(json.dumps({"api_key": "", "api_secret": ""}), encoding="utf-8")
        k = _new()[0]
        if not k.api_key:
            return None
        try:
            saved = json.loads(SESSION.read_text())
            if saved["day"] == str(dt.datetime.now(E.IST).date()):
                k.set_access_token(saved["token"])
                k.profile()
                client = k
                return None
        except Exception:
            pass
        return k.login_url()
    except Exception:
        return None


def login(request_token):
    global client
    k, secret = _new()
    token = k.generate_session(request_token, api_secret=secret)["access_token"]
    k.set_access_token(token)
    SESSION.write_text(json.dumps({"day": str(dt.datetime.now(E.IST).date()), "token": token}))
    client = k


QUOTES = {"^NSEI": "NSE:NIFTY 50", "^BSESN": "BSE:SENSEX"}
_good = {}                                       # கடைசியாக வெற்றி பெற்ற Angel history
HISTORY_SEC, YAHOO_SEC = 60, 10
ANGEL_HISTORY_SEC = 300      # அடிக்கடி கேட்டால் server block செய்யும்
_cache = {}


def _cached(key, seconds, get):
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < seconds:
        value = hit[1]
    else:
        try:
            value = get()
        except Exception as ex:          # தோல்வியையும் நினைவில் வை; விநாடிக்கு ஒருமுறை கேட்காதே
            value = ex
        _cache[key] = (time.monotonic(), value)
    if isinstance(value, Exception):
        raise value.with_traceback(None)
    return value


def _history(ticker):
    now = dt.datetime.now(E.IST)
    rows = client.historical_data(TOKENS[ticker], now - dt.timedelta(days=10), now, "minute")
    df = pd.DataFrame(rows).rename(columns=str.capitalize)
    df.index = pd.to_datetime(df.pop("Date"), utc=True).dt.tz_convert(E.IST)
    return df


def ltp(ticker):
    """இந்த விநாடி விலை (Kite மட்டும்). இரண்டு index-ம் ஒரே request-ல்."""
    q = _cached("quote", 0.9, lambda: client.ltp(list(QUOTES.values())))
    return float(q[QUOTES[ticker]]["last_price"])


def add_tick(df, price, now):
    """இப்போதைய விலையை நடப்பு 1 நிமிட candle-ல் சேர்."""
    df, t = df.copy(), pd.Timestamp(now).floor("min")
    if len(df) and df.index[-1] >= t:
        t = df.index[-1]
        df.loc[t, ["High", "Low", "Close"]] = max(df.High.iloc[-1], price), min(df.Low.iloc[-1], price), price
    else:
        df.loc[t, ["Open", "High", "Low", "Close"]] = price
    return df


def fetch(ticker):
    """Kite login ஆகியிருந்தால் live data; இல்லையெனில் Yahoo. (data, source)"""
    if client and enabled:
        try:
            df = _cached(("kite", ticker), HISTORY_SEC, lambda: _history(ticker))
            now = dt.datetime.now(E.IST)
            if now.weekday() < 5 and dt.time(9, 15) <= now.time() < dt.time(15, 30):
                df = add_tick(df, ltp(ticker), now)
                _cache[("kite", ticker)] = (_cache[("kite", ticker)][0], df)
            return df, "Kite"
        except Exception:
            pass
    note, k = "", N.keys(DIR) if ticker in N.TOKENS else None
    if k:
        try:
            try:
                df = _cached(("angel", ticker), ANGEL_HISTORY_SEC, lambda: N.history(k, ticker))
                _good[ticker] = (time.monotonic(), df)
                partial = False
            except Exception:
                # chart request block ஆனாலும் live விலை Angel-லிருந்தே
                partial = ticker not in _good or time.monotonic() - _good[ticker][0] > 900
                df = _cached(("yahoo", ticker), YAHOO_SEC, lambda: E.fetch(ticker)) if partial else _good[ticker][1]
            now = dt.datetime.now(E.IST)
            if now.weekday() < 5 and dt.time(9, 15) <= now.time() < dt.time(15, 30):
                price = _cached(("angel-ltp", ticker), 1, lambda: N.ltp(k, ticker))
                df = add_tick(df, price, now)
                if not partial:
                    _good[ticker] = (_good[ticker][0], df)
            return df, "Angel விலை live (chart Yahoo)" if partial else "Angel One (live)"
        except Exception as ex:
            note = f" · Angel fail: {str(ex)[:60]}"
    return _cached(("yahoo", ticker), YAHOO_SEC, lambda: E.fetch(ticker)), "Yahoo (delay)" + note
