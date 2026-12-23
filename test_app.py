import datetime as dt, json, urllib.request, urllib.error
import app, brain, engine

import tempfile, pathlib, startup
startup.FILE = pathlib.Path(tempfile.mkdtemp()) / "config.json"
core = app.Core(demo=True)
core.voice = lambda t: None
moods, texts = set(), []
for minute in range(0, 385, 2):
    core.demo.now = lambda m=minute: dt.datetime(2026, 1, 6, 9, 10, 30, tzinfo=engine.IST) + dt.timedelta(minutes=m)
    core.step()
    assert not core.error, core.error
    moods.add(core.msg["mood"]); texts.append(core.msg["text"])
    json.dumps(core.snapshot(), allow_nan=False)
assert any("ஓப்பன்" in t for t in texts), "9:15 call இல்லை"
assert any("வாடா" in t for t in texts)
assert core.premarket("NIFTY 50", 99999.0)["gap"] > 1
for word, mood in (("loss aachu", "sad"), ("all in podren", "angry"), ("market eppadi", "alert"), ("hi", "love"), ("xyz", "calm")):
    core.chat(word)
    assert core.msg["mood"] == mood, (word, core.msg)
s = dict(name="NIFTY 50", title="இன்று போதும்", levels=None, say="x", kind="wait")
assert brain.line(s, "A")[0] == "angry"
srv = app.serve(core, 0)
base = f"http://127.0.0.1:{srv.server_port}"
for path in ("/", "/pet", "/api/state", "/assets/buddy.js"):
    assert urllib.request.urlopen(base + path).status == 200
for path, headers in (("/api/mode", {}), ("/assets/../../app.py", None)):
    try:
        urllib.request.urlopen(urllib.request.Request(base + path, data=b'{"mode":"stop"}' if headers is not None else None))
        raise SystemExit("should be refused: " + path)
    except urllib.error.HTTPError as e:
        assert e.code in (403, 404)
srv.shutdown()
print("ALL OK", sorted(moods), len(set(texts)), "messages")

# நாள் முழுவதும் நிமிடத்துக்கு நிமிடம், பல data: முரண்பாடான பேச்சு இல்லையா
import numpy as np, pandas as pd
bad, exits, days = [], 0, 6
for seed in range(days):
    c = app.Core(demo=True); c.voice = lambda t: None
    r = np.random.default_rng(seed)
    for label, d in c.demo.data.items():
        steps = r.normal(0, d.Close.iloc[0] / 3000, len(d)).cumsum() + d.Close.iloc[0]
        o = np.r_[steps[0], steps[:-1]]
        d["Open"], d["Close"] = o, steps
        d["High"], d["Low"] = np.maximum(o, steps) + 2, np.minimum(o, steps) - 2
    said = []
    c.say = lambda mood, text, urgent=False: said.append(text)
    for m in range(0, 380):
        c.demo.now = lambda m=m: dt.datetime(2026, 1, 6, 9, 10, 30, tzinfo=engine.IST) + dt.timedelta(minutes=m)
        said.clear(); c.step()
        assert not c.error, c.error
        for i in c.indexes:
            who = engine.NAMES[i["name"]]
            if i["title"].endswith("ஓடுகிறது") and any(who in t and "அடிச்சிடுச்சு" in t and "ட்ரேட் ஓடுது" in t for t in said):
                bad.append((seed, m, said))
    for label, n in c.closed.items():
        got = len({k for k in c.exited if k[0] == label})
        exits += got
        if got < n:
            bad.append((seed, label, "exit சொல்லவில்லை", got, n))
assert not bad, bad[:3]
assert brain.line(dict(name="NIFTY 50", title="கால் டிரேட் ஓடுகிறது", levels=(1, 2, 3), say="ஸ்டாப் லாஸ் 2", kind="call"), "A")[0] == "calm"
print("FULL DAY OK:", days, "days,", exits, "exits announced")

# 5 நிமிட candle, எதிர்கால data பார்க்காமை, chance விதிகள்
import os, sys, tempfile, types
from pathlib import Path
import startup as S

c = app.Core(demo=True); found = 0
for label, raw in c.demo.data.items():
    b = engine.indicators(engine.to_5min(raw, dt.datetime(2026, 1, 6, 15, 31, tzinfo=engine.IST)))
    assert set(b.index.minute % 5) == {0}
    for n in range(80, len(b) + 1, 7):
        part = engine.indicators(b[["Open", "High", "Low", "Close"]].iloc[:n])
        for col in ("st", "ha", "rsi", "sar", "sdir", "struct", "pa"):
            assert np.allclose(part[col], b[col].iloc[:n], equal_nan=True), ("lookahead", col, n)
    for i in range(1, len(b)):
        s, why, score = engine.setup_info(b, i)
        if s:
            found += 1
            assert why and score >= engine.MIN_SCORE and b.sdir.iloc[i] == s and (b.Close.iloc[i] - b.ma50.iloc[i]) * s > 0
