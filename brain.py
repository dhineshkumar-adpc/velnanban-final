"""நண்பன் பேச்சு, emotion, demo data, idle detection."""
import ctypes, datetime as dt, re, sys
import numpy as np
import pandas as pd
import engine as E

FACE = {"love": "🥰", "happy": "😄", "alert": "🤩", "angry": "😠", "calm": "🙂", "sad": "🥺", "sleep": "😴"}


def idle_seconds():
    """Keyboard/mouse தொடாத நேரம் (Windows மட்டும்). Camera எதுவும் இல்லை."""
    if sys.platform != "win32":
        return 0
    class Info(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = Info(ctypes.sizeof(Info), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def line(s, name):
    """engine நிலை -> (emotion, பேச்சு, அவசரமா). பேச வேண்டாம் என்றால் None."""
    who, t, lv = E.NAMES[s["name"]], s["title"], s["levels"]
    if "ரெடியா" in t or "எடுக்கலாம்" in t:
        return ("alert", s["say"], True)
    if "வரப்போகிறது" in t:
        side = "கால்" if s["kind"] == "call" else "புட்"
        where = "மேலே" if s["kind"] == "call" else "கீழே"
        return ("alert", f"டேய் {name}, வாடா வாடா! {who}-ல {side} ட்ரேட் வரப்போகுது. {lv[0]:.0f} {where} போனா மட்டும் எடு. "
                         f"ஸ்டாப் லாஸ் {lv[1]:.0f}, டார்கெட் {lv[2]:.0f}.", True)
    if t == "இலக்கு எட்டியது":
        return ("happy", f"சூப்பர்டா {name}! {who} டார்கெட் அடிச்சிடுச்சு. லாபத்த எடுத்துக்கோ, பேராசை வேண்டாம்.", True)
    if t == "ஸ்டாப் லாஸ் அடித்தது":
        return ("sad", f"பரவால்லடா {name}. {who} ஸ்டாப் லாஸ் அடிச்சிடுச்சு. வெளிய வா. நான் கூடவே இருக்கேன்.", True)
    if "இன்று போதும்" in t:
        return ("angry", f"டேய் {name}, போதும்டா! இன்னைக்கு லிமிட் முடிஞ்சிடுச்சு. இனிமே ட்ரேட் எடுக்காத.", True)
    if "தாண்டிவிட்டது" in t:
        return ("calm", f"{who} விலை ஓடிடுச்சுடா. துரத்தாத, அடுத்தது வரும்.", False)
    if "ஓடுகிறது" in t:
        return ("calm", f"{who} ட்ரேட் ஓடுது. ஸ்டாப் லாஸ் {lv[1]:.0f} மறக்காத.", False)
    if "பழையது" in t:
        return ("sad", "டேய், data லேட்டா வருது. இப்போ ட்ரேட் எடுக்காத.", True)
    return None


def clock_line(now, name, done):
    """நேரப்படி நினைவூட்டல்கள். done = இன்று ஏற்கனவே சொன்னவை."""
    if now.weekday() > 4:
        return None
    for at, until, mood, text in (
        ("09:00", "09:10", "love", f"காலை வணக்கம்டா {name}! முருகன் துணை. சார்ட் பாக்க ரெடி ஆகு."),
        ("09:10", "09:15", "alert", f"டேய் {name}, வாடா! அஞ்சு நிமிஷத்துல மார்க்கெட் திறக்குது."),
        ("15:00", "15:15", "calm", "டேய், இனிமே புது ட்ரேட் வேண்டாம். இருக்கறத முடி."),
        ("15:30", "16:00", "love", f"மார்க்கெட் முடிஞ்சது {name}. சாப்பிட்டு ரெஸ்ட் எடுடா."),
    ):
        if at <= f"{now:%H:%M}" < until and (now.date(), at) not in done:
            done.add((now.date(), at))
            return mood, text, at in ("09:00", "09:10")
    return None


def opening_line(now, label, raw, done):
    """9:15 table rule: உண்மையான open வைத்து."""
    key = (now.date(), "open", label)
    if key in done or not "09:15" <= f"{now:%H:%M}" < "09:30":
        return None
    today, before = raw[raw.index.date == now.date()], raw[raw.index.date < now.date()]
    if today.empty or before.empty:
        return None
    done.add(key)
    gap = (today.Open.iloc[0] - before.Close.iloc[-1]) / before.Close.iloc[-1] * 100
    kind, words = E.bias(gap)
    mood = "calm" if kind == "wait" else "alert"
    return mood, f"{E.NAMES[label]} ஓப்பன் ஆச்சு. {words}. ஒன்பது முப்பது வரைக்கும் பாத்துட்டு இருடா.", True


class Demo:
    """மாதிரி data, வேகமான கடிகாரம். உண்மையான market அல்ல."""
    def __init__(self, speed=30):
        self.speed, self.t0 = speed, dt.datetime.now()
        self.data = {}
        for seed, (label, base) in enumerate((("NIFTY 50", 25400), ("SENSEX", 82800))):
            r, frames = np.random.default_rng(seed + 3), []
            for day in ("2026-01-05", "2026-01-06"):
                i = pd.date_range(f"{day} 09:15", periods=375, freq="1min", tz=E.IST)
                c = base + r.normal(0.15, base / 3200, 375).cumsum()
                o = np.r_[c[0], c[:-1]]
                frames.append(pd.DataFrame({"Open": o, "High": np.maximum(o, c) + r.random(375) * base / 6000,
                                            "Low": np.minimum(o, c) - r.random(375) * base / 6000, "Close": c}, index=i))
            self.data[label] = pd.concat(frames)

    def now(self):
        secs = (dt.datetime.now() - self.t0).total_seconds() * self.speed
        start = dt.datetime(2026, 1, 6, 9, 14, tzinfo=E.IST)
        return min(start + dt.timedelta(seconds=secs), start.replace(hour=15, minute=31))

    def fetch(self, label, now):
        d = self.data[label]
        return d[d.index <= now]


# ---- casual பேச்சு -------------------------------------------------------
import random

OPENERS = {
    "alert": ["", "மச்சி, கேளு. ", "டேய் டேய், இங்க பாரு. ", "ஏய், ரெடியா? "],
    "happy": ["", "செம்ம செம்ம! ", "அப்படி போடு! "],
    "sad": ["", "அட விடுடா. ", "கவலைப்படாத. "],
    "angry": ["", "சொன்னா கேளு. ", "எனக்கு கோவம் வருது. "],
    "calm": ["", "ஒண்ணும் அவசரம் இல்ல. ", "சும்மா சொல்றேன். "],
    "love": ["", "என் செல்லம். ", "முருகன் துணைடா. "],
}
IDLE_TALK = [
    ("love", "டேய் {name}, தண்ணி குடிச்சியா? கொஞ்சம் குடி."),
    ("calm", "இப்போ சிக்னல் இல்லடா. சும்மா இருக்கறதும் ஒரு ட்ரேட் தான்."),
    ("love", "கொஞ்சம் எழுந்து நடடா. சிக்னல் வந்தா நான் கூப்பிடறேன்."),
    ("calm", "ஸ்டாப் லாஸ் இல்லாம ட்ரேட் எடுக்காத, ஞாபகம் வச்சுக்கோ."),
]


def casual(mood, text):
    return random.choice(OPENERS.get(mood, [""])) + text


WORDS = dict(sl=("stop loss", "stoploss", "sl ", "ஸ்டாப்"), entry=("entry", "என்ட்ரி", "நுழை"),
             target=("target", "டார்கெட்", "இலக்கு"), level=("support", "resistance", "level", "சப்போர்ட்", "ரெசிஸ்டன்ஸ்"),
             rsi=("rsi", "momentum"), price=("price", "vilai", "rate", "விலை", "evlo irukku"),
             trade=("trade", "ட்ரேட்", "signal", "சிக்னல்", "call", "put", "கால்", "புட்", "edukkalama", "vaangalama"),
             all=("analysis", "அலசல்", "market", "மார்க்கெட்", "trend", "nifty", "நிஃப்டி", "sensex", "சென்செக்ஸ்", "eppadi", "epdi", "எப்படி"))


def data_reply(t, indexes):
    """கேட்டதை மட்டும், app-ல் உள்ள data-வில் இருந்து. Data கேள்வி இல்லை என்றால் None."""
    t = f" {t} "
    named = [i for i in indexes if i["name"].lower() in t or E.NAMES[i["name"]].lower() in t
             or (i["name"] == "NIFTY 50" and "nifty" in t)]
    asked = {k for k, words in WORDS.items() if any(w in t for w in words) or (k == "sl" and re.search(r"\bsl\b", t))}
    if not asked or (not named and "எப்படி இருக்க" in t) or (not named and ("epdi iruka" in t or "eppadi iruka" in t)):
        return None
    if not indexes:
        return "இன்னும் data வரலடா. கொஞ்சம் பொறு."
    out = []
    for i in named or indexes:
        if i["price"] is None:
            out.append(f"{E.NAMES[i['name']]}: data இல்லடா.")
            continue
        stale = i["title"] == "Data பழையது" or "இன்னும் வரவில்லை" in i.get("text", "")
        who = E.NAMES[i["name"]]
        part = [f"{who} {'கடைசி விலை' if stale else 'இப்போ'} {i['price']:.0f}."]
        lv, adv = i.get("levels"), None if stale else i.get("adv")
        want = asked - {"all", "price"}
        if stale and asked != {"price"}:
            part.append("Live data இல்ல, அதனால signal சொல்ல முடியாது.")
        elif asked != {"price"}:
            if not want or "trade" in want:
                part.append(f"{i['title']}.")
            if want & {"sl", "entry", "target", "trade"} or not want:
                if lv:
                    part.append(f"என்ட்ரி {lv[0]:.0f}, ஸ்டாப் லாஸ் {lv[1]:.0f}, டார்கெட் {lv[2]:.0f}.")
                elif want:
                    part.append("இப்போ trade setup இல்ல, அதனால entry, stop loss, target இல்ல.")
            if "rsi" in want:
                part.append(f"RSI {adv['rsi']}." if adv else "RSI கணக்கிட data போதல.")
            if "level" in want or not want:
                if adv:
                    part.append(f"Support {adv['support'] or 'இல்லை'}, resistance {adv['resist'] or 'இல்லை'}.")
                elif want:
                    part.append("Support resistance கணக்கிட data போதல.")
            if not want and adv:
                part.append(f"அலசல்: {adv['bias']}.")
        out.append(" ".join(part))
    return " ".join(out)


def chat(text, name, indexes):
    """keyword வைத்து பதில். (AI model இல்லை.)"""
    t = text.lower()
    has = lambda *w: any(x in t for x in w)
    if not any(w in t for w in ("loss aa", "loss ஆ", "நஷ்ட", "lost", "poch", "போச்சு", "all in", "recover")):
        if reply := data_reply(t, indexes):
            return "alert", reply
    if has("loss", "நஷ்ட", "lost", "poch", "போச்சு"):
        return "sad", f"புரியுதுடா {name}, கஷ்டமா தான் இருக்கும். இன்னைக்கு விட்டுடு. விட்டத உடனே பிடிக்க ஓடாத."
    if has("kovam", "கோவம்", "kaduppu", "கடுப்பு", "angry"):
        return "calm", "கோவத்துல ட்ரேட் எடுக்காதடா. அஞ்சு நிமிஷம் எழுந்து போய் தண்ணி குடி."
    if has("all in", "full amount", "ஃபுல்", "recover", "double"):
        return "angry", f"டேய் {name}! அந்த வேலை வேண்டாம். மொத்த காசையும் போடாத."
    if has("epdi iruka", "eppadi iruka", "எப்படி இருக்க") and not has("market", "மார்க்கெட்", "nifty", "நிஃப்டி", "sensex", "சென்செக்ஸ்", "trade", "ட்ரேட்"):
        return "happy", f"நான் செம்மயா இருக்கேன்டா! நீ எப்படி இருக்க {name}?"
    if has("saptiya", "சாப்டியா", "saapt"):
        return "happy", f"நான் சிக்னல் தான்டா சாப்பிடறேன்! நீ சாப்டியா {name}?"
    if has("tired", "thookkam", "தூக்கம்", "bore", "போர்"):
        return "calm", "கொஞ்சம் எழுந்து நடடா. சிக்னல் வந்தா நான் கூப்பிடறேன்."
    if has("love", "thanks", "நன்றி", "super", "சூப்பர்"):
        return "love", f"நானும் தான்டா {name}! நீ பொறுமையா ட்ரேட் பண்ணா அதுவே எனக்கு சந்தோஷம்."
    if re.search(r"\b(hi|hello)\b", t) or has("ஹாய்", "vanakkam", "வணக்கம்"):
        return "love", f"வாடா {name}! என்ன விஷயம்?"
    return "calm", "சரியா புரியலடா. மார்க்கெட் பத்தியா கேக்குற, இல்ல வேற ஏதாவதா?"


def exit_line(s, last, name):
    """replay-ல் trade முடிந்தபோது. last = "EXIT: காரணம் (+12.0 pts)"."""
    who = E.NAMES[s]
    if "TARGET" in last:
        return "happy", f"சூப்பர்டா {name}! {who} டார்கெட் அடிச்சிடுச்சு.", True
    if "STOP-LOSS" in last:
        return "sad", f"பரவால்லடா {name}. {who} ஸ்டாப் லாஸ் அடிச்சிடுச்சு. வெளிய வா.", True
    return "calm", f"டேய், {who} ட்ரேட் முடிஞ்சது. வெளிய வா.", True
