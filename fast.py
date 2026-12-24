"""5 நிமிட scalping உதவி (கூடுதல் module). engine.py strategy-ஐ மாற்றாது; order போடாது."""
import json
from collections import deque

COST = 3.0          # brokerage + slippage, index points (உன் செலவுக்கு மாற்று)
WIN = 10            # வேகம் அளக்கும் விநாடி


class Fast:
    def __init__(self, path=None):
        self.path, self.ticks, self.bucket, self.open = path, deque(maxlen=400), None, None
        self.run, self.pending, self.said, self.side = None, [], set(), 0
        try:
            self.log = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.log = []

    def _close_candle(self):
        if not self.ticks or self.open is None:
            return
        last = self.ticks[-1][1]
        for a in self.pending:
            pts = (last - a["price"]) * a["dir"]
            self.log.append(dict(a, close=last, right=pts > 0, net=round(pts - COST, 2)))
        self.pending = []
        if r := self.run:
            r["count"] += 1
            good = (last - self.open) * r["dir"] > 0
            r["status"] = "தொடர்கிறது" if good else "ரத்து"
            if not good or r["count"] > 3:
                self.run = None
        if self.path:
            self.log = self.log[-500:]
            self.path.write_text(json.dumps(self.log), encoding="utf-8")

    def stats(self):
        out = {}
        for kind in ("early", "confirmed"):
            x = [a for a in self.log if a["kind"] == kind]
            out[kind] = dict(n=len(x), right=sum(a["right"] for a in x), net=round(sum(a["net"] for a in x), 1))
        return out

    def update(self, price, now, bars=None, signal=None, live=True):
        """விநாடிக்கு ஒரு முறை. bars = முடிந்த 5 நிமிட candle-கள், signal = strategy entry 1 / -1 / 0."""
        ts = now.timestamp()
        bucket = int(ts // 300)
        prev = self.ticks[-1] if self.ticks else None
        bad = ("feed இல்லை" if not live or price is None else
               "அசாதாரண விலை" if prev and abs(price / prev[1] - 1) > 0.005 and ts - prev[0] < 5 else None)
        if bucket != self.bucket:
            self._close_candle()
            self.bucket, self.open, self.side = bucket, None, 0
        if bad:
            return dict(box="DATA NOT RELIABLE", color="grey", check=bad), None
        if prev and ts - prev[0] > 5:
            self.ticks.clear()                  # இடைவெளி வந்தால் பழைய tick வேண்டாம்
        self.ticks.append((ts, price))
        if self.open is None:
            self.open = price
        have = bars is not None and len(bars) >= 20
        atr = float((bars.High - bars.Low).tail(14).mean()) if have else price * 0.001
        need = max(atr * 0.3, price * 0.0002)
        win = [p for t, p in self.ticks if ts - t <= WIN]
        steps = [b - a for a, b in zip(win, win[1:]) if b != a]
        move = price - win[0]
        d = 1 if move > 0 else -1 if move < 0 else 0
        mid = win[len(win) // 2]
        accel = (price - mid) * d > (mid - win[0]) * d
        spike = not steps or max(abs(s) for s in steps) > 0.7 * abs(move)
        fast = d and abs(move) >= need and sum(s * d > 0 for s in steps) >= 3 and not spike
        body = price - self.open
        his = [p for t, p in self.ticks if int(t // 300) == bucket]
        high, low = max(his), min(his)
        clear = abs(body) >= 0.15 * atr and abs(body) >= 0.5 * (high - low)
        side = (1 if body > 0 else -1) if clear else 0
        notes = []
        if have:
            ph, pl = float(bars.High.iloc[-1]), float(bars.Low.iloc[-1])
            if price > ph: notes.append("முந்தைய உச்சம் உடைப்பு")
            elif high > ph: notes.append("பொய் உடைப்பு (மேலே)"); side = min(side, 0)
            if price < pl: notes.append("முந்தைய தாழ்வு உடைப்பு")
            elif low < pl: notes.append("பொய் உடைப்பு (கீழே)"); side = max(side, 0)
            if float((bars.High - bars.Low).tail(3).mean()) < 0.6 * atr: notes.append("பக்கவாட்டு சந்தை")
            trend = float(bars.Close.iloc[-1] - bars.Close.iloc[-7])
            notes.append("15 நிமிட போக்கு: " + ("ஏற்றம்" if trend > 0 else "இறக்கம்"))
        if high - low > 1.5 * atr: notes.append("அதிக அலைவு")
        if fast and not accel: notes.append("வேகம் குறைகிறது")
        say = None
        confirmed = fast and side == d and signal == d
        kind = "confirmed" if confirmed else "early" if fast else None
        if kind and (bucket, kind) not in self.said:
            self.said.add((bucket, kind))
            self.pending.append(dict(time=f"{now:%d/%m %H:%M:%S}", price=price, dir=d, kind=kind))
            word = "ஏற்றம்" if d > 0 else "இறக்கம்"
            say = (f"{'இப்போ வாங்கு, கால்' if d > 0 else 'இப்போ விற்பனை பக்கம், புட்'}. ஸ்டாப் லாஸ் போடு." if confirmed
                   else f"வேகமான {word} ஆரம்பம். இன்னும் உறுதி இல்லை.")
            if not self.run:
                self.run = dict(dir=d, count=1, status="ஆரம்பம், உறுதி இல்லை")
        elif (self.side and side == -self.side and (bucket, "cancel") not in self.said
              and any((bucket, k) in self.said for k in ("early", "confirmed"))):
            self.said.add((bucket, "cancel"))
            say = "கவனம். பக்கம் மாறிவிட்டது. முந்தைய அறிவிப்பு ரத்து."
            self.run = None
        self.side = side or self.side
        box, color = (("BUY NOW", "green") if d > 0 else ("SELL NOW", "red")) if confirmed else \
                     ((("EARLY RISE" if d > 0 else "EARLY FALL"), "yellow") if fast else ("WAIT", "grey"))
        mom = "ஏற்றம்" if d > 0 and abs(move) > need / 2 else "இறக்கம்" if d < 0 and abs(move) > need / 2 else "இல்லை"
        r = self.run
        return dict(box=box, color=color, check="சரி", points=round(body, 1), pct=round(body / self.open * 100, 2),
                    age=int(ts % 300), strength=min(3, int(abs(move) / need)), momentum=mom,
                    side={1: "BULLISH", -1: "BEARISH", 0: "NO CLEAR SIDE"}[side],
                    close={1: "பச்சையில் முடியலாம்", -1: "சிவப்பில் முடியலாம்", 0: "தெளிவு இல்லை"}[side],
                    chance="YES" if confirmed else "NO",
                    reason="வேகம் + பக்கம் + strategy entry மூன்றும் ஒன்று" if confirmed else
                           "strategy entry இன்னும் இல்லை" if fast else "வேகம் போதவில்லை",
                    run=f"3 கேண்டில் ஓட்டம்: {r['count']}/3 {r['status']}" if r else "",
                    notes=" · ".join(notes)), say
