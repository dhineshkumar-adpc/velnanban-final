"""வேல் நண்பன் - desktop trading companion. Indication மட்டும்; order எதுவும் போடாது."""
import boot
if __name__ == "__main__":
    boot.start()          # கனமான import-களுக்கு முன்: உடனே "திறக்கிறது" காட்டு
import hashlib, json, os, re, secrets, sys, tempfile, threading, time, datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import engine as E
import brain as B
import kite as K
import analysis as A
import startup as S
import lock as L
import ai
import keys
import preopen
import forecast
import fast
import petwin
import license_store

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
PORT, TOKEN = 8756, secrets.token_hex(16)
VOICE = "ta-IN-ValluvarNeural"
AUDIO = Path(tempfile.gettempdir()) / "vel_voice"
AUDIO.mkdir(exist_ok=True)


TONE = {"happy": ("+12%", "+12Hz"), "alert": ("+10%", "+6Hz"), "angry": ("+8%", "-4Hz"),
        "sad": ("-10%", "-8Hz"), "love": ("-2%", "+6Hz")}
SAY = {"RSI": "ஆர் எஸ் ஐ", "SL": "ஸ்டாப் லாஸ்", "50 MA": "ஐம்பது எம் ஏ", "Support": "சப்போர்ட்",
       "support": "சப்போர்ட்", "resistance": "ரெசிஸ்டன்ஸ்", "Resistance": "ரெசிஸ்டன்ஸ்", "pre-open": "ப்ரீ ஓப்பன்",
       "candle": "கேண்டில்", "CALL": "கால்", "PUT": "புட்", "Entry": "என்ட்ரி", "Supertrend": "சூப்பர் டிரெண்ட்",
       "Breakout": "பிரேக் அவுட்", "Scalp": "ஸ்கால்ப்", "pattern": "பேட்டர்ன்"}


def speakable(text):
    """குரலுக்கு: HTML நீக்கி, ஆங்கில சொற்களை தமிழ் உச்சரிப்பில்."""
    text = re.sub(r"<[^>]+>", " ", text)
    for a, b in SAY.items():
        text = re.sub(rf"\b{a}\b", b, text)
    return text


