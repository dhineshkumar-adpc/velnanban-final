"""Angel One SmartAPI: free live data (read மட்டும்). Order function எதுவும் இல்லை."""
import base64, datetime as dt, hashlib, hmac, json, struct, threading, time, urllib.error, urllib.request
import pandas as pd
import engine as E

BASE = "https://apiconnect.angelone.in/rest/"
TOKENS = {"^NSEI": ("NSE", "99926000"), "^BSESN": ("BSE", "99919000")}
FIELDS = ("api_key", "client_code", "mpin", "totp_secret")
session = {"day": None, "jwt": None}
GAP = 0.7                  # இரண்டு request நடுவே இடைவெளி (Angel "access rate" 403 வராமல்)
_pace, _last = threading.Lock(), [0.0]
_quote = [0.0, {}]         # நேரம், {token: விலை}


def send(req):
    """வரிசையாக, இடைவெளி விட்டு அனுப்பு; 403 வந்தால் ஒரு முறை நிதானமாக மறுபடி."""
    for attempt in (1, 2):
        with _pace:
            time.sleep(max(0, _last[0] + GAP - time.monotonic()))
            _last[0] = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return json.load(r)
        except urllib.error.HTTPError as ex:
            if ex.code not in (403, 429):
                raise
            if attempt == 2:
                raise OSError("Angel request limit (403)") from None
            time.sleep(2.5)


def keys(folder):
    path = folder / "angel.json"
    try:
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(dict.fromkeys(FIELDS, ""), indent=2), encoding="utf-8")
        k = json.loads(path.read_text(encoding="utf-8-sig"))
        return k if all(k.get(f) for f in FIELDS) else None
    except Exception:
        return None


def totp(secret, at=None):
    s = secret.replace(" ", "").upper()
    key = base64.b32decode(s + "=" * (-len(s) % 8))
    h = hmac.new(key, struct.pack(">Q", int(at or time.time()) // 30), hashlib.sha1).digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 1000000:06d}"


def post(k, path, body):
    head = {"Content-Type": "application/json", "Accept": "application/json", "X-UserType": "USER",
            "X-SourceID": "WEB", "X-ClientLocalIP": "127.0.0.1", "X-ClientPublicIP": "127.0.0.1",
            "X-MACAddress": "00:00:00:00:00:00", "X-PrivateKey": k["api_key"]}
    if session["jwt"]:
        head["Authorization"] = "Bearer " + session["jwt"].removeprefix("Bearer ")
    out = send(urllib.request.Request(BASE + path, json.dumps(body).encode(), head))
    if not out.get("status"):
        session["jwt"] = None          # அடுத்த முறை மறுபடி login
        raise RuntimeError(out.get("message") or "Angel error")
    return out["data"]


def login(k):
    today = dt.datetime.now(E.IST).date()
    if session["jwt"] and session["day"] == today:
        return
    session["jwt"] = None
    failed = session.get("fail")
    if failed and failed[0] == k and (dt.datetime.now() - failed[1]).total_seconds() < 1800:
        raise RuntimeError(failed[2] + " (Settings-ல் சரி செய்)")
    try:
        data = post(k, "auth/angelbroking/user/v1/loginByPassword",
                    {"clientcode": k["client_code"], "password": k["mpin"], "totp": totp(k["totp_secret"])})
    except RuntimeError as ex:       # server நிராகரித்தது: 30 நிமிடம் மறுபடி அனுப்பாதே
        session["fail"] = (dict(k), dt.datetime.now(), str(ex))
        raise
    session.update(day=today, jwt=data["jwtToken"])


def history(k, ticker):
    login(k)
    now = dt.datetime.now(E.IST)
    exch, token = TOKENS[ticker]
    rows = post(k, "secure/angelbroking/historical/v1/getCandleData", {
        "exchange": exch, "symboltoken": token, "interval": "ONE_MINUTE",
        "fromdate": f"{now - dt.timedelta(days=10):%Y-%m-%d %H:%M}", "todate": f"{now:%Y-%m-%d %H:%M}"})
    df = pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"])
    df.index = pd.to_datetime(df.pop("Date"), utc=True).dt.tz_convert(E.IST)
    return df


def ltp(k, ticker):
    """NIFTY, SENSEX இரண்டும் ஒரே request-ல்; 1.2 விநாடி நினைவில்."""
    exch, token = TOKENS[ticker]
    if time.monotonic() - _quote[0] > 1.2 or token not in _quote[1]:
        login(k)
        tokens = {e: [t] for e, t in TOKENS.values()}
        data = post(k, "secure/angelbroking/market/v1/quote/", {"mode": "LTP", "exchangeTokens": tokens})
        _quote[:] = [time.monotonic(), {str(q["symbolToken"]): float(q["ltp"]) for q in data["fetched"]}]
    return _quote[1][token]
