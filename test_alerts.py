"""Alert / chat சரியான data சொல்கிறதா என்ற test."""
import datetime as dt
import numpy as np, pandas as pd
import engine as E, brain as B

now = dt.datetime(2026, 1, 6, 11, 0, tzinfo=E.IST)
idx = pd.DatetimeIndex([dt.datetime(2026, 1, 5, 15, 29, tzinfo=E.IST)]).append(
    pd.date_range("2026-01-06 09:15", "2026-01-06 11:00", freq="1min", tz=E.IST))


def run(ltp, pos=None, setup=None, last="WAIT"):
    raw = pd.DataFrame({k: float(ltp) for k in ("Open", "High", "Low", "Close")}, index=idx)
    keep = E.replay, E.indicators, E.analyse_patterns
    E.replay = lambda b, d, log=None: (pos, setup, last, 1, 0)
    E.indicators = lambda b: pd.DataFrame(index=pd.date_range(end="2026-01-06 10:55", periods=80, freq="5min", tz=E.IST))
    E.analyse_patterns = lambda *a: ([], [])
    try:
        return E.state("NIFTY 50", raw, now)
    finally:
        E.replay, E.indicators, E.analyse_patterns = keep


trade = dict(side=1, entry=100.0, sl=90.0, target=120.0, why="x", score=5)
s = run(101, setup=trade, last="EXIT: TARGET (+20 pts)")
assert "எடுக்கலாம்" in s["title"] and "எடுக்கலாம்" in s["say"] and "துரத்த" not in s["say"], s["say"]
assert "வெளியேறுங்கள்" not in s["say"], s["say"]                 # பழைய exit புது alert-ல் வரக்கூடாது
assert "துரத்த" in run(110, setup=trade)["say"]

card = dict(name="NIFTY 50", price=25000.0, change=0.5, title="கால் டிரேட் ஓடுகிறது", text="", note="",
            levels=[24990, 24950, 25070], lines=[], trades=2, wins=1, losses=1,
            adv=dict(bias="CALL பக்கம் பலம்", score=5, rsi=62, support=24940, resist=25060, plan="Plan"))
other = dict(card, name="SENSEX", price=82000.0, levels=None)
ask = lambda q: B.chat(q, "x", [card, other])[1]
assert "24950" in ask("nifty stop loss enna") and "82000" not in ask("nifty stop loss enna")
assert "24940" in ask("support level sollu") and "62" in ask("rsi evlo")
assert "82000" in ask("sensex price") and "25000" not in ask("sensex price")
assert "24990" in ask("entry enga")
assert B.chat("loss aachu da", "x", [card])[0] == "sad"
# 2 ஸ்டாப் லாஸ்: குரல் எச்சரிக்கை ஒரே ஒரு தடவை
import tempfile, pathlib, startup, app
startup.FILE = pathlib.Path(tempfile.mkdtemp()) / "config.json"
c, said, keep = app.Core(demo=True), [], E.replay
c.voice = lambda t: None
c.say = lambda mood, text, urgent=False: said.append(text)
c.demo.now = lambda: now.replace(hour=11)
E.replay = lambda b, d, log=None: (None, None, "WAIT", 2, 2)
c.step(); c.step()
E.replay = keep
assert sum("இனி ட்ரேட் எடுக்காம" in t for t in said) == 2, said      # NIFTY, SENSEX தலா ஒன்று
print("ALERTS OK")

# Gemini: key இருந்தால் AI பதில், இல்லையென்றால் / தவறினால் பழைய பதில் (network இல்லாமல் test)
import io, json, urllib.request, urllib.error, ai
ai.LOCAL = startup.FILE.parent / "none.txt"
assert ai.chat("yaaru nee", "x", [card], ("calm", "old"))[1].startswith("AI key")
(startup.FILE.parent / "gemini.txt").write_text("\ufeffTESTKEY\n", encoding="utf-8")
seen = []
def fake(req, timeout):
    seen.append(req)
    return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": "சொல்லு **மச்சான்**"}]}}]}).encode())
urllib.request.urlopen = fake
assert ai.chat("yaaru nee", "x", [card], ("calm", "old")) == ("calm", "சொல்லு மச்சான்")
assert seen[0].get_header("X-goog-api-key") == "TESTKEY" and "25000" in seen[0].data.decode()
def limit(req, timeout):
    raise urllib.error.HTTPError(req.full_url, 429, "", None, None)
urllib.request.urlopen = limit
assert "limit" in ai.chat("hi", "x", [card], ("calm", "old"))[1]
print("AI OK")
# முதல் model இல்லையென்றால் அடுத்தது
tried = []
def gone(req, timeout):
    tried.append(req.full_url)
    if len(tried) == 1:
        raise urllib.error.HTTPError(req.full_url, 404, "", None, None)
    return fake(req, timeout)
urllib.request.urlopen = gone
assert ai.chat("hi", "x", [card], ("calm", "old"), dict(mode="start"))[1] == "சொல்லு மச்சான்" and len(tried) == 2 and ai.state == "OK"
print("FALLBACK OK")

# தமிழ்: எல்லா alert-லும் ஆங்கில எழுத்து இருக்கக்கூடாது
import re, brain as B
for t in ("NIFTY 50: Bullish Engulfing candle. SL 100", "Chart: Inverted Head & Shoulders pattern", "Scalp (HA+MA+RSI+SAR) + Breakout + Price Action"):
    assert not re.search("[A-Za-z]{3}", B.tamil(t)), B.tamil(t)
# ஒரு முறை "தாண்டிவிட்டது" ஆனால் விலை திரும்பினாலும் மாறாது
keep = idx
for ltp in (101, 110):
    assert run(ltp, setup=trade)["title"] == run(ltp, setup=trade)["title"]
print("TAMIL OK")

# தப்பான MPIN: server-க்கு ஒரே ஒரு login முயற்சி
import angel as N
sent = []
def reject(k, path, body):
    sent.append(path)
    raise RuntimeError("Invalid MPIN")
N.post = reject
N.session.update(jwt=None, fail=None)
bad = dict(api_key="a", client_code="b", mpin="c", totp_secret="JBSWY3DPEHPK3PXP")
for _ in range(3):
    try:
        N.login(bad)
    except RuntimeError:
        pass
assert len(sent) == 1
# அவசர alert இருக்கும்போது வெட்டிப் பேச்சு சேராது, repeat வராது
c.queue = [("calm", B.IDLE_TALK[0][1].format(name=c.name), False), ("calm", "பதில்", False), ("alert", "எடு", True), ("alert", "எடு", True)]
c.front = "main"; c.flush()
assert c.msg["text"].count("எடு") == 1 and "பதில்" in c.msg["text"] and B.IDLE_TALK[0][1].format(name=c.name) not in c.msg["text"], c.msg["text"]
print("NEAT OK")

# scalping: ஒரே candle-ல் "ரத்து" ஒரு முறைக்கு மேல் வராது
import fast, datetime as dt
bars = pd.DataFrame(dict(Open=25300.0, High=25310.0, Low=25290.0, Close=25300.0), index=pd.date_range("2026-01-06 09:15", periods=30, freq="5min", tz=E.IST))
f, said = fast.Fast(), []
for i, p in enumerate([25300] + [25310, 25290] * 20):
    said.append(f.update(p, now.replace(hour=11, minute=45) + dt.timedelta(seconds=i), bars)[1])
assert sum("ரத்து" in (s or "") for s in said) <= 1
print("SCALP OK")
