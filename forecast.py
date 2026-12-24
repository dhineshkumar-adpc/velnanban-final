"""அடுத்த 5 நிமிட candle எந்தப் பக்கம்: அது உருவாகும் முன் ஒரு முறை சொல்லி, பிறகு மாற்றாது; சரியா என்று எண்ணும்."""
import pandas as pd
import engine as E
import preopen

done, pending, tally, shown, spoken, today = set(), [], {}, {}, {}, []


def update(label, raw, now):
    """(screen வரி, பேச வேண்டியது அல்லது None)"""
    if now.weekday() > 4 or not "09:15" <= f"{now:%H:%M}" < "15:20":
        return "", None
    if today != [now.date()]:
        today[:] = [now.date()]
        for store in (done, pending, tally, shown):
            store.clear()
    closed = E.to_5min(raw, now)
    for p in [p for p in pending if p[0] == label and p[1] in closed.index]:
        c, t = closed.loc[p[1]], tally.setdefault(label, [0, 0])
        t[0] += int((c.Close - c.Open) * p[2] > 0)
        t[1] += 1
        pending.remove(p)
    bar, left = E.forming_candle(raw, now)
    say = None
    if bar is not None and 0 < left <= 90 and (label, bar.index[0]) not in done:
        f = pd.concat([closed[list(bar.columns)].tail(220), bar])
        if len(f) >= 60:
            done.add((label, bar.index[0]))
            up, down = preopen.votes(E.indicators(f))
            d = 1 if up - down >= 3 else -1 if down - up >= 3 else 0
            word = {1: "கால் பக்கம்", -1: "புட் பக்கம்", 0: "தெளிவு இல்லை"}[d]
            nxt = bar.index[0] + pd.Timedelta(minutes=E.TF)
            shown[label] = f"{nxt:%H:%M} கேண்டில்: {word}" + (f" (6-ல் {up if d > 0 else down})" if d else "")
            if d:
                pending.append((label, nxt, d))
                if spoken.get(label) != (now.date(), d):
                    spoken[label] = (now.date(), d)
                    say = f"{E.NAMES[label]}. அடுத்த கேண்டில் {word} இருக்கலாம். உறுதி இல்லை."
    right, total = tally.get(label, [0, 0])
    text = shown.get(label, "")
    return text + (f" · இன்று சரி {right}/{total}" if text and total else ""), say