class Core:
    def __init__(self, demo=False):
        self.demo = B.Demo() if demo else None
        self.cfg = S.load()
        self.name, self.mode, self.front = self.cfg["name"], "run", "main"
        K.enabled = self.cfg["source"] == "kite"
        self.locked = bool(self.cfg["lock"])
        self.tts = {}
        self.bars, self.fast, self.box = {}, {}, {}
        self.selected, self.talk = self.cfg.get("selected"), False
        for label in self.cfg["stocks"]:
            self.track(label)
        self.lock, self.speaking = threading.Lock(), threading.Lock()
        self.mic, self.hush = threading.Lock(), threading.Event()
        self.done, self.heard, self.said = set(), set(), {}
        self.day, self.closed, self.exited = None, {}, set()
        self.msg = dict(id=0, mood="love", text=f"டேய் {self.name}, வந்துட்டியா! நான் ரெடி.", audio=None)
        self.indexes, self.updated, self.error = [], "", ""
        self.notify = lambda title, text: None
        self.queue, self.background = [], False
        self.qlock = threading.RLock()
        self.pending, self.mood, self.asking, self.recent = [], "calm", False, {}
        self.quiet_since = time.time()
        self.ear = ""
        self.licensed, self.license_note = license_store.require_subscription_or_trial(
            S.trial_days_used(self.cfg))

    def now(self):
        return self.demo.now() if self.demo else dt.datetime.now(E.IST)

    def voice(self, text):
        text = speakable(text)
        rate, pitch = TONE.get(self.mood, ("+0%", "+0Hz"))
        path = AUDIO / (hashlib.sha1((rate + pitch + text).encode()).hexdigest() + ".mp3")
        if not path.exists():
            self.tts[path.name] = (text, rate, pitch)      # browser கேட்கும்போது உருவாகும்
        return "/audio/" + path.name

    def stream_voice(self, name, start, write):
        """audio துண்டு வந்தவுடன் அனுப்பு; முழுதும் வந்தால் file-ஆக சேமி. ஆரம்பிக்க முடிந்தால் True."""
        import edge_tts
        text, rate, pitch = self.tts[name]
        data = bytearray()
        try:
            for chunk in edge_tts.Communicate(text, VOICE if any("\u0b80" <= ch <= "\u0bff" for ch in text) else "en-IN-PrabhatNeural", rate=rate, pitch=pitch,
                                              connect_timeout=5, receive_timeout=10).stream_sync():
                if chunk["type"] == "audio":
                    if not data:
                        start()
                    data.extend(chunk["data"])
                    write(chunk["data"])
            if data:
                (AUDIO / name).write_bytes(data)
        except Exception:
            pass                                            # UI தன் சொந்த குரலை பயன்படுத்தும்
        return bool(data)

    def say(self, mood, text, urgent=False):
        with self.qlock:
            self.queue.append((mood, text, urgent))

    def flush(self):
        with self.speaking:
            self._flush()

    def _flush(self):
        """ஒரு சுற்றில் வந்த எல்லா பேச்சையும் ஒரே செய்தியாக சொல்."""
        if not self.queue:
            return
        with self.qlock:
            if any(q[2] for q in self.queue):     # அவசரம் இருந்தால் சும்மா பேச்சு மட்டும் நீக்கு; alert, பதில் எதுவும் தொலையாது
                idle = {t.format(name=self.name) for _, t in B.IDLE_TALK}
                self.queue = [q for q in self.queue if q[1] not in idle]
            self.queue = list({q[1]: q for q in self.queue}.values())
            ordered = sorted(self.queue, key=lambda q: not q[2])     # அவசரம் முதலில்
            items, self.queue = ordered[:3], ordered[3:]
        if not items:
            return
        urgent = any(u for *_, u in items)
        mood = next((m for m, _, u in items if u), items[0][0])
        text = B.casual(mood, " ".join(t for _, t, _ in items))
        english = self.cfg.get("lang") == "en"
        text = ai.translate(text) if english else B.tamil(text)
        self.quiet_since = time.time()
        if urgent and B.idle_seconds() > 180:
            mood, text = "angry", ("Hey, where are you? Come quickly! " if english else f"டேய் {self.name}! எங்கடா போன? சீக்கிரம் வா! ") + text
        self.mood = mood
        audio = self.voice(text)
        with self.lock:
            self.msg = dict(id=self.msg["id"] + 1, mood=mood, text=text, audio=audio, ask=self.asking)
            self.asking = False
        if urgent or self.front == "pet":
            self.notify(f"{B.FACE[mood]} வேல் நண்பன்", text[:250])

    def fresh(self, key, now):
        last = self.recent.get(key)
        if last and (now - last).total_seconds() < 180:
            return False
        self.recent[key] = now
        return True

    def ask(self, text):
        self.asking = True
        with self.qlock:
            self.queue.insert(0, ("love", B.tamil(text), True))

    def step(self):
        now, out, errors = self.now(), [], []
        speak = self.mode == "run"
        if self.selected not in self.symbols():
            self.selected = None
        if self.day != now.date():          # புது நாள்: பழைய நினைவுகளை அழி
            self.day = now.date()
            for store in (self.heard, self.said, self.closed, self.exited, self.recent, self.pending):
                store.clear()
        if speak and (c := B.clock_line(now, self.name, self.done)):
            self.say(*c)
        if f"{now:%H:%M}" >= "09:15":
            self.pending.clear()
        market = now.weekday() < 5 and "09:00" <= f"{now:%H:%M}" <= "15:31"
        if speak and now.weekday() < 5 and "09:12" <= f"{now:%H:%M}" < "09:15":
            if self.demo or not preopen.available():      # broker இருந்தால் விலை கேட்க வேண்டாம்
                self.auto_premarket(now)
        for label, ticker in self.symbols().items():
            speak = self.mode == "run" and self.selected in (None, label)     # தேர்ந்த symbol மட்டும் பேசு
            try:
                raw = self.demo.fetch(label, now) if self.demo else self.live(ticker)
                s = E.state(label, raw, now)
                item = dict(name=label, kind=s["kind"], title=s["title"], text=s["text"], price=num(s["price"]),
                            levels=[num(x) for x in s["levels"]] if s["levels"] else None, note=s["note"],
                            lines=s["lines"], candles=[], change=None, trades=0, wins=0, losses=0, signals=[])
                before = raw[raw.index.date < raw.index[-1].date()] if len(raw) else raw   # கடைசி data நாளுக்கு முந்தைய close
                if len(before) and s["price"] is not None:
                    item["change"] = num((s["price"] / before.Close.iloc[-1] - 1) * 100)
                if len(raw):
                    b = E.indicators(E.to_5min(raw, now))
                    log = []
                    pos, _, last, trades, losses = E.replay(b, now.date(), log)
                    item["signals"] = log[-8:]
                    item["adv"] = adv = A.advice(b, now.date())
                    if speak and market and adv and abs(adv["score"]) >= 5 and s["title"] != "Data பழையது" \
                            and self.said.get((label, "bias")) != adv["bias"] \
                            and self.fresh((label, adv["bias"]), now):
                        self.said[(label, "bias")] = adv["bias"]
                        self.say("alert", f"{E.NAMES[label]}: {adv['bias']}.")
                    item.update(trades=trades, losses=int(losses), wins=int(trades - losses - bool(pos)))
                    item["candles"] = [[f"{t:%H:%M}", num(r.Open), num(r.High), num(r.Low), num(r.Close),
                                        num(r.ma50), num(r.st), num(r.sar)] for t, r in b.iloc[-60:].iterrows()]
                if len(raw):
                    item["note"] += (" · " if item["note"] else "") + f"கடைசி data {raw.index[-1]:%d/%m %H:%M}"
                if not self.demo:
                    preopen.apply(label, ticker, raw, now, item)
                self.bars[label] = (ticker, E.to_5min(raw, now), item)
                item["forecast"], call = forecast.update(label, raw, now)
                if speak and call:
                    self.say("alert", call)
                out.append(item)
                if speak and market:
                    if o := B.opening_line(now, label, raw, self.done):
                        self.say(*o)
                    spoken = B.line(s, self.name)
                    hit = s["title"] in ("இலக்கு எட்டியது", "ஸ்டாப் லாஸ் அடித்தது")
                    closed = item["trades"] - int(item["trades"] - item["wins"] - item["losses"] > 0)
                    seen = self.closed.get(label)
                    self.closed[label] = closed
                    # app நடுவில் திறந்தால் பழைய exit-ஐ சொல்லாதே
                    if seen is not None and closed > seen and (label, closed) not in self.exited:
                        self.exited.add((label, closed))
                        self.say(*B.exit_line(label, last, self.name))
                    key = (s["title"], s["levels"] and round(s["levels"][0]))
                    if hit:
                        if (label, item["trades"]) not in self.exited:
                            self.exited.add((label, item["trades"]))
                            self.say(*spoken)
                    elif spoken and self.said.get(label) != key and self.fresh((label, key), now):
                        self.said[label] = key
                        self.say(*spoken)
                    if item["losses"] >= E.MAX_LOSSES and (label, "limit") not in self.heard:
                        self.heard.add((label, "limit"))
                        self.say("angry", f"டேய் {self.name}! {E.NAMES[label]}-ல இன்னைக்கு {item['losses']} ஸ்டாப் லாஸ். "
                                          "இனி ட்ரேட் எடுக்காம இருக்கறது நல்லது.", True)
                    for k, text in s["psay"]:
                        if (label, k) not in self.heard:
                            self.heard.add((label, k))
                            self.say("alert", "மச்சி, " + text)
            except Exception as ex:
                errors.append(f"{label}: {ex}")
        out = [i for i in out if i["name"] in self.symbols()]
        speak = self.mode == "run"
        if speak and not self.demo and (c := preopen.alert(now, self.done, self.selected)):
            self.say(*c)
        with self.lock:
            self.indexes, self.updated, self.error = out, f"{now:%H:%M:%S} · {'demo' if self.demo else getattr(self, 'source', 'data வரவில்லை')}", "; ".join(errors)[:200]
        if speak and market and not self.queue and time.time() - self.quiet_since > 1200:
            mood, text = B.random.choice(B.IDLE_TALK)
            self.say(mood, text.format(name=self.name))
            self.quiet_since = time.time()
        if not self.background:
            self.flush()
        elif self.queue and not self.speaking.locked():   # குரல் உருவாக்கம் analysis-ஐ நிறுத்தக் கூடாது
            threading.Thread(target=self.flush, daemon=True).start()

    def chat(self, text):
        found = re.search(r"\d{4,6}(\.\d+)?", text.replace(",", ""))
        low, high = (10000, 50000) if self.pending[:1] == ["NIFTY 50"] else (50000, 150000)
        if self.pending and found and low <= float(found[0]) <= high:
            label = self.pending[0]
            try:
                self.premarket(label, float(found[0]), flush=False)
                self.pending.pop(0)
                if self.pending:
                    self.ask(f"{E.NAMES[self.pending[0]]} விலை என்ன?")
            except Exception:
                self.ask("விலை எடுக்க முடியலடா. இன்னொரு தடவை சொல்லு.")
            self.flush()
            return
        local = B.data_reply(text.lower(), self.indexes) if len(text.split()) <= 8 else None
        if local:                       # விலை / SL / target: AI-க்கு காத்திருக்காமல் உடனே, app data-வில் இருந்து
            self.say("alert", local)
            self.flush()
            return
        named = [i for i in self.indexes if i["name"].split()[0].lower() in text.lower()]
        focus = named or [i for i in self.indexes if i["name"] == self.selected] or self.indexes
        mood, reply = ai.chat(text, self.name, focus, B.chat(text, self.name, focus), dict(
            lang=self.cfg.get("lang", "ta"), selected=self.selected,
            time=f"{self.now():%d/%m %A %H:%M}", mode=self.mode, data_source="kite" if K.enabled else "yahoo (delay)",
            updated=self.updated, error=self.error, stocks=list(self.cfg["stocks"]), demo=bool(self.demo),
            autorun_app=self.cfg["autorun_app"], autorun_pet=self.cfg["autorun_pet"], last_message=self.msg["text"]))
        self.say(mood, reply)
        self.flush()

    def live(self, ticker):
        raw, self.source = K.fetch(ticker)
        return raw

    def listen(self):
        """பேசி முடிக்கும் வரை அமைதியாக கேள். 1.2 வினாடி அமைதி = முடிந்தது."""
        if not self.mic.acquire(blocking=False):
            return ""
        try:
            import numpy as np, sounddevice as sd, speech_recognition as sr
            self.hush.clear()
            self.ear = "listen"
            start_id, chunks, noise, speaking, quiet = self.msg["id"], [], [], False, 0
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16", blocksize=1600) as mic:
                for n in range(200):                      # அதிகபட்சம் 20 வினாடி
                    if self.hush.is_set() or self.msg["id"] != start_id:
                        return ""                         # நிறுத்தினால் / alert வந்தால்
                    data = mic.read(1600)[0].copy()
                    level = float(np.abs(data.astype(np.int32)).mean())
                    chunks.append(data)
                    if n < 3:
                        noise.append(level)
                        continue
                    loud = level > max(250, min(noise) * 3)
                    if loud:
                        speaking, quiet = True, 0
                    elif speaking:
                        quiet += 1
                        if quiet >= 8:
                            break
                    else:
                        chunks = chunks[-5:]
                        if n >= 80:
                            return ""
            if not speaking:
                return ""
            self.ear = "think"
            try:
                audio = sr.AudioData(np.concatenate(chunks).tobytes(), 16000, 2)
                text = sr.Recognizer().recognize_google(audio, language="ta-IN")
            except sr.UnknownValueError:
                return ""
            if self.hush.is_set():
                return ""
            self.chat(text)
            return text
        finally:
            self.ear = ""
            self.mic.release()

    def source_choice(self, name):
        K.enabled = name == "kite"
        self.setting("source", name)
        if not K.enabled or K.client:
            return ""
        url = K.start()
        if url:
            import webbrowser
            webbrowser.open(url)
            return "Browser-ல் Kite login பண்ணு."
        return "" if K.client else "Kite key இல்லை. இப்போதைக்கு Yahoo (free)."

    def prefs(self, d):
        if "talking" in d:
            self.talk = time.time() + 20 if d["talking"] else 0
        if d.get("selected") in self.symbols():
            self.selected = d["selected"]
            self.setting("selected", self.selected)
        if d.get("lang") in ("ta", "en"):
            self.setting("lang", d["lang"])
        if isinstance(d.get("volume"), int):
            self.setting("volume", max(0, min(100, d["volume"])))
        if "mute" in d:
            self.setting("mute", bool(d["mute"]))

    def fast_loop(self):
        """தேர்ந்த index-ஐ விநாடிக்கு ஒரு முறை பார்த்து பெரிய box தயாரி."""
        while True:
            time.sleep(1)
            try:
                now, label = self.now(), self.selected or "NIFTY 50"
                if self.demo or label not in self.bars or now.weekday() > 4 or not "09:15" <= f"{now:%H:%M}" < "15:30":
                    self.box = {}
                    continue
                ticker, bars, item = self.bars[label]
                if label not in self.fast:
                    self.fast[label] = fast.Fast(K.DIR / f"scalp-{label.replace(' ', '')}.json")
                signal = {"call": 1, "put": -1}.get(item.get("kind"), 0) if "எடுக்கலாம்" in item.get("title", "") else 0
                price = preopen.quote(ticker) if label in E.SYMBOLS else None
                box, say = self.fast[label].update(price, now, bars, signal)
                self.box = dict(box, name=label, stats=self.fast[label].stats())
                if not self.licensed:
                    self.box["note"] = (self.box.get("note") or self.license_note)
                    self.box["demo"] = True
                if say and self.mode == "run" and not self.locked:
                    self.say("alert", f"{E.NAMES[label]}. {say}", True)
                    threading.Thread(target=self.flush, daemon=True).start()     # scalping நிற்கக் கூடாது
            except Exception as ex:
                self.box = dict(box="DATA NOT RELIABLE", color="grey", check=str(ex)[:60])

    def symbols(self):
        return {**E.SYMBOLS, **self.cfg["stocks"]}

    def track(self, label):
        E.NAMES[label] = label
        if self.demo and label not in self.demo.data:
            d = self.demo.data["NIFTY 50"] / 10
            self.demo.data[label] = d

    def add_stock(self, text, exchange="NSE"):
        label = text.strip().upper()
        if not re.fullmatch(r"[A-Z0-9&-]{1,20}", label) or exchange not in ("NSE", "BSE"):
            return "Stock symbol சரியில்லை. உதாரணம்: RELIANCE, TCS"
        if label in self.symbols():
            return "ஏற்கனவே இருக்கு."
        if len(self.cfg["stocks"]) >= 8:
            return "அதிகபட்சம் 8 stock தான்."
        ticker = label + (".NS" if exchange == "NSE" else ".BO")
        if not self.demo:
            try:
                E.fetch(ticker)
            except Exception:
                return "Data கிடைக்கல. Symbol / internet check பண்ணு."
        self.track(label)
        self.setting("stocks", {**self.cfg["stocks"], label: ticker})
        return ""

    def remove_stock(self, label):
        if label not in self.cfg["stocks"]:
            return "இதை நீக்க முடியாது."
        self.setting("stocks", {k: v for k, v in self.cfg["stocks"].items() if k != label})
        self.closed.pop(label, None)
        self.indexes = [i for i in self.indexes if i["name"] != label]
        return ""

    def unlock(self, password):
        if self.cfg["lock"] and L.check(self.cfg["lock"], password):
            self.locked = False
        return dict(ok=not self.locked)

    def set_password(self, password, old=""):
        """புதிது / மாற்றம். ஏற்கனவே lock இருந்தால் பழைய password வேண்டும்."""
        if self.cfg["lock"] and not L.check(self.cfg["lock"], old):
            return dict(note="பழைய password தவறு.")
        try:
            data, code = L.create(password)
        except ValueError as ex:
            return dict(note=str(ex))
        self.setting("lock", data)
        return dict(note="", code=code)

    def remove_password(self, old):
        if not self.cfg["lock"] or not L.check(self.cfg["lock"], old):
            return dict(note="பழைய password தவறு.")
        self.setting("lock", None)
        self.locked = False
        return dict(note="AppLock எடுத்தாச்சு.")

    def reset_password(self, code, password):
        if not self.cfg["lock"] or not L.check_code(self.cfg["lock"], code):
            return dict(note="Recovery code தவறு.")
        try:
            data, new = L.create(password)
        except ValueError as ex:
            return dict(note=str(ex))
        self.setting("lock", data)
        return dict(note="", code=new)      # UI code காட்டிய பிறகு புதிய password-ஆல் திறக்கும்

    def setting(self, key, value):
        self.cfg[key] = value
        S.save(self.cfg)

    def autorun(self, key, on):
        """key: app | pet. Windows registry மாற்ற முடியாவிட்டால் பழைய நிலையே."""
        old = self.cfg["autorun_" + key]
        self.cfg["autorun_" + key] = bool(on)
        try:
            S.apply(self.cfg)
        except OSError:
            self.cfg["autorun_" + key] = old
            return "Windows auto run மாற்ற முடியலடா."
        S.save(self.cfg)
        return "" if sys.platform == "win32" else "Auto run Windows-ல் மட்டும்."

    def auto_premarket(self, now):
        """Kite இருந்தால் 9:12 pre-open விலையை தானே எடு; type செய்ய வேண்டாம்."""
        if self.demo or not (K.client and K.enabled):
            if (now.date(), "ask") not in self.done:
                self.done.add((now.date(), "ask"))
                self.pending[:] = list(E.SYMBOLS)
                self.ask(f"ஒரு சந்தேகம் {self.name}. {E.NAMES[self.pending[0]]} ப்ரீ ஓப்பன் விலை என்ன? சொல்லு.")
            return
        for label, ticker in E.SYMBOLS.items():
            if (now.date(), "pre", label) not in self.done:
                try:
                    self.premarket(label, K.ltp(ticker), flush=False)
                    self.done.add((now.date(), "pre", label))
                except Exception:
                    pass

    def loop(self):
        self.background = True
        while True:
            began = time.monotonic()
            if self.mode != "stop":
                try:
                    self.step()
                except Exception as ex:
                    self.error = str(ex)[:200]
            time.sleep(max(0.1, 1 - (time.monotonic() - began)))

    def snapshot(self):
        with self.lock:
            s = dict(box=self.box, volume=self.cfg.get("volume", 90), mute=self.cfg.get("mute", False), lang=self.cfg.get("lang", "ta"),
                     selected=self.selected, user=self.name, mode=self.mode, front=self.front, demo=bool(self.demo), msg=self.msg, ear=self.ear,
                     indexes=B.tamil(self.indexes), updated=self.updated, error=self.error,
                     source="kite" if K.enabled else "yahoo", stocks=list(self.cfg["stocks"]),
                     autorun=dict(app=self.cfg["autorun_app"], pet=self.cfg["autorun_pet"]),
                     locked=self.locked, haslock=bool(self.cfg["lock"]),
                     ai=f"{ai.VERSION} · AI: " + (ai.state or ("ready" if ai.key() else "key இல்லை")))
        if s["locked"]:             # pet-க்கு பேச்சு மட்டும்
            s.update(indexes=[], stocks=[], error="")
        return s

    def premarket(self, label, price, flush=True):
        raw = self.demo.fetch(label, self.now()) if self.demo else E.fetch(E.SYMBOLS[label])
        prev = raw[raw.index.date < self.now().date()].Close.iloc[-1]
        gap = (price / prev - 1) * 100
        self.say("alert", f"{E.NAMES[label]} பாத்துட்டேன்டா. {E.bias(gap)[1]}.")
        if flush:
            self.flush()
        return dict(gap=round(float(gap), 2), bias=E.bias(gap)[1])


