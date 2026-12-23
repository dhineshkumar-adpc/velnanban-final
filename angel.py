"""Angel One SmartAPI: free live data (read மட்டும்). Order function எதுவும் இல்லை."""
import base64, datetime as dt, hashlib, hmac, json, struct, time, urllib.request
import pandas as pd
import engine as E

BASE = "https://apiconnect.angelone.in/rest/"
TOKENS = {"^NSEI": ("NSE", "99926000"), "^BSESN": ("BSE", "99919000")}
FIELDS = ("api_key", "client_code", "mpin", "totp_secret")
session = {"day": None, "jwt": None}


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
    with urllib.request.urlopen(urllib.request.Request(BASE + path, json.dumps(body).encode(), head), timeout=8) as r:
        out = json.load(r)
    if not out.get("status"):
        session["jwt"] = None          # அடுத்த முறை மறுபடி login
        raise RuntimeError(out.get("message") or "Angel error")
    return out["data"]


def login(k):
    today = dt.datetime.now(E.IST).date()
    if session["jwt"] and session["day"] == today:
        return
    session["jwt"] = None
    data = post(k, "auth/angelbroking/user/v1/loginByPassword",
                {"clientcode": k["client_code"], "password": k["mpin"], "totp": totp(k["totp_secret"])})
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
    login(k)
    exch, token = TOKENS[ticker]
    data = post(k, "secure/angelbroking/market/v1/quote/", {"mode": "LTP", "exchangeTokens": {exch: [token]}})
    return float(data["fetched"][0]["ltp"])
