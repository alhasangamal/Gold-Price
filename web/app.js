/* لحظة بلحظة — واجهة الموقع (Vanilla JS، بدون مكتبات) */
(() => {
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;
const KARATS = ["24", "21", "18"];
const S = { karat: "21", live: null, today: null, hist: {}, chartK: "21", chartR: "day",
            calcMode: "buy", calcK: "21", signal: null, fc: null };

/* ---------- تنسيق ---------- */
const DAYS = ["الأحد","الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت"];
const MONTHS = ["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"];
const cairoFmt = new Intl.DateTimeFormat("en-GB", { timeZone: "Africa/Cairo", hour12: false,
  year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", weekday: "short" });
const WD = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };
function cairo(ms) {
  const p = Object.fromEntries(cairoFmt.formatToParts(new Date(ms)).map(x => [x.type, x.value]));
  return { y: +p.year, mo: +p.month, d: +p.day, h: +p.hour % 24, mi: +p.minute, wd: WD[p.weekday] };
}
const ampm = h => (h < 12 ? "ص" : "م");
const t12 = ms => { const c = cairo(ms); return `${c.h % 12 || 12}:${String(c.mi).padStart(2, "0")} ${ampm(c.h)}`; };
const h12 = ms => { const c = cairo(ms); return `${c.h % 12 || 12} ${ampm(c.h)}`; };
const dateAr = ms => { const c = cairo(ms); return `${DAYS[c.wd]} ${c.d} ${MONTHS[c.mo - 1]} ${c.y}`; };
const shortDate = ms => { const c = cairo(ms); return `${c.d} ${MONTHS[c.mo - 1].slice(0, 3)}`; };
const nf = (v, d = 2) => v == null ? "—" : Number(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const sgn = (v, d = 2) => v == null ? "—" : `<bdi dir="ltr">${(v > 0 ? "+" : v < 0 ? "−" : "") + nf(Math.abs(v), d)}</bdi>`;
const pct = (v, d = 2) => v == null ? "—" : `<bdi dir="ltr">${(v > 0 ? "+" : v < 0 ? "−" : "") + nf(Math.abs(v), d)}%</bdi>`;
const sgnTxt = (v, d = 2) => v == null ? "—" : "⁦" + (v > 0 ? "+" : v < 0 ? "−" : "") + nf(Math.abs(v), d) + "⁩";
const sign = v => v > 0 ? "+" : v < 0 ? "−" : "";
/* شارة التغير: «▼ −23.23 ج (−0.42%) من أول اليوم» — القوسين جوه نفس العزل عشان مايتلخبطوش في RTL */
const chgHTML = (v, p, label = "") => v == null ? "—" :
  `${arrow(v)} <bdi dir="ltr">${sign(v)}${nf(Math.abs(v))}</bdi><span class="cur">ج</span>` +
  (p == null ? "" : ` <small><bdi dir="ltr">(${sign(p)}${nf(Math.abs(p))}%)</bdi>${label ? " " + label : ""}</small>`);
const dirCls = v => v > 0.0001 ? "up" : v < -0.0001 ? "down" : "";
const ago = ms => { const m = Math.round(ms / 60e3); if (m < 60) return `${m} دقيقة`;
  const h = Math.round(m / 60); return h === 1 ? "ساعة" : h === 2 ? "ساعتين" : h < 11 ? `${h} ساعات` : h < 24 ? `${h} ساعة` : `${Math.round(h / 24)} يوم`; };
const STALE_MS = 10 * 60e3;
const arrow = v => v > 0.0001 ? "▲" : v < -0.0001 ? "▼" : "■";
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

/* ---------- الوضع النهاري / الليلي ---------- */
function setTheme(t, save = true) {
  document.documentElement.setAttribute("data-theme", t === "light" ? "light" : "dark");
  const mc = $("#themeColor"); if (mc) mc.content = t === "light" ? "#F6F1E7" : "#070B14";
  if (save) { try { localStorage.setItem("theme", t); } catch { } }
  if (typeof renderChart === "function" && chartPts.length) renderChart(false);
}
function initTheme() {
  const btn = $("#themeBtn"); if (!btn) return;
  btn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
    setTheme(next);
    btn.animate([{ transform: "rotate(0) scale(1)" }, { transform: "rotate(180deg) scale(1.15)" }, { transform: "rotate(360deg) scale(1)" }],
      { duration: 500, easing: "cubic-bezier(.2,.8,.2,1)" });
  });
  // لو المستخدم مختارش بنفسه، نتبع تغيير إعداد الجهاز
  matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", e => {
    try { if (!localStorage.getItem("theme")) setTheme(e.matches ? "light" : "dark", false); } catch { }
  });
}

/* ---------- سهم الرجوع لأعلى ---------- */
function initToTop() {
  const btn = $("#toTop"), ring = $("#toTopRing"); if (!btn) return;
  const onScroll = () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    const p = max > 0 ? clamp(scrollY / max, 0, 1) : 0;
    btn.classList.toggle("show", scrollY > innerHeight * .6);
    if (ring) ring.style.strokeDashoffset = 151 * (1 - p);
  };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
  btn.addEventListener("click", () => {
    const y0 = scrollY;
    scrollTo({ top: 0, behavior: RM ? "auto" : "smooth" });
    // احتياطي: لو المتصفح مكملش الحركة الناعمة لأي سبب، نطلع فورًا
    setTimeout(() => { if (scrollY >= y0 - 10 && scrollY > 0) scrollTo({ top: 0, behavior: "auto" }); }, 1000);
  });
}

async function api(path) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 20000);
  try { const r = await fetch(path, { signal: ctl.signal, cache: "no-store" }); if (!r.ok) throw new Error(r.status); return await r.json(); }
  finally { clearTimeout(t); }
}