def num(x):
    return None if x is None or x != x else round(float(x), 2)


def saved_window(w):
    """முதல் முறை / screen-க்கு வெளியே என்றால் maximized."""
    import webview
    try:
        if w and any(s.x - 50 <= w["x"] < s.x + s.width - 100 and s.y - 10 <= w["y"] < s.y + s.height - 100
                     for s in webview.screens):
            return dict(width=w["width"], height=w["height"], x=w["x"], y=w["y"], maximized=w["max"])
    except Exception:
        pass
    return dict(maximized=True)


def remember_window(core, win):
    state = dict(core.cfg.get("window") or dict(width=1366, height=760, x=40, y=40, max=True))

    def resized(width, height):
        if not state["max"] and width > 400:
            state.update(width=int(width), height=int(height))

    def moved(x, y):
        if not state["max"] and x > -10000:
            state.update(x=int(x), y=int(y))

    win.events.resized += resized
    win.events.moved += moved
    win.events.maximized += lambda: state.update(max=True)
    win.events.restored += lambda: state.update(max=False)
    win.events.closing += lambda: core.setting("window", dict(state))


def serve(core, port=PORT):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, kind="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return self.headers.get("Host", "").split(":")[0] == "127.0.0.1"

        def do_GET(self):
            if not self.local():
                return self.send(403, b"{}")
            path = self.path.split("?")[0]
            if path == "/kite":
                try:
                    from urllib.parse import parse_qs, urlsplit
                    K.login(parse_qs(urlsplit(self.path).query)["request_token"][0])
                    msg = "Kite login ஆச்சு. இந்த tab-ஐ மூடலாம்."
                except Exception:
                    msg = "Kite login ஆகலை. App-ஐ மறுபடி திற."
                return self.send(200, msg.encode(), "text/plain; charset=utf-8")
            if path == "/api/wake":          # இரண்டாவது முறை திறந்தால் window-ஐ காட்டு
                core.show()
                return self.send(200, b"{}")
            if path == "/api/state":
                return self.send(200, json.dumps(core.snapshot()).encode())
            if path in ("/", "/pet"):
                page = (ROOT / "ui" / ("pet.html" if path == "/pet" else "index.html")).read_text(encoding="utf-8")
                if path == "/":
                    page = page.replace("</body>", keys.PANEL + "</body>") if "</body>" in page else page + keys.PANEL
                return self.send(200, page.replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
            base = {"/audio/": AUDIO, "/assets/": ROOT / "ui" / "assets"}
            for prefix, folder in base.items():
                f = folder / Path(path).name
                if path.startswith(prefix) and f.is_file():
                    kind = "audio/mpeg" if f.suffix == ".mp3" else "image/png" if f.suffix == ".png" else "application/javascript"
                    return self.send(200, f.read_bytes(), kind)
            name = path.removeprefix("/audio/")
            if path.startswith("/audio/") and name in core.tts:
                def start():
                    self.send_response(200)
                    self.send_header("Content-Type", "audio/mpeg")
                    self.send_header("Connection", "close")
                    self.end_headers()
                self.close_connection = True
                if core.stream_voice(name, start, self.wfile.write):
                    return
            self.send(404, b"{}")

        def do_POST(self):
            if not self.local() or self.headers.get("X-Token") != TOKEN:
                return self.send(403, b"{}")
            try:
                d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 2000)))
                p = self.path
                reply = lambda x: self.send(200, json.dumps(x).encode())
                if p == "/api/unlock":
                    return reply(core.unlock(str(d["password"])[:64]))
                if p == "/api/password/reset":
                    return reply(core.reset_password(str(d["code"])[:40], str(d["password"])[:65]))
                if p == "/api/show":
                    core.show()
                    return self.send(200, b"{}")
                if core.locked:
                    return self.send(423, b"{}")
                if p == "/api/lock":
                    core.locked = bool(core.cfg["lock"])
                    core.hush.set()
                    return self.send(200, b"{}")
                if p == "/api/password/set":
                    return reply(core.set_password(str(d["password"])[:65], str(d.get("old", ""))[:64]))
                if p == "/api/password/remove":
                    return reply(core.remove_password(str(d["old"])[:64]))
                if p == "/api/prefs":
                    core.prefs(d)
                    return reply({})
                if p == "/api/keys":
                    note, kind = "", d.get("kind")
                    if kind in keys.FIELDS:
                        note = keys.save(kind, d.get("values") or {})
                        if kind == "kite" and not note:
                            note = core.source_choice("kite")
                    return reply(dict(note=note, status=keys.status()))
                if p == "/api/stock/add":
                    return reply(dict(note=core.add_stock(str(d["symbol"])[:30], str(d["exchange"]))))
                if p == "/api/stock/remove":
                    return reply(dict(note=core.remove_stock(str(d["symbol"])[:30])))
                if self.path == "/api/mode" and d["mode"] in ("run", "pause", "stop"):
                    core.mode = d["mode"]
                    return self.send(200, b"{}")
                if self.path == "/api/autorun" and d["key"] in ("app", "pet") and isinstance(d["on"], bool):
                    return self.send(200, json.dumps(dict(note=core.autorun(d["key"], d["on"]))).encode())
                if self.path == "/api/premarket" and d["name"] in E.SYMBOLS and 0 < float(d["price"]) < 1e7:
                    return self.send(200, json.dumps(core.premarket(d["name"], float(d["price"]))).encode())
                if self.path == "/api/chat" and str(d["text"]).strip():
                    core.chat(str(d["text"])[:200])
                    return self.send(200, b"{}")
                if self.path == "/api/listen":
                    return self.send(200, json.dumps(dict(text=core.listen())).encode())
                if self.path == "/api/hush":
                    core.hush.set()
                    return self.send(200, b"{}")
                if self.path == "/api/source" and d["source"] in ("yahoo", "kite"):
                    return self.send(200, json.dumps(dict(note=core.source_choice(d["source"]))).encode())
                if self.path == "/api/show":
                    core.show()
                    return self.send(200, b"{}")
                self.send(400, b"{}")
            except Exception:
                self.send(400, b"{}")

    core.show = getattr(core, "show", lambda: None)
    class Server(ThreadingHTTPServer):
        allow_reuse_address = sys.platform != "win32"    # Windows-ல் இரண்டு app ஒரே port பிடிக்காமல்

    server = Server(("127.0.0.1", port), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    core = Core(demo="--demo" in sys.argv)
    single = sys.platform == "win32" and not core.demo     # boot.py mutex ஏற்கனவே ஒரே app-ஐ உறுதி செய்தது
    try:
        server = serve(core)
    except OSError:
        if not single:              # ஏற்கனவே ஓடுகிறது
            if "--startup" not in sys.argv:
                boot.wake(PORT)
            return
        server = serve(core, 0)     # port-ஐ வேறு program பிடித்திருக்கிறது: வேறு port-ல் திற
    port = server.server_port
    if single:
        boot.publish(port=port)
    threading.Thread(target=core.loop, daemon=True).start()
    threading.Thread(target=core.fast_loop, daemon=True).start()
    if not core.demo and K.enabled and (login_url := K.start()):
        import webbrowser
        webbrowser.open(login_url)
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--autoplay-policy=no-user-gesture-required"
    import webview, pystray
    from PIL import Image
    url = f"http://127.0.0.1:{port}"
    show_main, show_pet = S.windows(core.cfg, "--startup" in sys.argv)
    core.front = "main" if show_main else "pet"
    win = webview.create_window("வேல் நண்பன்", url, min_size=(900, 600), background_color="#0a0b0d",
                                hidden=not show_main, **{"width": 1280, "height": 780, **saved_window(core.cfg.get("window"))})
    remember_window(core, win)
    # இந்த window எப்போதும் மறைந்தே இருக்கும்: pet mode-ல் குரல் play பண்ண மட்டும். தெரியும் pet = petwin.py
    voice = webview.create_window("Voice", url + "/pet", width=220, height=270, hidden=True)
    pet = {}

    def no_taskbar():
        if sys.platform == "win32":
            voice.native.ShowInTaskbar = False

    voice.events.before_show += lambda: no_taskbar()

    def pet_visible(on):
        if "set" in pet:
            pet["set"](on)

    def hush():
        voice.evaluate_js("player && player.pause(); window.speechSynthesis && speechSynthesis.cancel()")

    def make_pet():
        if sys.platform == "win32":
            pet["set"] = petwin.create(core, show, hush)
            pet["set"](core.front == "pet")

    def minimized():
        core.front = "pet"
        pet_visible(True)

    def restored():
        if hidden.is_set():         # மறைந்த window-ன் maximize event pet-ஐ மறைக்கக் கூடாது
            return
        core.front = "main"
        pet_visible(False)

    quitting, hidden = threading.Event(), threading.Event()
    if not show_main:
        hidden.set()

    def show():
        if quitting.is_set():
            raise RuntimeError("மூடிக்கொண்டிருக்கிறது")
        hidden.clear()
        core.front = "main"
        pet_visible(False)
        win.show()
        if sys.platform == "win32":     # minimize ஆகியிருந்தால் மட்டும்; maximized அளவு அப்படியே இருக்கும்
            import ctypes
            hwnd = ctypes.c_void_p(win.native.Handle.ToInt64())
            if ctypes.windll.user32.IsIconic(hwnd):
                ctypes.windll.user32.ShowWindow(hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        else:
            win.restore()

    def closing():
        if quitting.is_set():
            return True
        core.front = "pet"
        core.locked = bool(core.cfg["lock"])     # மூடினால் lock
        hidden.set()
        threading.Timer(0.1, lambda: hidden.is_set() and (win.hide(), pet_visible(True))).start()
        return False

    def quit_app(icon, _):
        if quitting.is_set():
            return
        quitting.set()
        watchdog = threading.Timer(5, os._exit, (0,))     # எதாவது சிக்கினாலும் process கண்டிப்பாக முடியும்
        watchdog.daemon = True
        watchdog.start()

        def close_server():
            server.shutdown()
            server.server_close()

        for step in (close_server, boot.release, icon.stop, lambda: pet_visible(False), voice.destroy, win.destroy):
            try:
                step()
            except Exception:
                pass                # ஒன்று தோற்றாலும் மீதியை மூடு

    def allow_shutdown(_, e):       # Windows shutdown / Task Manager-ஐ தடுக்காதே
        from System.Windows.Forms import CloseReason
        if e.CloseReason in (CloseReason.WindowsShutDown, CloseReason.TaskManagerClosing):
            e.Cancel = False

    def hook_shutdown():
        if sys.platform == "win32":
            win.native.FormClosing += allow_shutdown

    img = Image.open(ROOT / "ui" / "assets" / "icon.ico")
    tray = pystray.Icon("vel", img, "வேல் நண்பன்", pystray.Menu(
        pystray.MenuItem("திற", lambda *_: show(), default=True),
        pystray.MenuItem("முழுவதும் மூடு", quit_app)))
    core.show = show
    core.notify = lambda title, text: tray.notify(text, title) if tray.HAS_NOTIFICATION else None
    win.events.closing += closing
    win.events.before_show += lambda: make_pet()
    win.events.before_show += lambda: hook_shutdown()
    win.events.minimized += lambda: minimized()
    win.events.restored += lambda: restored()
    win.events.maximized += lambda: restored()      # maximized window திரும்ப வரும்போது
    tray.run_detached()
    boot.done()
    webview.start(lambda: boot.publish(ready=True) if single else None)
    boot.release()
    tray.stop()


def run():
    """எப்படி முடிந்தாலும் process மீதி இருக்கக் கூடாது; error வந்தால் தெரியப்படுத்து."""
    code = 0
    try:
        main()
    except Exception:
        import traceback
        code = 1
        boot.done()
        boot.release()
        try:
            boot.DIR.mkdir(parents=True, exist_ok=True)
            boot.LOG.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        boot.message(f"App திறக்க முடியல. விவரம்: {boot.LOG}")
    os._exit(code)


if __name__ == "__main__":
    run()
