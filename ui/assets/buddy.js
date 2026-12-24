// வேல் நண்பன் mascot + குரல். (ui/assets/murugan.png இருந்தால் அந்த படம் காட்டப்படும்)
const $ = id => document.getElementById(id);
const FACES = { love:["♥","M38 70 Q50 82 62 70"], happy:["^","M36 68 Q50 86 64 68"], alert:["★","M42 70 Q50 84 58 70 Q50 64 42 70"],
  angry:["angry","M38 76 Q50 66 62 76"], calm:["●","M40 72 Q50 78 60 72"], sad:["sad","M40 76 Q50 68 60 76"], sleep:["–","M44 74 L56 74"] };
const EMOJI = { love:"🥰", happy:"😄", alert:"🤩", angry:"😠", calm:"🙂", sad:"🥺", sleep:"😴" };
function eye(x, mood) {
  const s = FACES[mood][0];
  if (s === "angry" || s === "sad") {
    const tilt = (s === "angry") === (x < 50) ? 4 : -4;
    return `<path d="M${x-7} ${50-tilt} L${x+7} ${50+tilt}" stroke="#3a1d00" stroke-width="3"/><circle cx="${x}" cy="58" r="4" fill="#3a1d00"/>`;
  }
  return `<text x="${x}" y="61" font-size="${s==="●"?13:17}" text-anchor="middle" fill="${s==="♥"?"#e0245e":"#3a1d00"}">${s}</text>`;
}
function face(mood) {
  return `<svg viewBox="0 0 100 150" width="100%" height="100%" aria-label="வேல் நண்பன் ${mood}"><defs><radialGradient id="vg" cx="38%" cy="40%" r="70%"><stop offset="0" stop-color="#ffe27a"/><stop offset=".6" stop-color="#f5b81f"/><stop offset="1" stop-color="#b87400"/></radialGradient></defs>
  <g transform="rotate(32 70 70)"><path d="M84 66 Q104 20 86 6 Q66 24 84 66" fill="#0f9d6a"/><circle cx="85" cy="28" r="9" fill="#1c6dd0"/><circle cx="85" cy="28" r="4" fill="#0b1f4d"/></g>
  <rect x="46" y="96" width="8" height="52" rx="4" fill="#d99a12"/><rect x="36" y="100" width="28" height="7" rx="3" fill="#b3261e"/>
  <path d="M50 2 C66 26 90 44 86 68 C83 92 66 100 50 100 C34 100 17 92 14 68 C10 44 34 26 50 2Z" fill="url(#vg)" stroke="#8a5a00" stroke-width="1.5"/><ellipse cx="34" cy="50" rx="8" ry="17" fill="#fff" opacity=".28" transform="rotate(28 34 50)"/>
  <g stroke="#fff" stroke-width="1.6"><path d="M40 29H60M38 34H62M40 39H60"/></g><circle cx="50" cy="34" r="3" fill="#b3261e"/>
  ${eye(37,mood)}${eye(63,mood)}<path class="mouth" d="${FACES[mood][1]}" fill="none" stroke="#3a1d00" stroke-width="3" stroke-linecap="round"/>
  <circle cx="27" cy="69" r="5" fill="#ff8a65" opacity=".6"/><circle cx="73" cy="69" r="5" fill="#ff8a65" opacity=".6"/></svg>`;
}
let hasPhoto = false, lastMsg = -1, player = null;
const photo = new Image(); photo.onload = () => { hasPhoto = true; lastMsg = -1; }; photo.src = "/assets/murugan.png";
let prefs = {volume: 90, mute: false};
const loud = () => prefs.mute ? 0 : prefs.volume / 100;
function talking(on) { $("buddy").classList.toggle("talk", on); post("/api/prefs", {talking: on}).catch(() => {}); }
function fallbackVoice(text) {
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = /[\u0b80-\u0bff]/.test(text) ? "ta-IN" : "en-IN"; u.volume = loud();
  u.onstart = () => talking(true); u.onend = () => talking(false);
  speechSynthesis.speak(u);
}
function play(msg) {
  if (player) player.pause();
  if (!msg.audio) return fallbackVoice(msg.text);
  player = new Audio(msg.audio); player.volume = loud();
  player.onpause = () => talking(false);
  player.onplay = () => talking(true); player.onended = () => talking(false);
  player.play().catch(() => fallbackVoice(msg.text));
}
// துறுதுறு pet: சும்மா இருக்காமல் ஏதாவது செய்யும்
document.head.insertAdjacentHTML("beforeend", `<style>
#buddy>svg,#buddy>img{transform-origin:50% 90%;cursor:pointer}
.jump>*:first-child{animation:jump .7s 2}.spin>*:first-child{animation:spin .9s}.dance>*:first-child{animation:dance .5s 4}
.shake>*:first-child{animation:shake .12s 10}.droop>*:first-child{animation:droop 2s}.peek>*:first-child{animation:peek 1.6s}
@keyframes jump{40%{transform:translateY(-22px) scale(.95,1.08)}80%{transform:scale(1.1,.9)}}
@keyframes spin{to{transform:rotateY(360deg)}}@keyframes dance{25%{transform:rotate(-14deg)}75%{transform:rotate(14deg)}}
@keyframes shake{50%{transform:translateX(7px)}}@keyframes droop{50%{transform:scale(1.05,.86) rotate(-6deg)}}
@keyframes peek{30%{transform:translateX(-24px) rotate(-10deg)}70%{transform:translateX(24px) rotate(10deg)}}</style>`);
const MOVES = { love:["dance","jump","peek"], happy:["jump","spin","dance"], alert:["jump","shake"], angry:["shake"],
  calm:["peek","jump","spin","dance"], sad:["droop"], sleep:["droop"] };
