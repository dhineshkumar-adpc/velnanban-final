"""Google Gemini: பேச்சு/கேள்விக்கு மட்டும். Alert, entry, SL, target எல்லாம் engine.py தான்."""
import json, re, urllib.error, urllib.request
from pathlib import Path
import startup

VERSION = "v21"
MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash")   # ஒன்று இல்லையென்றால் அடுத்தது
state = ""                  # கடைசி AI முயற்சி: "" / "OK" / பிரச்சனை
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
LOCAL = Path(__file__).with_name("gemini.txt")     # .gitignore-ல் உள்ளது
history = []                # கடைசி சில பேச்சு: "அப்புறம்?" போன்ற கேள்வி புரிய


def key():
    for path in (startup.FILE.parent / "gemini.txt", LOCAL):
        try:
            if found := path.read_text(encoding="utf-8-sig").strip():
                return found
        except OSError:
            pass
    return ""


def context(indexes):
    keep = ("name", "price", "change", "title", "text", "lines", "levels", "trades", "wins", "losses", "adv", "note")
    return json.dumps([{k: i.get(k) for k in keep} for i in indexes], ensure_ascii=False, default=float)


def reply(text, name, indexes, api_key, info=None):
    rules = (f"நீ 'வேல் நண்பன்', {name}-ன் நெருங்கிய நண்பன். எப்போதும் casual பேச்சுத் தமிழில், தமிழ் எழுத்தில் பேசு "
             "(மச்சான், டா). Tanglish, English-ல் கேட்டாலும், எப்படி கேட்டாலும், எதைப் பற்றி கேட்டாலும் பதில் சொல். "
             "இது குரலில் படிக்கப்படும்: கேட்டதற்கு மட்டும் நேர்த்தியான 1 அல்லது 2 சிறு வாக்கியம், markdown, emoji, பட்டியல் வேண்டாம். "
             "Market எண்களை கீழே உள்ள APP DATA-வில் இருந்து மட்டும் சொல்; levels = [entry, stop loss, target]. "
             "Data-வில் இல்லாத எண்ணை ஊகிக்காதே, 'data இல்ல' என்று சொல். title 'Data பழையது' அல்லது "
             "'இன்னும் வரவில்லை' என்றால் அது live இல்லை என்று சொல். லாபம் உறுதி என்று சொல்லாதே. "
             "App data-வில் இல்லாத இன்றைய செய்தி உனக்குத் தெரியாது. கேட்ட கேள்விக்கு நேரடியாக பதில் சொல்.\n"
             "APP INFO: " + json.dumps(info or {}, ensure_ascii=False, default=str) + "\nAPP DATA: " + context(indexes))
    if (info or {}).get("lang") == "en":
        rules += "\nIMPORTANT: The user switched to English. Reply in simple casual English only, 1-2 short sentences."
    turn = {"role": "user", "parts": [{"text": text[:500]}]}
    body = {"systemInstruction": {"parts": [{"text": rules}]}, "contents": history[-8:] + [turn],
            "generationConfig": {"maxOutputTokens": 800}}
    for n, model in enumerate(MODELS):
        req = urllib.request.Request(URL.format(model), json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                parts = json.load(r)["candidates"][0]["content"]["parts"]
            break
        except urllib.error.HTTPError as e:
            if e.code not in (404, 429, 500, 503) or n == len(MODELS) - 1:
                raise
    out = " ".join(p.get("text", "") for p in parts if not p.get("thought")).replace("*", "").strip()
    if not out:
        raise ValueError("empty reply")
    history.extend([turn, {"role": "model", "parts": [{"text": out}]}])
    del history[:-8]
    return out


def translate(text):
    """English mode: தமிழ் alert -> English. எண்கள் மாறினால் / AI இல்லையென்றால் தமிழே."""
    api_key = key()
    if not api_key or not any("\u0b80" <= ch <= "\u0bff" for ch in text):
        return text
    body = {"contents": [{"role": "user", "parts": [{"text":
            "Translate this Tamil trading alert to short natural English. Keep every number exactly. Call/Put stay as is. Output only the translation:\n" + text}]}]}
    try:
        req = urllib.request.Request(URL.format(MODELS[0]), json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "x-goog-api-key": api_key})
        with urllib.request.urlopen(req, timeout=6) as r:
            out = "".join(p.get("text", "") for p in json.load(r)["candidates"][0]["content"]["parts"]).strip()
        numbers = lambda s: sorted(re.findall(r"\d+(?:\.\d+)?", s.replace(",", "")))
        return out if out and numbers(out) == numbers(text) else text
    except Exception:
        return text


def chat(text, name, indexes, fallback, info=None):
    """fallback = (mood, reply) பழைய keyword பதில்; key இல்லை / AI தவறினால் அதுவே, காரணத்துடன்."""
    global state
    api_key = key()
    if not api_key:
        state = "key இல்லை"
        return fallback[0], f"AI key இல்லடா. {fallback[1]}"
    try:
        out = reply(text, name, indexes, api_key, info)
        state = "OK"
        return fallback[0], out
    except urllib.error.HTTPError as e:
        state = {429: "free limit தீர்ந்தது", 400: "key சரியா பாரு", 401: "key சரியா பாரு",
                 403: "key சரியா பாரு"}.get(e.code, f"error {e.code}")
    except Exception:
        state = "net / பதில் பிரச்சனை"
    return fallback[0], f"AI கிடைக்கல, {state}. {fallback[1]}"


if __name__ == "__main__":          # check-gemini.bat: key வேலை செய்கிறதா
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print("OK:", reply("hi machan", "machan", [], key()))
    except urllib.error.HTTPError as e:
        print("FAIL", e.code, e.read().decode(errors="replace")[:600])
    except Exception as e:
        print("FAIL", repr(e))