/* ---------- عدّاد الأرقام المتدحرج ---------- */
function odo(el, text) {
  const chars = [...text];
  const sig = chars.map(c => /\d/.test(c) ? "d" : c).join("");
  if (el.dataset.sig !== sig) {
    el.dataset.sig = sig;
    el.innerHTML = chars.map(c => /\d/.test(c)
      ? `<span class="d" aria-hidden="true"><span>${[...Array(10).keys()].map(n => `<i>${n}</i>`).join("")}</span></span>`
      : `<span class="s" aria-hidden="true">${c}</span>`).join("");
  }
  el.setAttribute("role", "text"); el.setAttribute("aria-label", text);
  const cols = $$(".d > span", el); let i = 0;
  setTimeout(() => chars.forEach(c => { if (/\d/.test(c)) cols[i++].style.transform = `translateY(-${+c}em)`; }), 20);
}
function flash(el, v) {
  if (!v) return; el.classList.remove("flash-up", "flash-down"); void el.offsetWidth;
  el.classList.add(v > 0 ? "flash-up" : "flash-down");
  if (v > 0 && typeof act === "function") act("cheer", 950); // السعر طلع وإنت فاتح الصفحة → بينط فرحان
}

/* ---------- الذهب السائل (WebGL) ---------- */
function molten() {
  const cv = $("#molten"), coin = $("#coin");
  const gl = cv.getContext("webgl", { antialias: false, premultipliedAlpha: false });
  if (!gl) { cv.style.background = "radial-gradient(circle at 40% 35%,#FFF1C2,#F4C258 45%,#9A5F12)"; return; }
  const vs = "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
  const fs = `precision highp float;uniform vec2 r;uniform float t;uniform vec2 m;
  /* سطح معدن سائل من موجات جيبية ناعمة (بدون noise = بدون تشققات) */
  float H(vec2 p){vec2 q=p;float v=0.,a=1.;mat2 R=mat2(.8,.6,-.6,.8);
    for(int i=0;i<5;i++){float fi=float(i);
      q+=.38*vec2(sin(q.y*1.6+t*.45+fi),cos(q.x*1.4-t*.35+fi*1.3));
      v+=a*sin(q.x*1.2+q.y*.8+fi*2.1);a*=.55;q=R*q*1.42;}
    return v*.35+.5;}
  void main(){
    vec2 uv=gl_FragCoord.xy/r; vec2 c=uv-.5; float d=length(c);
    if(d>.5){gl_FragColor=vec4(0.);return;}
    vec2 p=uv*3.2; float e=.004;
    float h=H(p), hx=H(p+vec2(e,0.)), hy=H(p+vec2(0.,e));
    vec3 N=normalize(vec3((h-hx)/e*.05,(h-hy)/e*.05,1.));
    float z=sqrt(max(0.,.25-d*d))*2.; N=normalize(N+vec3(c*2.2,0.)*(1.-z*.85));
    vec3 L=normalize(vec3(m-uv,.6)); vec3 Hh=normalize(L+vec3(0.,0.,1.));
    float diff=max(dot(N,L),0.), nh=max(dot(N,Hh),0.);
    float spec=pow(nh,90.), sheen=pow(nh,10.);
    vec3 deep=vec3(.42,.24,.05), mid=vec3(.93,.66,.22), hi=vec3(1.,.93,.70);
    vec3 col=mix(deep,mid,smoothstep(.2,.8,h));
    col=col*(.45+.75*diff)+hi*(spec*1.4+sheen*.22);
    col*=mix(.62,1.,smoothstep(.5,.36,d));
    gl_FragColor=vec4(col,1.);}`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(pr);
  if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { cv.style.background = "radial-gradient(circle at 40% 35%,#FFF1C2,#F4C258 45%,#9A5F12)"; return; }
  gl.useProgram(pr);
  const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,1,1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const uR = gl.getUniformLocation(pr, "r"), uT = gl.getUniformLocation(pr, "t"), uM = gl.getUniformLocation(pr, "m");
  let mouse = null, cur = [.3, .7], visible = true, t0 = performance.now();
  const size = () => { const dpr = Math.min(devicePixelRatio || 1, 1.5); const w = cv.clientWidth * dpr | 0;
    cv.width = cv.height = Math.max(w, 64); gl.viewport(0, 0, cv.width, cv.height); };
  size(); addEventListener("resize", size);
  const stage = $("#stage") || coin;
  stage.addEventListener("pointermove", e => { const r = cv.getBoundingClientRect();
    mouse = [(e.clientX - r.left) / r.width, 1 - (e.clientY - r.top) / r.height];
    if (!RM) coin.style.transform = `translateX(-50%) rotateY(${clamp(mouse[0] - .5, -.6, .6) * 14}deg) rotateX(${clamp(mouse[1] - .5, -.6, .6) * 14}deg)`; });
  stage.addEventListener("pointerleave", () => { mouse = null; coin.style.transform = ""; });
  new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(cv);
  const frame = now => {
    const t = (now - t0) / 1000;
    const target = mouse || [.5 + .32 * Math.cos(t * .35), .55 + .28 * Math.sin(t * .5)];
    cur = [cur[0] + (target[0] - cur[0]) * .08, cur[1] + (target[1] - cur[1]) * .08];
    if (visible && !document.hidden) {
      gl.uniform2f(uR, cv.width, cv.height); gl.uniform1f(uT, RM ? 3 : t); gl.uniform2f(uM, cur[0], cur[1]);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    if (!RM) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

/* ---------- البداية ---------- */
function renderHero(prevBuy) {
  const L = S.live; if (!L) return;
  const k = L.karats[S.karat];
  odo($("#heroPrice"), nf(k.buy));
  if (prevBuy != null) flash($("#heroPrice"), k.buy - prevBuy);
  const cd = $("#chipDay"); cd.className = "chip " + dirCls(k.chg_day);
  cd.innerHTML = chgHTML(k.chg_day, k.chg_day_pct, "من أول اليوم");
  const cy = $("#chipYday");
  if (k.chg_yday != null) { cy.hidden = false; cy.className = "chip " + dirCls(k.chg_yday);
    cy.innerHTML = chgHTML(k.chg_yday, k.chg_yday_pct, "عن امبارح"); }
  else cy.hidden = true;
  $("#heroBuy").textContent = nf(k.buy) + " ج";
  $("#heroSell").textContent = nf(k.sell) + " ج";
  const ts = Date.parse(L.ts), age = Date.now() - ts, stale = age > STALE_MS;
  // صراحة مع الزائر: لو السعر قديم (الجهاز كان نايم أو النت فاصل) نقولها بوضوح
  $("#updatedLine").classList.toggle("stale", stale);
  $("#updatedLine").innerHTML = stale
    ? `⚠️ آخر تحديث من ${ago(age)} (الساعة <b>${t12(ts)}</b>) — بنحاول نجيب السعر الجديد`
    : `آخر تحديث <b>${t12(ts)}</b> • بيتحدث كل دقيقة`;
  $("#heroDate").textContent = dateAr(ts);
  $("#coinK").textContent = S.karat;
  renderPulse();
}
function renderPulse() {
  const pts = S.today?.points?.[S.karat]; const path = $("#heroPulse path");
  if (!pts || pts.length < 2) { path.setAttribute("d", ""); return; }
  const vs = pts.map(p => p[1]), mn = Math.min(...vs), mx = Math.max(...vs), sp = mx - mn || 1;
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0], ts = t1 - t0 || 1;
  const d = splitGaps(pts, 6e5).map(s => smoothPath(s.map(p => [(p[0] - t0) / ts * 600, 52 - (p[1] - mn) / sp * 44]))).join("");
  path.setAttribute("d", d);
  $("#pulseRange").textContent = `من ${t12(t0)} لـ ${t12(t1)}`;
  const len = path.getTotalLength(); path.style.setProperty("--len", len);
  path.style.animation = "none"; void path.getBoundingClientRect(); path.style.animation = "";
}

/* ---------- منحنى ناعم أمين على الداتا (Monotone cubic — Fritsch–Carlson) ----------
   بيدّي خط ناعم من غير ما يخترع قمم أو قيعان مش موجودة في الأسعار الحقيقية */
function smoothPath(xy) {
  const n = xy.length; if (!n) return ""; const f = v => v.toFixed(1);
  if (n < 3) return xy.map((p, i) => `${i ? "L" : "M"}${f(p[0])} ${f(p[1])}`).join("");
  const dx = [], m = [], t = new Array(n);
  for (let i = 0; i < n - 1; i++) { dx[i] = xy[i + 1][0] - xy[i][0] || 1e-6; m[i] = (xy[i + 1][1] - xy[i][1]) / dx[i]; }
  t[0] = m[0]; t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (m[i] === 0) { t[i] = t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i], s = a * a + b * b;
    if (s > 9) { const k = 3 / Math.sqrt(s); t[i] = k * a * m[i]; t[i + 1] = k * b * m[i]; }
  }
  let d = `M${f(xy[0][0])} ${f(xy[0][1])}`;
  for (let i = 0; i < n - 1; i++) { const h = dx[i] / 3;
    d += `C${f(xy[i][0] + h)} ${f(xy[i][1] + t[i] * h)} ${f(xy[i + 1][0] - h)} ${f(xy[i + 1][1] - t[i + 1] * h)} ${f(xy[i + 1][0])} ${f(xy[i + 1][1])}`; }
  return d;
}
/* تقسيم النقط عند الفجوات (الجهاز كان مقفول) — كل جزء بيترسم لوحده */
function splitGaps(pts, gapMs) {
  const segs = [[]];
  pts.forEach((p, i) => { if (i && p[0] - pts[i - 1][0] > gapMs) segs.push([]); segs[segs.length - 1].push(p); });
  return segs.filter(s => s.length);
}

/* ---------- كروت العيارات ---------- */
function sparkPath(pts, w, h, pad = 4) {
  if (!pts || pts.length < 2) return { line: "", area: "" };
  const vs = pts.map(p => p[1]), mn = Math.min(...vs), mx = Math.max(...vs), sp = mx - mn || 1;
  const t0 = pts[0][0], ts = (pts[pts.length - 1][0] - t0) || 1;
  const X = p => (p[0] - t0) / ts * w, Y = p => h - pad - (p[1] - mn) / sp * (h - pad * 2);
  const segs = splitGaps(pts, 6e5).map(s => s.map(p => [X(p), Y(p)]));
  const line = segs.map(smoothPath).join("");
  const last = segs[segs.length - 1];
  return { line, area: segs.map(s => `${smoothPath(s)}L${s[s.length - 1][0].toFixed(1)} ${h}L${s[0][0].toFixed(1)} ${h}Z`).join(""),
           end: last[last.length - 1] };
}
function renderCards() {
  const L = S.live; if (!L) return;
  const box = $("#cards");
  if (!box.children.length) {
    box.innerHTML = KARATS.map(k => `
      <article class="panel kcard reveal" data-k="${k}">
        <header><span class="kbadge"><span class="ingot"></span><span>عيار<b>${k}</b></span></span><span class="chip" data-f="chg"></span></header>
        <div class="klabel">🛒 سعر الشراء</div>
        <div class="kprice"><span data-f="buy">—</span><small>ج / جرام</small></div>
        <div class="krow"><span>💰 سعر البيع</span><b data-f="sell">—</b></div>
        <svg class="kspark" viewBox="0 0 300 64" preserveAspectRatio="none">
          <defs><linearGradient id="kg${k}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--g2)" stop-opacity=".35"/><stop offset="1" style="stop-color:var(--g2)" stop-opacity="0"/></linearGradient></defs>
          <path data-f="area" fill="url(#kg${k})"/><path data-f="line" fill="none" style="stroke:var(--g2)" stroke-width="2" vector-effect="non-scaling-stroke"/>
        </svg>
        <div class="krange" dir="ltr"><span data-f="pos"></span></div>
        <div class="krange-l" dir="ltr"><span>أدنى <b data-f="low"></b></span><span>أعلى <b data-f="high"></b></span></div>
      </article>`).join("");
    $$(".kcard", box).forEach(c => { reveal(c); tilt(c); spotlight(c); });
  }
  KARATS.forEach(k => {
    const c = box.querySelector(`[data-k="${k}"]`), d = L.karats[k], f = n => c.querySelector(`[data-f="${n}"]`);
    f("buy").textContent = nf(d.buy); f("sell").textContent = nf(d.sell);
    f("low").textContent = nf(d.low); f("high").textContent = nf(d.high);
    // التغير بالجنيه (بيختلف من عيار للتاني) بدل النسبة اللي بتبقى واحدة للكل
    const ch = f("chg"); ch.className = "chip " + dirCls(d.chg_day); ch.innerHTML = chgHTML(d.chg_day, null);
    ch.title = `${sign(d.chg_day_pct)}${nf(Math.abs(d.chg_day_pct))}% من أول اليوم`;
    const sp = sparkPath(S.today?.points?.[k], 300, 64); f("line").setAttribute("d", sp.line); f("area").setAttribute("d", sp.area);
    const pos = d.high > d.low ? (d.buy - d.low) / (d.high - d.low) : .5;
    f("pos").style.right = `${(1 - pos) * 100}%`;
  });
  $("#miniPound").textContent = L.pound ? nf(L.pound, 0) + " ج" : "—";
  $("#miniOunce").textContent = L.ounce_usd ? "$" + nf(L.ounce_usd) : "—";
  $("#miniUsd").textContent = L.usd ? nf(L.usd) + " ج" : "—";
  $("#mini14").textContent = L.karats["14"] ? nf(L.karats["14"].buy) + " ج" : "—";
}

/* ---------- الرسم التفاعلي ---------- */
const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, parent) => { const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
function niceTicks(mn, mx, n = 5) {
  const span = mx - mn || 1, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map(s => s * mag).find(s => span / s <= n) || mag * 10;
  const out = []; for (let v = Math.ceil(mn / step) * step; v <= mx + 1e-9; v += step) out.push(v); return out;
}
let chartPts = [], chartScale = null;
function chartData() {
  if (S.chartR === "day") return S.today?.points?.[S.chartK] || [];
  return S.hist[S.chartR]?.points?.[S.chartK] || [];
}
async function loadRange() {
  if (S.chartR !== "day" && !S.hist[S.chartR]) {
    try { S.hist[S.chartR] = await api(`/api/history?days=${S.chartR}`); } catch { }
  }
  renderChart(true);
}
function renderChart(animate) {
  const svg = $("#chartSvg"), box = $("#chartBox"); svg.innerHTML = ""; svg.setAttribute("direction", "ltr");
  const W = box.clientWidth, Hh = box.clientHeight; svg.setAttribute("viewBox", `0 0 ${W} ${Hh}`);
  const pts = chartPts = chartData();
  const lbl = { day: "النهارده", 7: "آخر أسبوع", 30: "آخر شهر", 90: "آخر 3 شهور", 365: "آخر سنة" }[S.chartR];
  $("#chartLabel").textContent = `عيار ${S.chartK} • ${lbl}`;
  if (pts.length < 2) { el("text", { x: W / 2, y: Hh / 2, "text-anchor": "middle", fill: cssVar("--muted") }, svg).textContent = "لسه بنجمع بيانات…"; return; }
  const day = S.chartR === "day";
  const m = { l: 58, r: 18, t: 26, b: 34 };
  const t0 = pts[0][0], t1 = day ? Math.max(pts[pts.length - 1][0], S.today.now) : pts[pts.length - 1][0];
  const vs = pts.map(p => p[1]); let mn = Math.min(...vs), mx = Math.max(...vs);
  const pad = Math.max((mx - mn) * .18, mx * .0012); mn -= pad; mx += pad;
  const X = t => m.l + (t - t0) / (t1 - t0 || 1) * (W - m.l - m.r);
  const Y = v => m.t + (1 - (v - mn) / (mx - mn)) * (Hh - m.t - m.b);
  chartScale = { X, Y, t0, t1, m, W, Hh };

  const defs = el("defs", {}, svg);
  const lg = el("linearGradient", { id: "cg", x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
  el("stop", { offset: 0, "stop-color": cssVar("--g2"), "stop-opacity": .32 }, lg); el("stop", { offset: 1, "stop-color": cssVar("--g2"), "stop-opacity": 0 }, lg);

  const g = el("g", { class: "grid" }, svg), ax = el("g", { class: "ax" }, svg);
  niceTicks(mn, mx, 5).forEach(v => { el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, g);
    el("text", { x: m.l - 10, y: Y(v) + 4, "text-anchor": "end" }, ax).textContent = nf(v, 0); });
  // محور الوقت
  const xt = [];
  if (day) { const H = 3600e3, span = (t1 - t0) / H;
    if (span >= 3) { const every = span > 16 ? 3 : span > 8 ? 2 : 1;
      for (let t = Math.ceil(t0 / H) * H; t <= t1; t += H) if (cairo(t).h % every === 0) xt.push([t, h12(t)]); }
    else { // أول ساعات اليوم: علامات كل 15 أو 30 دقيقة بدل محور فاضي
      const step = (span > 1.5 ? 30 : 15) * 60e3;
      for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) xt.push([t, t12(t)]); } }
  else { const n = Math.min(6, pts.length); for (let i = 0; i < n; i++) { const p = pts[Math.round(i * (pts.length - 1) / (n - 1))]; xt.push([p[0], shortDate(p[0])]); } }
  xt.forEach(([t, s]) => el("text", { x: X(t), y: Hh - 10, "text-anchor": "middle" }, ax).textContent = s);

  // فجوات + المسار
  const gapMs = day ? 10 * 60e3 : 4 * 86400e3;
  const segs = splitGaps(pts, gapMs);
  segs.forEach((s, i) => { if (i) { const a = segs[i - 1][segs[i - 1].length - 1], b = s[0];
    el("path", { class: "gap", d: `M${X(a[0])} ${Y(a[1])}L${X(b[0])} ${Y(b[1])}` }, svg); } });
  const segD = s => smoothPath(s.map(p => [X(p[0]), Y(p[1])]));
  // ستارة بتكشف المساحة مع رسم الخط (من الشمال لليمين زي الزمن)
  const DUR = 1700, anim = animate && !RM;
  const clip = el("clipPath", { id: "reveal" }, defs);
  const cr = el("rect", { x: 0, y: 0, width: anim ? 0 : W, height: Hh }, clip);
  const area = el("g", { "clip-path": "url(#reveal)" }, svg);
  segs.filter(s => s.length > 1).forEach(s => el("path", {
    d: `${segD(s)}L${X(s[s.length - 1][0]).toFixed(1)} ${Hh - m.b}L${X(s[0][0]).toFixed(1)} ${Hh - m.b}Z`, fill: "url(#cg)" }, area));
  if (day) { const o = pts[0][1]; el("line", { class: "open", x1: m.l, x2: W - m.r, y1: Y(o), y2: Y(o) }, svg);
    el("text", { x: W - m.r, y: Y(o) - 6, "text-anchor": "end", fill: cssVar("--dim"), "font-size": 11 }, svg).textContent = "الافتتاح"; }
  segs.filter(s => s.length > 1).forEach(s => { const d = segD(s); el("path", { class: "glow", d, "clip-path": "url(#reveal)" }, svg);
    el("path", { class: "line", d, "clip-path": "url(#reveal)" }, svg); });
  if (anim) {
    // الستارة بتتحرك بتغيير الـ attribute نفسه كل فريم: بيشتغل في كل المتصفحات (حتى Safari)
    const t0a = performance.now(), ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
    const step = now => { const k = Math.min((now - t0a) / DUR, 1); cr.setAttribute("width", (W * ease(k)).toFixed(1));
      if (k < 1 && cr.isConnected) requestAnimationFrame(step); };
    requestAnimationFrame(step);
    // أمان: لو المتصفح وقّف الفريمات (تاب في الخلفية مثلًا) الرسم يظهر برضه
    setTimeout(() => { if (cr.isConnected) cr.setAttribute("width", W); }, DUR + 500);
  }

  // أعلى/أدنى + آخر نقطة
  const hi = pts.reduce((a, b) => b[1] > a[1] ? b : a), lo = pts.reduce((a, b) => b[1] < a[1] ? b : a);
  const hl = el("g", { class: "hl" }, svg);
  [[hi, cssVar("--up"), -12], [lo, cssVar("--down"), 20]].forEach(([p, c, dy]) => {
    el("circle", { cx: X(p[0]), cy: Y(p[1]), r: 5, fill: cssVar("--panel-solid"), stroke: c, "stroke-width": 2 }, hl);
    const xx = clamp(X(p[0]), m.l + 30, W - m.r - 30);
    const tx = el("text", { x: xx, y: Y(p[1]) + dy, "text-anchor": "middle", fill: c }, hl); tx.textContent = nf(p[1]); });
  const lp = pts[pts.length - 1];
  // نبضة السعر الحالي: دايرة بتتموّج (بتظهر بعد ما الخط يوصل لآخره)
  const live = el("g", { class: "live-dot", style: `--x:${X(lp[0])}px;--y:${Y(lp[1])}px;${anim ? `animation-delay:${DUR - 150}ms` : ""}` }, svg);
  el("circle", { class: "ripple", cx: X(lp[0]), cy: Y(lp[1]), r: 6, fill: cssVar("--g2") }, live);
  el("circle", { class: "ripple r2", cx: X(lp[0]), cy: Y(lp[1]), r: 6, fill: cssVar("--g2") }, live);
  el("circle", { cx: X(lp[0]), cy: Y(lp[1]), r: 5.5, fill: cssVar("--g2"), stroke: cssVar("--bg"), "stroke-width": 2.5 }, live);

  // crosshair
  const cross = el("line", { class: "cross", y1: m.t, y2: Hh - m.b, visibility: "hidden" }, svg);
  const dot = el("circle", { r: 6, fill: cssVar("--g1"), stroke: cssVar("--bg"), "stroke-width": 2, visibility: "hidden" }, svg);
  const tip = $("#chartTip");
  const move = e => { const r = svg.getBoundingClientRect(), x = e.clientX - r.left;
    const t = t0 + (x - m.l) / (W - m.l - m.r) * (t1 - t0);
    let lo2 = 0, hi2 = pts.length - 1; while (hi2 - lo2 > 1) { const mid = (lo2 + hi2) >> 1; if (pts[mid][0] < t) lo2 = mid; else hi2 = mid; }
    const p = Math.abs(pts[lo2][0] - t) < Math.abs(pts[hi2][0] - t) ? pts[lo2] : pts[hi2];
    const px = X(p[0]), py = Y(p[1]);
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", px); dot.setAttribute("cy", py); dot.setAttribute("visibility", "visible");
    tip.hidden = false; tip.style.left = clamp(px, 70, W - 70) + "px"; tip.style.top = py + "px";
    tip.querySelector("b").textContent = nf(p[1]) + " ج";
    tip.querySelector("small").textContent = day ? t12(p[0]) : dateAr(p[0]); };
  const leave = () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.hidden = true; };
  svg.onpointermove = move; svg.onpointerdown = move; svg.onpointerleave = leave;

  const first = pts[0][1], chg = lp[1] - first;
  $("#chartVal").textContent = nf(lp[1]) + " ج";
  const cc = $("#chartChg"); cc.className = "chip " + dirCls(chg);
  cc.innerHTML = chgHTML(chg, chg / first * 100);
}