assert found

# auto run: தனித்தனி switch, registry (போலி winreg)
S.FILE = Path(tempfile.mkdtemp()) / "config.json"
reg = {}
class Key:
    def __enter__(self): return self
    def __exit__(self, *a): pass
def delete(k, name):
    if name not in reg: raise FileNotFoundError
    del reg[name]
sys.modules["winreg"] = types.SimpleNamespace(HKEY_CURRENT_USER=0, REG_SZ=1, CreateKey=lambda *a: Key(),
    SetValueEx=lambda k, n, z, t, v: reg.__setitem__(n, v), DeleteValue=delete)
real, sys.platform = sys.platform, "win32"
c = app.Core(demo=True)
for a, p, shown in ((True, False, (True, False)), (False, True, (False, True)), (True, True, (True, False)), (False, False, (True, False))):
    c.autorun("app", a); c.autorun("pet", p)
    assert ("VelNanban" in reg) == (a or p), (a, p, reg)
    assert S.windows(S.load(), True) == shown and S.windows(S.load(), False) == (True, False)
    assert not (a or p) or reg["VelNanban"].endswith("--startup")
sys.platform = real
S.FILE.write_text("{bad", encoding="utf-8")
assert S.load()["autorun_app"] is False and S.FILE.read_text(encoding="utf-8") == "{bad"

srv = app.serve(c, 0); base = f"http://127.0.0.1:{srv.server_port}"
def post(body):
    return urllib.request.urlopen(urllib.request.Request(base + "/api/autorun", data=json.dumps(body).encode(), headers={"X-Token": app.TOKEN}))
assert post(dict(key="pet", on=True)).status == 200 and c.snapshot()["autorun"]["pet"]
try:
    post(dict(key="x", on=True)); raise SystemExit("bad key accepted")
except urllib.error.HTTPError as e:
    assert e.code == 400
assert urllib.request.urlopen(base + "/api/wake").status == 200
srv.shutdown()
print("NEW OK:", found, "chances in demo data")

# AppLock + stock
S.FILE = Path(tempfile.mkdtemp()) / "config.json"
c = app.Core(demo=True); c.voice = lambda t: None
c.demo.now = lambda: dt.datetime(2026, 1, 6, 14, 30, tzinfo=engine.IST)
assert not c.locked and set(c.symbols()) == {"NIFTY 50", "SENSEX"}
assert c.add_stock("reliance") == "" and c.add_stock("reliance") and c.add_stock("bad name!") and c.remove_stock("SENSEX")
c.step(); assert not c.error, c.error
assert [i["name"] for i in c.indexes] == ["NIFTY 50", "SENSEX", "RELIANCE"]
assert c.set_password("12")["note"]
code = c.set_password("vel123")["code"]
assert "vel123" not in S.FILE.read_text(encoding="utf-8") and code not in S.FILE.read_text(encoding="utf-8")
assert c.set_password("other1", "wrong")["note"]
c2 = app.Core(demo=True)
assert c2.locked and "RELIANCE" in c2.symbols() and c2.snapshot()["indexes"] == [] and c2.snapshot()["stocks"] == []
srv = app.serve(c2, 0); base = f"http://127.0.0.1:{srv.server_port}"
def call(path, **body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"X-Token": app.TOKEN})
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        return e.code
for path in ("/api/mode", "/api/chat", "/api/password/set", "/api/password/remove", "/api/stock/add", "/api/autorun", "/api/listen"):
    assert call(path, mode="stop", text="hi", password="zzzz", old="x", symbol="TCS", exchange="NSE") == 423, path
assert call("/api/unlock", password="vel12") == {"ok": False} and call("/api/unlock", password="vel123") == {"ok": True}
assert call("/api/lock") == {} and c2.locked
assert "code" not in call("/api/password/reset", code="000000000000", password="newpass1")
new = call("/api/password/reset", code=code.lower(), password="newpass1")["code"]
assert new != code and c2.unlock("vel123") == {"ok": False} and c2.unlock("newpass1") == {"ok": True}
assert c2.remove_password("newpass1") and not app.Core(demo=True).locked
assert c2.remove_stock("RELIANCE") == "" and set(c2.symbols()) == {"NIFTY 50", "SENSEX"}
srv.shutdown()
print("LOCK + STOCK OK")
