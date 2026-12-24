"""9:00-9:15 முன் சந்தை: broker live விலை screen-ல், 9:13-ல் ஒரே ஒரு குரல் alert."""
import angel as N
import engine as E
import kite as K

seen = {}          # label -> (price, gap%) இன்று
day = None


def available():
    return bool((K.client and K.enabled) or N.keys(K.DIR))


def quote(ticker):
    try:
        if K.client and K.enabled:
            return K.ltp(ticker)
        if k := N.keys(K.DIR):
            return K._cached(("pre", ticker), 2, lambda: N.ltp(k, ticker))
    except Exception:
        pass
    return None


def chart(before, now):
    """நேற்றைய வரை 5 நிமிட chart: 6 அடையாளத்தில் (ஏற்றம், இறக்கம்) எத்தனை. Data போதாவிட்டால் None."""
    bars = E.to_5min(before, now)
    if len(bars) < 60:
        return None
    return votes(E.indicators(bars))


def votes(b):
    c, price = b.Close, float(b.Close.iloc[-1])
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    down = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    rsi = 100 * up / (up + down) if up + down else 50.0
    side = lambda ref: int(price > ref) - int(price < ref)
    marks = [side(b.ma50.iloc[-1]), side(b.st.iloc[-1]), b.sdir.iloc[-1], b.ha.iloc[-1],
             int(rsi > 55) - int(rsi < 45), side(c.iloc[-12])]
    return sum(int(v) > 0 for v in marks), sum(int(v) < 0 for v in marks)


def decide(gap, votes):
    """(kind, சொல்). Gap-ம் chart-ம் ஒரே பக்கம் சொன்னால் மட்டும் CALL / PUT."""
    if votes is None:
        return "wait", "சார்ட் data போதல, 9:30 வரை காத்திரு"
    up, down = votes
    total = up - down + (2 if gap > 0.1 else -2 if gap < -0.1 else 0)
    if total >= 4 and gap >= -0.1:
        side, word, n = "call", "கால் பக்கம்", up
    elif total <= -4 and gap <= 0.1:
        side, word, n = "put", "புட் பக்கம்", down
    else:
        return "wait", f"இப்போ எடுக்காதே, 9:30 வரை காத்திரு (சார்ட் {up} ஏற்றம், {down} இறக்கம்)"
    return side, f"{word} (சார்ட் 6-ல் {n})" + (", பெரிய இடைவெளி, துரத்தாதே" if abs(gap) > 1 else "")


def apply(label, ticker, raw, now, item):
    """9:00-9:15-ல் item-ஐ live pre-open விலையால் மாற்று."""
    global day
    if day != now.date():
        day = now.date()
        seen.clear()
    if label not in E.SYMBOLS or now.weekday() > 4 or not "09:00" <= f"{now:%H:%M}" < "09:15":
        return
    before = raw[raw.index.date < now.date()]
    price = quote(ticker)
    if price is None or before.empty:
        item.update(title="சந்தை முன் நேரம்", text="Live pre-open விலை கிடைக்கல. Settings-ல் Angel / Kite connect பாரு.")
        return
    prev = float(before.Close.iloc[-1])
    gap = (price / prev - 1) * 100
    kind, word = decide(gap, chart(before, now))
    seen[label] = (price, gap, word)
    item.update(price=round(price, 2), change=round(gap, 2), kind=kind, title="சந்தை முன் நேரம்", levels=None,
                text=f"முன் சந்தை {price:,.2f} ({gap:+.2f}%). 9:15 பக்கம்: {word}.",
                note=f"நேற்று முடிவு {prev:,.2f} · {now:%H:%M:%S}")


def alert(now, done, selected=None):
    """9:13-ல் (விலை வராவிட்டால் 9:14-ல்) ஒரு முறை. பேச வேண்டாம் என்றால் None."""
    t, key = f"{now:%H:%M}", (now.date(), "preopen-alert")
    ready = len(seen) == len(E.SYMBOLS)
    if key in done or now.weekday() > 4 or not "09:13" <= t < "09:15" or (not ready and t < "09:14"):
        return None
    done.add(key)
    if not seen:
        return "alert", "முன் சந்தை விலை கிடைக்கல. சார்ட் பார்க்காமல் 9:15-ல் டிரேட் எடுக்காதே.", True
    parts = [f"{E.NAMES[n]} {abs(g):.2f} சதவீதம் {'ஏற்றம்' if g >= 0 else 'இறக்கம்'}. {word}." for n, (_, g, word) in seen.items() if selected not in seen or n == selected]
    return "alert", "9:15 முன் அறிவிப்பு. " + " ".join(parts) + " இது கணிப்பு மட்டும். ஸ்டாப் லாஸ் இல்லாமல் எடுக்காதே.", True