/* ---------- الميزان ---------- */
const scale = { th: 0, v: 0, target: 0, running: false };
function placePans(th) {
  const a = th * Math.PI / 180, cx = 300, cy = 118, R = 206;
  $("#beam").setAttribute("transform", `rotate(${th} ${cx} ${cy})`);
  $("#panR").setAttribute("transform", `translate(${cx + R * Math.cos(a)} ${cy + R * Math.sin(a)})`);
  $("#panL").setAttribute("transform", `translate(${cx - R * Math.cos(a)} ${cy - R * Math.sin(a)})`);
}
function swing() {
  if (RM) { scale.th = scale.target; placePans(scale.th); return; }
  if (scale.running) return; scale.running = true; let last = performance.now();
  const step = now => { const dt = Math.min((now - last) / 1000, .033); last = now;
    const acc = -38 * (scale.th - scale.target) - 3.2 * scale.v; scale.v += acc * dt; scale.th += scale.v * dt; placePans(scale.th);
    if (Math.abs(scale.v) < .01 && Math.abs(scale.th - scale.target) < .01) { scale.running = false; return; }
    requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
function coins(g, n) {
  g.innerHTML = ""; for (let i = 0; i < n; i++) { const x = ((i % 3) - 1) * 26 + (Math.floor(i / 3) % 2) * 13, y = -6 - Math.floor(i / 3) * 9;
    el("ellipse", { cx: x, cy: y + 3, rx: 13, ry: 5, fill: "#7A4A0C" }, g);
    el("ellipse", { cx: x, cy: y, rx: 13, ry: 5, fill: "url(#gCoin)", stroke: "#9A5F12", "stroke-width": .8 }, g); }
}
function renderSignal(first) {
  const s = S.signal; if (!s || s.error) { $("#vTag").textContent = "التحليل مش متاح دلوقتي"; return; }
  const tag = $("#vTag"); tag.textContent = s.decision; tag.className = "v-tag " + (s.score >= 10 ? "buy" : s.score <= -10 ? "sell" : "");
  $("#vScore").textContent = (s.score > 0 ? "+" : "") + Math.round(s.score);
  $("#vAdvice").textContent = s.advice;
  const pos = s.factors.filter(f => f.value > 0).reduce((a, f) => a + f.value, 0);
  const neg = -s.factors.filter(f => f.value < 0).reduce((a, f) => a + f.value, 0);
  coins($("#panR .coins"), clamp(Math.round(pos / 3), 0, 9));
  coins($("#panL .coins"), clamp(Math.round(neg / 3), 0, 9));
  scale.target = clamp(s.score, -100, 100) / 100 * 16 + (s.score === 0 ? 0 : 0);
  if (first) { scale.th = -scale.target * 1.4 || 8; scale.v = 0; }
  swing();
  const mxv = Math.max(...s.factors.map(f => Math.abs(f.value)), 1);
  $("#factorList").innerHTML = s.factors.map((f, i) => `
    <li class="${i >= 4 ? "extra" : ""}"><div class="fx-top"><span>${f.label}<button class="fx-info" type="button" aria-expanded="false" aria-controls="fx${i}" aria-label="يعني إيه ${f.label}؟">؟</button></span><span dir="ltr">${f.value > 0 ? "+" : ""}${nf(f.value, 1)}</span></div>
      <div class="fx-bar"><i class="${f.value >= 0 ? "buy" : "sell"}" style="width:0" data-w="${Math.abs(f.value) / mxv * 50}"></i></div>
      <div class="fx-why">${f.text}</div>
      <div class="fx-explain" id="fx${i}">💡 ${f.explain || ""}${f.tech ? `<small>${f.tech}</small>` : ""}</div></li>`).join("");
  $$("#factorList .fx-info").forEach(b => b.addEventListener("click", () => {
    const box = $("#" + b.getAttribute("aria-controls")), open = !box.classList.contains("open");
    box.classList.toggle("open", open); b.setAttribute("aria-expanded", open); }));
  // أهم 4 عوامل بس في الأول عشان العين متتعبش، والباقي بزرار
  const more = $("#factorMore"), list = $("#factorList"), extra = s.factors.length - 4;
  if (more && extra > 0) {
    more.hidden = false;
    const label = () => list.classList.contains("all") ? "اخفي العوامل الإضافية" : `اعرض باقي العوامل (${extra})`;
    more.textContent = label();
    more.onclick = () => { list.classList.toggle("all"); more.setAttribute("aria-expanded", list.classList.contains("all")); more.textContent = label(); };
  }
  requestAnimationFrame(() => setTimeout(() => $$("#factorList i").forEach(i => i.style.width = i.dataset.w + "%"), 60));
  $("#spreadNote").textContent = `💡 فرق البيع والشراء ≈ ${nf(s.spread_pct)}% — أي صفقة لازم تكسب أكتر من كده. • اتحسب الساعة ${s.made_label}`;
}

/* ---------- بكرة ---------- */
function renderForecast() {
  const f = S.fc; if (!f || f.error) { $("#fcGrid").innerHTML = `<p class="fine">التوقع مش متاح دلوقتي.</p>`; return; }
  $("#fcSub").textContent = `توقع الذكاء الاصطناعي ليوم ${f.target_label}`;
  $("#fcGrid").innerHTML = KARATS.map(k => { const r = f.karats[k], d = r.pred - r.base, dp = d / r.base * 100;
    const lo = Math.min(r.lower, r.base), hi = Math.max(r.upper, r.base), sp = hi - lo || 1, P = v => (v - lo) / sp * 100;
    // جملة بسيطة للزائر بدل رقم لوحده
    const size = Math.abs(dp) < .15 ? "تقريبًا ثابت" : Math.abs(dp) < .6 ? (d > 0 ? "زيادة بسيطة" : "نزول بسيط") : (d > 0 ? "زيادة ملحوظة" : "نزول ملحوظ");
    const cls = Math.abs(dp) < .15 ? "flat" : d > 0 ? "up" : "down";
    return `<article class="panel fc reveal">
      <h3><span>عيار ${k}</span> <span class="chip ${dirCls(d)}">${chgHTML(d, null)}</span></h3>
      <div class="pred"><bdi dir="ltr">${nf(r.pred, 0)}</bdi><small>جنيه</small></div>
      <p class="fc-say">متوقع: <b class="${cls}">${size}</b> عن النهارده (${nf(r.base, 0)} ج)</p>
      <div class="therm" dir="ltr">
        <div class="track"></div><div class="band" style="left:${P(r.lower)}%;right:${100 - P(r.upper)}%"></div>
        <div class="mk t" style="left:${P(r.base)}%">النهارده</div>
        <div class="mk p" data-l="${P(r.pred)}" style="left:${P(r.base)}%">بكرة</div>
      </div>
      <div class="therm-l" dir="ltr"><span>${nf(r.lower, 0)}</span><span>النطاق المرجّح</span><span>${nf(r.upper, 0)}</span></div>
    </article>`; }).join("");
  $$("#fcGrid .reveal").forEach(reveal);
  setTimeout(() => $$("#fcGrid .mk.p").forEach(m => m.style.left = m.dataset.l + "%"), 400);
  $("#fcNote").textContent = `اتجاه توقع بكرة كان صح في ${Math.round(f.dir_acc * 100)}% من الأيام في اختبار على آخر سنة. النطاق المرجّح بيحتوي السعر الفعلي في حوالي 80% من الأيام.`;
}

/* ---------- الشخصية (محور الموقع) ---------- */
const M = { svg: null, tips: [], tipI: 0, timer: null };
async function loadMascot() {
  try {
    const host = $("#mascot");
    const txt = await (await fetch(host.dataset.src || "/brand/mascot.svg", { cache: "force-cache" })).text();
    host.innerHTML = txt; M.svg = host.querySelector("svg");
    M.svg.removeAttribute("width"); M.svg.removeAttribute("height"); M.svg.setAttribute("aria-hidden", "true");
    setMood(); followEyes();
    // أول ما الصفحة تفتح: بيسلّم على الزائر
    setTimeout(() => act("wave", 1900), 700);
    let n = 0;
    host.addEventListener("click", () => { act(n++ % 2 ? "cheer" : "wave", n % 2 ? 1900 : 950); nextTip(); });
  } catch { }
}
/* حركة مؤقتة: wave (تلويح) / point (يشاور) / talk (بيتكلم) / cheer (نطة فرحة) */
function act(name, ms) {
  if (!M.svg || RM) return;
  const cls = "act-" + name; M.svg.classList.remove(cls); void M.svg.getBoundingClientRect(); M.svg.classList.add(cls);
  clearTimeout(M["t_" + name]); M["t_" + name] = setTimeout(() => M.svg.classList.remove(cls), ms);
}
function mood() {
  const k = S.live?.karats?.[S.karat]; if (!k) return "calm";
  if (Date.now() - Date.parse(S.live.ts) > STALE_MS) return "sleep"; // الأسعار متوقفة → نايم
  return k.chg_day_pct > .15 ? "happy" : k.chg_day_pct < -.15 ? "worried" : "calm";
}
function setMood() { if (M.svg) M.svg.setAttribute("data-mood", mood()); }
function followEyes() {
  if (RM || !M.svg) return; const pupils = M.svg.querySelector(".mz-pupils"); if (!pupils) return;
  addEventListener("pointermove", e => { const r = M.svg.getBoundingClientRect();
    const cx = r.left + r.width * .5, cy = r.top + r.height * .36;
    const dx = e.clientX - cx, dy = e.clientY - cy, d = Math.hypot(dx, dy) || 1, k = Math.min(d / 300, 1) * 7;
    pupils.style.transform = `translate(${dx / d * k}px, ${dy / d * k}px)`; }, { passive: true });
}
function buildTips() {
  const L = S.live, k = L?.karats?.[S.karat]; if (!k) return;
  const ch = k.chg_day, abs = nf(Math.abs(ch), 0), age = Date.now() - Date.parse(L.ts);
  if (age > STALE_MS) { // الشخصية نفسها بتقول للزائر إن السعر مش لحظي دلوقتي
    M.tips = [`الأسعار متوقفة مؤقتًا ⏸️ آخر سعر وصلني من ${ago(age)}: عيار ${S.karat} بـ ${nf(k.buy, 0)} جنيه`,
              "أول ما الاتصال يرجع هتلاقي السعر بيتحدث لوحده كل دقيقة 🔄"];
    return;
  }
  const first = ch > .5 ? `الدهب طالع النهارده! عيار ${S.karat} زاد ${abs} جنيه من الصبح 🎉`
    : ch < -.5 ? `الدهب نازل ${abs} جنيه من الصبح… 😅 عيار ${S.karat} بقى ${nf(k.buy, 0)}`
    : `السوق هادي النهارده ☕ عيار ${S.karat} ثابت تقريبًا على ${nf(k.buy, 0)} جنيه`;
  const tips = [first, `جرام عيار ${S.karat} دلوقتي بـ ${nf(k.buy, 0)} جنيه، ولو هتبيع هتاخد ${nf(k.sell, 0)} 💰`];
  if (S.signal && !S.signal.error) tips.push(`رأيي النهارده: «${S.signal.decision}» — بص على ميزان السوق تحت 👇`);
  if (S.fc && !S.fc.error) { const p = S.fc.karats[S.karat]; if (p) tips.push(`متوقع بكرة عيار ${S.karat} يبقى حوالي ${nf(p.pred, 0)} جنيه 🔮`); }
  if (L.pound) tips.push(`الجنيه الدهب النهارده بـ ${nf(L.pound, 0)} جنيه 🪙`);
  tips.push("عايز الأسعار توصلك كل ساعة؟ اشترك في البوت بتاعي على تيليجرام 📲");
  M.tips = tips;
}
function say(text) {
  const b = $("#bubble"), d = S.live?.karats?.[S.karat]?.chg_day || 0;
  b.className = "bubble " + (d > .5 ? "up" : d < -.5 ? "down" : "");
  b.style.animation = "none"; void b.offsetWidth; b.style.animation = "";
  $("#bubbleText").textContent = text;
  // بيحرّك بقه مع كل جملة، وبيشاور لو بيقولك تبص تحت
  if (mood() !== "sleep") act("talk", 1500);
  if (/👇|تحت/.test(text)) act("point", 2300);
}
function nextTip() { if (!M.tips.length) return; say(M.tips[M.tipI++ % M.tips.length]);
  clearInterval(M.timer); M.timer = setInterval(nextTip, 9000); }
function refreshMascot() { setMood(); buildTips(); if (!M.timer) { M.tipI = 0; nextTip(); } }

/* ---------- الحاسبة ---------- */
function renderCalc() {
  const L = S.live; if (!L) return;
  const g = Math.max(0, parseFloat($("#gramsInput").value) || 0), k = L.karats[S.calcK];
  const price = S.calcMode === "buy" ? k.buy : k.sell;
  $("#calcLabel").textContent = S.calcMode === "buy" ? `هتدفع تقريبًا (${nf(price)} ج للجرام)` : `هتقبض تقريبًا (${nf(price)} ج للجرام)`;
  odo($("#calcTotal"), nf(g * price, 0));
}

/* ---------- تأثيرات ---------- */
const pending = new Set();
function checkReveal() {
  const lim = innerHeight * .92;
  for (const n of pending) { const r = n.getBoundingClientRect();
    if (r.top < lim && r.bottom > 0) { n.classList.add("in"); pending.delete(n);
      if (n.classList.contains("scale-panel") && S.signal) { scale.th = -scale.target * 1.6 || 10; swing(); }
      if (n.classList.contains("chart-panel")) { S.chartSeen = true; if (chartPts.length || chartData().length) renderChart(true); } } }
}
const reveal = n => { pending.add(n); setTimeout(checkReveal, 30); };
addEventListener("scroll", checkReveal, { passive: true });
setTimeout(() => { for (const n of pending) n.classList.add("in"); pending.clear(); }, 15000); // احتياطي
addEventListener("resize", checkReveal);
function spotlight(n) { n.addEventListener("pointermove", e => { const r = n.getBoundingClientRect();
  n.style.setProperty("--mx", `${e.clientX - r.left}px`); n.style.setProperty("--my", `${e.clientY - r.top}px`); }); }
function tilt(n) { if (RM || matchMedia("(hover:none)").matches) return;
  n.addEventListener("pointermove", e => { const r = n.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    n.style.transform = `perspective(900px) rotateY(${x * 7}deg) rotateX(${-y * 7}deg) translateY(-3px)`; });
  n.addEventListener("pointerleave", () => n.style.transform = ""); }
function segment(sel, attr, cb) { $$(`${sel} button`).forEach(b => b.addEventListener("click", () => {
  $$(`${sel} button`).forEach(x => x.classList.toggle("on", x === b)); cb(b.dataset[attr]); })); }

/* ---------- تحميل البيانات ---------- */
function setLiveState(stale, ts) {
  const pill = $("#livePill"); pill.classList.toggle("stale", stale);
  $("#liveTxt").textContent = stale ? "متوقف" : "مباشر";
  pill.title = stale && ts ? `آخر تحديث الساعة ${t12(ts)}` : "الأسعار بتتحدث كل دقيقة";
}
function applyLive(live, prev) {
  if (!live || live.error) { setLiveState(true); return; }
  S.live = live; const ts = Date.parse(live.ts);
  setLiveState(Date.now() - ts > STALE_MS, ts);
  renderHero(prev); renderCards(); renderCalc(); refreshMascot();
}
async function loadLive() {
  try { const prev = S.live?.karats?.[S.karat]?.buy; applyLive(await api("/api/live"), prev); }
  catch { setLiveState(true, S.live && Date.parse(S.live.ts)); }
}

/* ---------- العيار المختار واحد في كل الموقع (ومحفوظ للزيارة الجاية) ---------- */
function setKarat(k, from) {
  if (!KARATS.includes(k)) return;
  const changed = S.karat !== k;
  S.karat = S.chartK = S.calcK = k;
  try { localStorage.setItem("karat", k); } catch { }
  $$(".karat-tabs button").forEach(x => x.setAttribute("aria-selected", x.dataset.k === k));
  $$("#chartKarat button, #calcKarat button").forEach(x => x.classList.toggle("on", x.dataset.k === k));
  if (from === "hero" && changed) { const c = $("#coin"); c.classList.remove("flip"); void c.offsetWidth; c.classList.add("flip"); }
  setTimeout(() => { $("#coinK").textContent = k; }, from === "hero" ? 420 : 0);
  if (!S.live) return;
  renderHero(); renderCalc(); renderPulse(); if (chartPts.length || from === "chart") renderChart(from === "chart");
  setMood(); buildTips(); if (changed) { M.tipI = 0; nextTip(); }
}

/* ---------- القسم الحالي في الهيدر والشريط السفلي ---------- */
function initScrollSpy() {
  const ids = ["prices", "chart", "scale", "tomorrow", "calc"];
  const update = () => {
    const y = innerHeight * .35; let cur = "top";
    for (const id of ids) { const el2 = document.getElementById(id); if (el2 && el2.getBoundingClientRect().top < y) cur = id; }
    $$(".links a, .tabbar a").forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#" + cur));
  };
  addEventListener("scroll", update, { passive: true }); update();
}
async function loadToday() { try { S.today = await api("/api/today"); renderPulse(); renderCards(); if (S.chartR === "day") renderChart(false); } catch { } }
async function loadModels(first) {
  const [sg, fc] = await Promise.allSettled([api("/api/signal"), api("/api/forecast")]);
  if (sg.status === "fulfilled" && !sg.value.error) { S.signal = sg.value; renderSignal(first); }
  if (fc.status === "fulfilled" && !fc.value.error) { S.fc = fc.value; renderForecast(); }
  buildTips();
}
function applyMeta(m) {
  if (!m) return;
  if (m.bot) $("#tgBtn").href = `https://t.me/${m.bot}`; else $(".cta").hidden = true;
}
/* أول تحميل: طلب واحد فيه كل حاجة */
async function bootstrap() {
  try {
    const b = await api("/api/bootstrap");
    S.today = b.today; applyLive(b.live);
    if (b.signal && !b.signal.error) { S.signal = b.signal; renderSignal(true); }
    if (b.forecast && !b.forecast.error) { S.fc = b.forecast; renderForecast(); }
    applyMeta(b.meta); renderPulse(); renderCards(); renderChart(!STATIC && !!S.chartSeen); buildTips();
    if (STATIC && location.hash) setTimeout(() => $(location.hash)?.scrollIntoView(), 300);
  } catch {
    await Promise.all([loadLive(), loadToday()]); renderChart(!!S.chartSeen); loadModels(true);
  }
}

/* ---------- تشغيل ---------- */
const STATIC = /[?&]static=1/.test(location.search); // لقطات الشاشة: من غير أنيميشن دخول
function init() {
  if (STATIC) document.documentElement.classList.add("static");
  const only = new URLSearchParams(location.search).get("only");
  if (STATIC && only) $$("main > section").forEach(s => { if (s.id !== only) s.style.display = "none"; });
  $("#year").textContent = new Date().getFullYear();
  initTheme(); initToTop();
  $$(".reveal").forEach(reveal); $$(".panel").forEach(spotlight);
  addEventListener("scroll", () => $("#nav").classList.toggle("scrolled", scrollY > 30), { passive: true });
  const tick = () => {
    const ts = S.live ? Date.parse(S.live.ts) : null, stale = ts != null && Date.now() - ts > STALE_MS;
    $("#clock").textContent = t12(stale ? ts : Date.now());
    if (ts != null) setLiveState(stale, ts);
  };
  tick(); setInterval(tick, 15e3);

  $$(".karat-tabs button").forEach(b => b.addEventListener("click", () => setKarat(b.dataset.k, "hero")));
  segment("#chartKarat", "k", k => setKarat(k, "chart"));
  segment("#chartRange", "r", r => { S.chartR = r; loadRange(); });
  segment("#calcMode", "m", m => { S.calcMode = m; renderCalc(); });
  segment("#calcKarat", "k", k => setKarat(k, "calc"));
  try { const saved = localStorage.getItem("karat"); if (saved && saved !== S.karat) setKarat(saved); } catch { }
  initScrollSpy();
  // لو الزائر ساب الصفحة مفتوحة والجهاز رجع من النوم، نحدّث فورًا
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { loadLive(); loadToday(); } });
  const gi = $("#gramsInput"), gr = $("#gramsRange");
  gi.addEventListener("input", () => { gr.value = clamp(+gi.value || 1, 1, 200); renderCalc(); });
  gr.addEventListener("input", () => { gi.value = gr.value; renderCalc(); });
  let rz; new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(() => renderChart(false), 120); }).observe($("#chartBox"));
  placePans(0);

  molten(); loadMascot().then(refreshMascot);
  bootstrap();
  setInterval(loadLive, 30e3); setInterval(loadToday, 60e3); setInterval(() => loadModels(false), 10 * 60e3);
}
document.readyState === "loading" ? addEventListener("DOMContentLoaded", init) : init();
})();
