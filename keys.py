"""App-க்குள் இருந்தே key சேமித்து connect. Key-ஐ screen-க்கு ஒருபோதும் திருப்பி அனுப்பாது."""
import base64, json
import ai, brand, startup
import angel as N
import kite as K

FIELDS = dict(gemini=("api_key",), angel=N.FIELDS, kite=("api_key", "api_secret"))


def load(kind):
    try:
        return json.loads((K.DIR / f"{kind}.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def saved(kind):
    if kind == "gemini":
        return bool(ai.key())
    d = load(kind)
    return all(d.get(f) for f in FIELDS[kind])


def status():
    ok = dict(gemini=ai.state == "OK", angel=bool(N.session["jwt"]), kite=bool(K.client))
    return {k: "✅ connect ஆச்சு" if ok[k] else "💾 key இருக்கு, connect ஆகலை" if saved(k) else "✖ key இல்லை"
            for k in FIELDS}


def save(kind, values):
    """காலியாக விட்ட box-க்கு பழைய value இருக்கும். பிரச்சனை என்றால் அதன் விளக்கம்."""
    new = {f: str(values.get(f, "")).strip()[:200] for f in FIELDS[kind]}
    data = {f: new[f] or load(kind).get(f, "") for f in FIELDS[kind]}
    if kind == "angel" and new["totp_secret"]:
        s = data["totp_secret"] = new["totp_secret"].replace(" ", "").upper()
        try:
            base64.b32decode(s + "=" * (-len(s) % 8))
            assert len(s) >= 16
        except Exception:
            return "TOTP secret தப்பு. 6 இலக்க code இல்லை; QR கீழே உள்ள நீள எழுத்து (A-Z, 2-7)."
    if kind == "gemini":
        if not new["api_key"] and not ai.key():
            return "Key போடு."
    elif not all(data.values()):
        return "எல்லா box-ஐயும் நிரப்பு."
    K.DIR.mkdir(parents=True, exist_ok=True)
    if kind == "gemini":
        if new["api_key"]:
            (startup.FILE.parent / "gemini.txt").write_text(new["api_key"], encoding="utf-8")
        ai.chat("hi", "machan", [], ("calm", ""))           # உடனே test
        return "Gemini connect ஆச்சு." if ai.state == "OK" else f"Gemini: {ai.state}"
    (K.DIR / f"{kind}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    K._cache.clear()
    if kind == "angel":
        N.session["jwt"] = N.session["fail"] = None
        try:
            N.login(data)                                   # ஒரே ஒரு முயற்சி (account lock ஆகாமல்)
        except Exception as ex:
            return f"Angel fail: {str(ex)[:80]}"
        return "Angel One connect ஆச்சு."
    K.client = None
    K.SESSION.unlink(missing_ok=True)
    return ""                                               # Kite: அடுத்து browser login


# Settings tab: app.py இதை page-ல் சேர்க்கும் (ui/index.html-ஐ நம்பாது)
PANEL = r"""
<style>#cfgbtn{position:fixed;left:12px;bottom:12px;width:175px;z-index:5;background:#f5b81f;color:#111;font-weight:700}
#cfg{position:fixed;inset:0;z-index:6;background:#000b;display:flex;align-items:center;justify-content:center}#cfg[hidden],#cfg form[hidden]{display:none}
#cfg>div{width:380px;max-width:94vw;max-height:94vh;overflow:auto;background:#111628;border:1px solid #c9a24a;border-radius:14px;padding:16px}
#cfg input,#cfg form button{display:block;width:100%;margin-top:8px}#cfg .tabs{display:flex;gap:6px;margin:10px 0}#cfg .tabs button{flex:1}#cfg .on{border-color:#f5b81f;color:#111;font-weight:700}#vbar{position:fixed;left:12px;bottom:62px;width:175px;z-index:5;font-size:12px}#fc{margin-bottom:6px;color:#f5b81f;line-height:1.5}#vbar button{padding:4px 7px}#vvol{flex:1;min-width:0;width:60px}#sbox{flex:none;border-radius:14px;padding:10px 12px;margin:8px 0;text-align:center;font-size:12px;color:#fff;line-height:1.5}#sbox b{display:block;font-size:20px}#sbox[hidden]{display:none}#sbox.green{background:#0f8a4b}#sbox.red{background:#b4232c}#sbox.yellow{background:#f5b81f;color:#111}#sbox.grey{background:#2a3045}</style>
<div id="sbox" hidden></div>
<div id="vbar"><div id="fc"></div><div style="display:flex;gap:4px"><button type="button" id="vmute">🔊</button><input type="range" id="vvol" min="0" max="100"><button type="button" id="vlang">தமிழ்</button></div></div>
<button type="button" id="cfgbtn">⚙ Settings · v21</button>
<div id="cfg" hidden><div><div style="display:flex;justify-content:space-between;align-items:center"><b>Settings</b><button type="button" id="cfgx">✕</button></div>
<div class="tabs"><button type="button" data-tab="angel">Angel One</button><button type="button" data-tab="kite">Kite</button><button type="button" data-tab="gemini">Gemini AI</button><button type="button" data-tab="guide">📘 Guide</button><button type="button" data-tab="copy">© Copyright</button></div>
<div class="mut" id="cfgst"></div>
<form data-kind="angel" hidden><input type="password" name="api_key" placeholder="API key" autocomplete="new-password"><input type="text" name="client_code" placeholder="Client ID" autocomplete="new-password"><input type="password" name="mpin" placeholder="MPIN" autocomplete="new-password"><input type="password" name="totp_secret" placeholder="TOTP secret (QR கீழே உள்ள நீள key)" autocomplete="new-password"><div class="mut">smartapi.angelone.in. Save ஆனதை மாற்ற அந்த box மட்டும் நிரப்பு.</div><button>Save &amp; Connect</button></form><form data-kind="kite" hidden><input type="password" name="api_key" placeholder="API key" autocomplete="new-password"><input type="password" name="api_secret" placeholder="API secret" autocomplete="new-password"><div class="mut">Live data-க்கு ₹500/மாதம் plan. Redirect URL: <span id="cfgurl"></span></div><button>Save &amp; Connect</button></form><form data-kind="gemini" hidden><input type="password" name="api_key" placeholder="API key" autocomplete="new-password"><div class="mut">aistudio.google.com/api-keys</div><button>Save &amp; Connect</button></form>
<div id="cfgguide" hidden style="text-align:left;line-height:1.6;max-height:60vh;overflow:auto">
<b style="color:#f5b81f">1) Angel One API key எப்படி வாங்குறது</b>
<ol style="padding-left:18px;margin:6px 0">
<li><a href="https://smartapi.angelone.in" target="_blank" rel="noopener" style="color:#f5b81f">smartapi.angelone.in</a>-ல் உங்க Angel One trading account கொண்டு Login செய்.</li>
<li>"Create new App" → App type: <b>Trading / Market Data</b> → Create.</li>
<li>கிடைக்கும் <b>API key</b>-ஐ Angel One tab-ல் முதல் box-ல் paste செய்.</li>
<li><b>Client ID</b> = உங்க Angel login-ல் இருக்கிற Client Code (உதா: A123456).</li>
<li><b>MPIN</b> = App/Web login-ல் நீங்க போடற 4 இலக்க MPIN.</li>
<li><b>TOTP secret</b>: Angel One app-ல் Profile → My Settings → Enable TOTP → QR காட்டும்போது அதுக்கு கீழே "Manual key / Secret key" என்று ஒரு நீண்ட எழுத்து (A-Z, 2-7) இருக்கும் — அதை copy பண்ணு. (QR scan பண்ணி கிடைக்கிற 6 இலக்க code இல்ல, அந்த secret key தான் வேணும்.)</li>
<li>எல்லாம் நிரப்பி Save &amp; Connect அழுத்து. "Angel One connect ஆச்சு" என்று வந்தா ரெடி — இனி Yahoo delay இல்லாம நேரடி live data வரும்.</li>
</ol>
<b style="color:#f5b81f">2) Gemini AI key எப்படி வாங்குறது</b>
<ol style="padding-left:18px;margin:6px 0">
<li><a href="https://aistudio.google.com/api-keys" target="_blank" rel="noopener" style="color:#f5b81f">aistudio.google.com/api-keys</a>-ல் உங்க Google account-ல் Login செய்.</li>
<li>"Create API key" → புது project அல்லது இருக்கிற project தேர்ந்தெடு.</li>
<li>கிடைக்கிற key-ஐ Gemini AI tab-ல் paste செய்து Save &amp; Connect அழுத்து.</li>
<li>இது வேல் நண்பன்-ன் குரல் பேச்சு (chat), English translate, pre-open bias சொல்றதுக்கு பயன்படும். Free tier-ல் ஒரு நாளைக்கு limit முடிஞ்சா "free limit தீர்ந்தது" என்று காட்டும் — மறுநாள் தானா ரீசெட் ஆகும்.</li>
</ol>
<b style="color:#f5b81f">3) App-ஐ எப்படி use பண்றது</b>
<ol style="padding-left:18px;margin:6px 0">
<li>இடது பக்கம் symbol (RELIANCE, TCS, NIFTY...) type செய்து <b>+ Add</b> — அதிகபட்சம் 8 stock.</li>
<li>காலை 9:00 app-ஐ திற. 9:12-க்கு pre-open விலையை type செய். 9:15-ல் ஓப்பன் bias சொல்லும். 9:30 முதல் live signal வரும்.</li>
<li>Signal box-ல் Side (CALL/PUT), Entry, SL, Target, Chance % எல்லாம் தெரியும் — இது indication மட்டும், order தானா போடாது.</li>
<li>வலது பக்கம் AppLock-ல் password வச்சா window lock ஆகும்; pet mode-ல் இருந்தும் signal சொல்லிக்கிட்டே இருக்கும்.</li>
<li>App, Pet ரெண்டுக்கும் தனி on/off switch இருக்கு — Pet மட்டும் வச்சா desktop-ல சின்ன நண்பன் மாதிரி ஓடும்.</li>
<li>🔊 பக்கத்துல Volume, Mute, தமிழ்/English குரல் மாத்த முடியும்.</li>
</ol>
<b style="color:#f5b81f">4) Microsoft Store-ல போட போறீங்களா?</b>
<p class="mut">Paid license / subscription setup பத்தி முழு விளக்கம் chat-ல் கேளு — Partner Center account, MSIX packaging, Store-ன் சொந்த subscription API இதெல்லாம் step-by-step சொல்றேன். இந்த panel-ல சுருக்கமா போட முடியாத அளவுக்கு பெரிய பதில் அது.</p>
</div>
__CPR__<div class="mut" id="cfgnote" style="margin-top:8px"></div></div></div>
<script>{ const t = document.getElementById("talk"); if (t) t.parentElement.prepend(document.getElementById("sbox")); }   // right panel-ன் மேலே
const picked = () => typeof tab === "string" ? tab : null;   // screen-ல் தேர்ந்த symbol
(() => {
const el = id => document.getElementById(id), forms = [...document.querySelectorAll("#cfg form")];
let tab = "angel", status = {};
const show = () => {
  forms.forEach(f => f.hidden = f.dataset.kind !== tab);
  el("cfgcpr").hidden = tab !== "copy";
  el("cfgguide").hidden = tab !== "guide";
  document.querySelectorAll("#cfg [data-tab]").forEach(b => b.classList.toggle("on", b.dataset.tab === tab));
  el("cfgst").textContent = tab === "guide" || tab === "copy" ? "" : (status[tab] || "");
};
const call = async body => {
  const r = await (await post("/api/keys", body)).json();
  status = r.status; show(); return r.note;
};
el("cfgbtn").onclick = () => { el("cfg").hidden = false; el("cfgnote").textContent = ""; show(); call({}).catch(() => el("cfgnote").textContent = "App lock-ல் இருக்கு. முதல்ல திற."); };
el("cfgx").onclick = () => el("cfg").hidden = true;
document.querySelectorAll("#cfg [data-tab]").forEach(b => b.onclick = () => { tab = b.dataset.tab; el("cfgnote").textContent = ""; show(); });
el("cfgurl").textContent = location.origin + "/kite";
forms.forEach(f => f.onsubmit = async e => {
  e.preventDefault(); el("cfgnote").textContent = "Connect பண்றேன்...";
  try { el("cfgnote").textContent = await call({kind: f.dataset.kind, values: Object.fromEntries(new FormData(f))}); f.reset(); }
  catch { el("cfgnote").textContent = "ஆகலை. App lock-ல் இருக்கா பாரு."; }
});
let sent = null, cur = {}, restored = false;
el("buddy")?.after(el("sbox"));                       // chart-ஐ மறைக்காமல் mascot-க்கு கீழே
const pref = d => post("/api/prefs", d).catch(() => {});
el("vmute").onclick = () => pref({mute: !cur.mute});
el("vvol").onchange = () => pref({volume: +el("vvol").value, mute: false});
el("vlang").onclick = () => pref({lang: cur.lang === "en" ? "ta" : "en"});
setInterval(async () => {
  try { cur = await (await fetch("/api/state")).json(); } catch { return; }
  if (cur.locked) return;
  if (!restored) { restored = true; if (cur.selected) tab = cur.selected; }
  if (picked() && picked() !== sent) { sent = picked(); await pref({selected: sent}); }
  el("vmute").textContent = cur.mute ? "🔇" : "🔊";
  el("vlang").textContent = cur.lang === "en" ? "English" : "தமிழ்";
  if (document.activeElement !== el("vvol")) el("vvol").value = cur.volume;
  const x = cur.box || {}, sb = el("sbox");
  sb.hidden = !x.box;
  if (x.box) {
    sb.className = x.color;
    const t = x.stats || {early:{n:0,right:0,net:0}, confirmed:{n:0,right:0,net:0}};
    const line = (n, v) => `${n} ${v.right}/${v.n} சரி, தவறு ${v.n - v.right}, நிகரம் ${v.net}`;
    sb.replaceChildren(Object.assign(document.createElement("b"), {textContent: x.box}), ...(x.side ? [
      `${x.name} · ${x.side} · வலிமை ${x.strength}/3 · ${x.points} pts (${x.pct}%) · ${x.age}s · data ${x.check}`,
      `வேகம்: ${x.momentum} · 5 நிமிட முடிவு: ${x.close} · TRADE CHANCE: ${x.chance} (${x.reason})`,
      [x.run, x.notes, x.demo ? ("⏳ " + (x.note || "Trial/Subscription")) : x.note].filter(Boolean).join(" · "),
      line("Early", t.early) + " | " + line("Confirmed", t.confirmed)]
      : [x.check]).map(v => Object.assign(document.createElement("div"), {textContent: v})));
  }
  el("fc").textContent = (cur.indexes.find(i => i.name === sent) || {}).forecast || "";
}, 500);
})();</script>
"""
PANEL = PANEL.replace("__CPR__", brand.HTML).replace("<style>", "<style>" + brand.STYLE, 1)