let mood = "love";
function act(name) {
  const el = $("buddy");
  el.classList.remove("jump","spin","dance","shake","droop","peek"); void el.offsetWidth;
  el.classList.add(name || MOVES[mood][Math.floor(Math.random() * MOVES[mood].length)]);
}
(function idle() { act(); setTimeout(idle, 2500 + Math.random() * 3000); })();
setInterval(() => {   // கண் சிமிட்டல்
  const eyes = document.querySelectorAll("#buddy svg text, #buddy svg circle[cy='58']");
  eyes.forEach(e => e.style.opacity = 0); setTimeout(() => eyes.forEach(e => e.style.opacity = 1), 140);
}, 3700);
document.addEventListener("click", e => { if (!e.target.closest("#buddy")) return;
  if (player) player.pause();            // pet-ஐ தொட்டால் பேச்சு நிற்கும்
  window.speechSynthesis?.cancel(); talking(false); act("jump"); });
function ear(mode) {      // கேட்கிறது / யோசிக்கிறது indicator
  let el = $("ear");
  if (!el) {
    document.head.insertAdjacentHTML("beforeend", "<style>#ear{font-weight:700;text-align:center;border-radius:20px;padding:4px;color:#111;animation:pulse .8s infinite alternate}#ear[hidden]{display:none}@keyframes pulse{to{opacity:.5}}</style>");
    $("buddy").insertAdjacentHTML("beforebegin", '<div id="ear" hidden></div>');
    el = $("ear");
  }
  el.hidden = !mode;
  el.textContent = mode === "listen" ? "🎙 கேட்கிறேன்..." : "🤔 யோசிக்கிறேன்...";
  el.style.background = mode === "listen" ? "#22d37f" : "#f5b81f";
}
function buddy(state, role) {
  ear(state.ear);
  const m = state.msg;
  if (m.id === lastMsg) return;
  lastMsg = m.id;
  mood = m.mood; act();
  $("buddy").innerHTML = hasPhoto ? `<img src="/assets/murugan.png" alt="முருகன்"><span>${EMOJI[m.mood]}</span>` : face(m.mood);
  $("say").textContent = m.text;
  if (state.front === role) play(m);
}
const post = (url, body) => fetch(url, {method:"POST", headers:{"X-Token":TOKEN}, body:JSON.stringify(body)});
function poll(draw) {
  const run = async () => {
    try { const s = await (await fetch("/api/state")).json(); prefs = s; if (player) player.volume = loud(); draw(s); } catch (e) { console.error(e); }
    setTimeout(run, 500);
  };
  run();
}
