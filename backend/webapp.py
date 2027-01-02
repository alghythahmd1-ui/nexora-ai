"""The NEXORA web app: installable PWA, served by the same API."""
from __future__ import annotations

WEBAPP_HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#8B5CF6">
<meta name="description" content="NEXORA AI — وكيل ذكاء اصطناعي بأدوات حقيقية ووكلاء متخصصين">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/icon.svg">
<meta property="og:title" content="NEXORA AI — وكيل ذكاء اصطناعي بالعربي">
<meta property="og:description" content="بحث بمصادر، كود بيتشغّل فعليًا، مشاريع وملفات، مستندات Word وExcel، ووكلاء متخصصين. مجاني وبدون كارت.">
<meta property="og:type" content="website">
<meta property="og:image" content="/icon.svg">
<meta name="twitter:card" content="summary_large_image">
<title>NEXORA AI — YOUR AI AGENT</title>
<style>
  :root {
    --bg:#07070B; --bg2:#0C0D14; --glass:rgba(20,22,34,.62); --line:rgba(255,255,255,.08);
    --purple:#8B5CF6; --purple2:#A78BFA; --blue:#38BDF8; --sky:#7DD3FC;
    --text:#EDF1F9; --muted:#8B95AB; --ok:#34D399; --bad:#F87171; --warn:#FBBF24;
    --radius:18px;
  }
  * { box-sizing:border-box; }
  html, body { height:100%; }
  body { margin:0; color:var(--text); background:var(--bg);
    font-family:"Segoe UI","Noto Kufi Arabic",Tahoma,system-ui,-apple-system,sans-serif;
    -webkit-font-smoothing:antialiased; }
  body::before { content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
    background:
      radial-gradient(900px 480px at 85% -8%, rgba(139,92,246,.28), transparent 62%),
      radial-gradient(760px 420px at 5% 4%, rgba(56,189,248,.18), transparent 60%),
      radial-gradient(700px 500px at 50% 110%, rgba(167,139,250,.12), transparent 65%); }
  a { color:var(--sky); text-decoration:none; }
  button { font-family:inherit; cursor:pointer; border:0; border-radius:14px; padding:11px 18px;
    background:linear-gradient(135deg,var(--purple),var(--blue)); color:#05060B; font-weight:800; font-size:14px;
    transition:transform .12s ease, box-shadow .18s ease, opacity .15s ease; }
  button:hover { transform:translateY(-1px); box-shadow:0 10px 26px rgba(139,92,246,.28); }
  button:active { transform:translateY(0); }
  button:disabled { opacity:.45; cursor:not-allowed; transform:none; box-shadow:none; }
  button.ghost { background:rgba(255,255,255,.04); color:var(--text); border:1px solid var(--line); font-weight:700; }
  button.icon { padding:9px 11px; border-radius:12px; }
  input, textarea, select { font-family:inherit; font-size:14px; background:rgba(8,9,15,.72); color:var(--text);
    border:1px solid var(--line); border-radius:12px; padding:11px 13px; width:100%; outline:none; }
  input:focus, textarea:focus, select:focus { border-color:rgba(139,92,246,.55); box-shadow:0 0 0 3px rgba(139,92,246,.12); }
  .glass { background:var(--glass); border:1px solid var(--line); border-radius:var(--radius);
    backdrop-filter:blur(14px) saturate(140%); -webkit-backdrop-filter:blur(14px) saturate(140%); }
  .hide { display:none !important; }
  .muted { color:var(--muted); font-size:13px; line-height:1.7; }
  .tag { font-size:11px; color:var(--muted); }
  .row { display:flex; gap:9px; align-items:center; flex-wrap:wrap; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:11px; }
  .card { padding:16px; margin-bottom:14px; }
  .stat { background:rgba(8,9,15,.6); border:1px solid var(--line); border-radius:14px; padding:13px; }
  .stat b { display:block; font-size:19px; margin-bottom:3px; }
  .stat span { color:var(--muted); font-size:12px; }
  .chip { display:inline-flex; align-items:center; gap:4px; font-size:11px; padding:4px 9px; border-radius:999px;
    background:rgba(139,92,246,.14); border:1px solid rgba(139,92,246,.28); color:var(--purple2); }

  /* landing */
  .hero { max-width:900px; margin:0 auto; padding:8vh 20px 40px; text-align:center; }
  .logo { font-size:clamp(34px,7vw,62px); font-weight:900; letter-spacing:-1px; line-height:1;
    background:linear-gradient(100deg,#fff,var(--purple2) 40%,var(--sky)); -webkit-background-clip:text; background-clip:text;
    color:transparent; }
  .logo small { display:block; font-size:12px; letter-spacing:5px; margin-top:10px; color:var(--muted); -webkit-text-fill-color:var(--muted); }
  .hero h1 { font-size:clamp(18px,3vw,26px); font-weight:700; margin:26px 0 8px; }
  .hero .rot { color:var(--sky); min-height:26px; }
  .bigbox { margin-top:26px; padding:12px; border-radius:22px; }
  .bigbox textarea { border:0; background:transparent; resize:none; font-size:16px; min-height:56px; }
  .sugg { display:flex; gap:8px; flex-wrap:wrap; justify-content:center; margin-top:16px; }
  .sugg button { background:rgba(255,255,255,.05); color:var(--text); border:1px solid var(--line); font-weight:600; font-size:13px; }
  .features { display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:12px; margin-top:44px; text-align:right; }
  .feature { padding:16px; border-radius:16px; background:rgba(255,255,255,.03); border:1px solid var(--line); }
  .feature b { display:block; font-size:14px; margin-bottom:5px; }
  .feature span { color:var(--muted); font-size:12.5px; line-height:1.7; }
  .faq { margin-top:38px; text-align:right; }
  .faq h2 { font-size:17px; margin-bottom:12px; }
  .faq details { background:rgba(255,255,255,.03); border:1px solid var(--line); border-radius:12px; padding:12px 14px; margin-bottom:8px; }
  .faq summary { cursor:pointer; font-weight:700; font-size:13.5px; }
  .faq p { color:var(--muted); font-size:13px; margin:9px 0 0; line-height:1.8; }
  .foot { display:flex; gap:16px; justify-content:center; margin-top:38px; padding-bottom:28px; font-size:12.5px; }
  .foot a { color:var(--muted); }
  .tools-strip { display:flex; gap:10px; flex-wrap:wrap; justify-content:center; margin-top:26px; }
  .tools-strip a { padding:9px 14px; border-radius:12px; background:rgba(255,255,255,.04); border:1px solid var(--line); color:var(--muted); font-size:13px; }
  .tools-strip a:hover { color:var(--text); border-color:rgba(139,92,246,.4); }

  /* app shell */
  .shell { display:grid; grid-template-columns:288px 1fr; height:100vh; }
  .side { border-left:1px solid var(--line); padding:14px 12px; display:flex; flex-direction:column; gap:10px;
    background:linear-gradient(180deg, rgba(12,13,20,.92), rgba(7,7,11,.96)); overflow:hidden; }
  .side .brand { font-weight:900; font-size:17px; letter-spacing:.3px; }
  .side .brand small { display:block; font-size:9px; letter-spacing:3px; color:var(--muted); font-weight:600; }
  .conv-list { overflow-y:auto; flex:1; display:flex; flex-direction:column; gap:6px; margin-top:4px; }
  .conv { padding:10px 11px; border-radius:12px; border:1px solid transparent; cursor:pointer; }
  .conv:hover { background:rgba(255,255,255,.04); }
  .conv.active { background:rgba(139,92,246,.14); border-color:rgba(139,92,246,.3); }
  .conv .t { font-size:13px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .conv .p { font-size:11px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .conv .acts { display:flex; gap:4px; margin-top:6px; opacity:0; transition:opacity .15s; }
  .conv:hover .acts { opacity:1; }
  .conv .acts button { padding:3px 7px; font-size:11px; border-radius:8px; background:rgba(255,255,255,.06); color:var(--muted); font-weight:600; }
  .main { display:flex; flex-direction:column; min-width:0; height:100vh; }
  .topbar { display:flex; align-items:center; gap:10px; padding:12px 16px; border-bottom:1px solid var(--line); }
  .topbar .title { font-weight:800; font-size:14px; flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .scroll { flex:1; overflow-y:auto; padding:18px 16px 8px; }
  .thread { max-width:820px; margin:0 auto; }
  .msg { padding:13px 15px; border-radius:16px; margin-bottom:12px; line-height:1.85; font-size:14.5px; }
  .msg .txt { white-space:pre-wrap; }
  .msg.user { background:rgba(139,92,246,.12); border:1px solid rgba(139,92,246,.22); margin-right:auto; max-width:88%; }
  .msg.bot { background:rgba(255,255,255,.03); border:1px solid var(--line); }
  .msg.bot p { margin:8px 0; }
  .msg.bot h1, .msg.bot h2, .msg.bot h3 { margin:12px 0 6px; font-size:16px; }
  .msg.bot ul, .msg.bot ol { margin:8px 0; padding-inline-start:22px; }
  .msg.bot code.inline { background:rgba(56,189,248,.14); color:var(--sky); padding:1px 6px; border-radius:6px; font-size:13px; }
  .codebox { border:1px solid var(--line); border-radius:12px; overflow:hidden; margin:10px 0; background:#06070C; }
  .codebox .head { display:flex; align-items:center; justify-content:space-between; padding:7px 10px;
    background:rgba(255,255,255,.04); font-size:11px; color:var(--muted); }
  .codebox pre { margin:0; padding:12px; overflow-x:auto; font-size:12.5px; direction:ltr; text-align:left; }
  .codebox pre code { color:#D7E2F5; }
  .msg table { border-collapse:collapse; width:100%; margin:10px 0; font-size:13px; }
  .msg th, .msg td { border:1px solid var(--line); padding:7px 9px; text-align:right; }
  .msg .srcs a { display:block; font-size:12px; margin-top:4px; }
  .msg .imgs img { max-width:240px; border-radius:12px; margin-top:8px; display:block; }
  .msg .acts { display:flex; gap:6px; margin-top:9px; }
  .msg .acts button { padding:4px 9px; font-size:11px; border-radius:9px; background:rgba(255,255,255,.05); color:var(--muted); font-weight:600; }
  .typing i { display:inline-block; width:6px; height:6px; border-radius:50%; background:var(--purple2); margin:0 2px;
    animation:bounce 1s infinite; }
  .typing i:nth-child(2) { animation-delay:.15s; } .typing i:nth-child(3) { animation-delay:.3s; }
  @keyframes bounce { 0%,60%,100% { transform:translateY(0); opacity:.4; } 30% { transform:translateY(-4px); opacity:1; } }
  .composer { padding:10px 16px 18px; }
  .composer .box { max-width:820px; margin:0 auto; padding:10px; border-radius:20px; }
  .composer .box textarea { border:0; background:transparent; resize:none; max-height:160px; font-size:15px; }
  .composer .tools { display:flex; gap:6px; align-items:center; margin-top:8px; flex-wrap:wrap; }
  .composer .tools button { padding:8px 10px; font-size:12px; }
  .composer .tools .on { background:linear-gradient(135deg,var(--purple),var(--blue)); color:#05060B; }
  .rec { animation:pulse 1.2s infinite; }
  @keyframes pulse { 0%,100% { box-shadow:0 0 0 0 rgba(248,113,113,.5); } 50% { box-shadow:0 0 0 10px rgba(248,113,113,0); } }
  .empty { text-align:center; padding:10vh 20px; }
  .empty .logo { font-size:30px; }
  .page { max-width:1000px; margin:0 auto; }
  @media (max-width:900px) {
    .shell { grid-template-columns:1fr; height:auto; min-height:100vh; }
    .side { position:fixed; inset:0 auto 0 0; width:280px; z-index:40; transform:translateX(-102%); transition:transform .22s; }
    .side.open { transform:none; }
    .main { height:100vh; }
    .msg.user { max-width:100%; }
  }
</style>
</head>
<body>

<!-- landing -->
<div id="landing">
  <div class="hero">
    <div class="logo">NEXORA AI <small>YOUR AI AGENT</small></div>
    <h1>إيه اللي تحبه أعمله النهاردة؟</h1>
    <div class="rot" id="rot"></div>
    <div class="bigbox glass">
      <textarea id="land-input" rows="2" placeholder="اكتب طلبك… بحث، كود، خطة، صورة، تحليل ملفات"></textarea>
      <div class="row" style="justify-content:space-between;margin-top:8px">
        <span class="tag">مجاني · بدون كارت · بالعربي</span>
        <div class="row">
          <button class="ghost" onclick="guestStart()">جرّب من غير تسجيل</button>
          <button onclick="landSend()">ابدأ</button>
        </div>
      </div>
    </div>
    <div class="sugg" id="sugg"></div>
    <div class="tools-strip">
      <a href="#" onclick="landTool('اعمل لي خطة عمل لمشروع صغير');return false">خطط أعمال</a>
      <a href="#" onclick="landTool('اكتب لي كود بايثون يقرأ CSV ويطلع إحصاءات');return false">كود</a>
      <a href="#" onclick="landTool('ابحث لي عن أحدث أخبار الذكاء الاصطناعي بمصادر');return false">بحث بمصادر</a>
      <a href="#" onclick="landTool('ولّد لي صورة لوجو بسيط بالبنفسجي والأزرق');return false">توليد صور</a>
      <a href="#" onclick="landTool('لخّص لي ملف هرفعه');return false">تحليل ملفات</a>
      <a href="#" onclick="landTool('حلّل بيانات وأعطني أهم الأرقام');return false">تحليل بيانات</a>
    </div>
    <div style="margin-top:34px" class="muted">
      عندك حساب؟ <a href="#" onclick="showAuth('login');return false">سجّل دخول</a> ·
      <a href="#" onclick="showAuth('register');return false">حساب جديد</a>
    </div>

    <div class="features">
      <div class="feature"><b>بحث بمصادر حقيقية</b><span>ردود مع روابط تقدر تفتحها وتتأكد منها.</span></div>
      <div class="feature"><b>كود بيتشغّل فعلًا</b><span>زر «تشغيل» بينفّذ الكود في ساندبوكس ويعرض الناتج.</span></div>
      <div class="feature"><b>وكلاء متخصصين</b><span>11 وكيل + موزّع بيقسّم المهمة الكبيرة خطوات.</span></div>
      <div class="feature"><b>مشاريع وملفات</b><span>ملفات حقيقية، تنزيل ZIP، ومعاينة برابط.</span></div>
      <div class="feature"><b>مستندات جاهزة</b><span>Word وExcel بتفتح على جهازك.</span></div>
      <div class="feature"><b>بالصوت</b><span>اتكلم وNEXORA يسمعك ويرد عليك صوت.</span></div>
    </div>

    <div class="faq">
      <h2>أسئلة سريعة</h2>
      <details><summary>محتاج أدفع عشان أجرّب؟</summary><p>لا. الباقة المجانية فيها 10 رسائل يوميًا، وفيه تجربة من غير تسجيل بـ3 رسائل.</p></details>
      <details><summary>بياناتي فين؟</summary><p>محادثاتك بتتخزن على الخادم عشان تفتحها من أي جهاز، وتقدر تحذف أي محادثة أو تحذف حسابك كله من الإعدادات. <a href="https://alghythahmd1-ui.github.io/nexora-ai/privacy.html" target="_blank" rel="noopener">سياسة الخصوصية</a>.</p></details>
      <details><summary>بيشتغل على الموبايل؟</summary><p>أيوه — من المتصفح، وتقدر تثبته على الشاشة الرئيسية زي أي تطبيق.</p></details>
      <details><summary>فيه تطبيق أندرويد؟</summary><p>فيه نسخة APK على <a href="https://alghythahmd1-ui.github.io/nexora-ai/" target="_blank" rel="noopener">صفحة التحميل</a>.</p></details>
    </div>

    <div class="foot">
      <a href="https://alghythahmd1-ui.github.io/nexora-ai/privacy.html" target="_blank" rel="noopener">الخصوصية</a>
      <a href="https://alghythahmd1-ui.github.io/nexora-ai/delete-account.html" target="_blank" rel="noopener">حذف الحساب</a>
      <a href="https://alghythahmd1-ui.github.io/nexora-ai/" target="_blank" rel="noopener">تطبيق أندرويد</a>
    </div>
  </div>
</div>

<!-- auth -->
<div id="auth" class="hide" style="max-width:430px;margin:9vh auto;padding:20px">
  <div class="card glass">
    <div class="logo" style="font-size:24px">NEXORA AI</div>
    <p class="muted" id="auth-hint">سجّل دخولك أو اعمل حساب جديد (كلمة السر 8 حروف على الأقل).</p>
    <div style="display:grid;gap:9px;margin-top:10px">
      <input id="auth-email" placeholder="الإيميل أو اسم المستخدم" autocomplete="username">
      <input id="auth-pass" type="password" placeholder="كلمة السر (8 حروف على الأقل)" autocomplete="current-password">
      <div class="row"><button onclick="doAuth('login')">دخول</button>
        <button class="ghost" onclick="doAuth('register')">حساب جديد</button>
        <button class="ghost" onclick="hideAuth()">رجوع</button></div>
    </div>
  </div>
</div>

<!-- app -->
<div id="app" class="shell hide">
  <aside class="side" id="side">
    <div class="brand">NEXORA AI <small>YOUR AI AGENT</small></div>
    <button onclick="newConversation()">+ محادثة جديدة</button>
    <input id="conv-search" placeholder="ابحث في المحادثات…" oninput="filterConvs(this.value)">
    <div class="conv-list" id="conv-list"></div>
    <div class="row" style="justify-content:space-between">
      <button class="ghost" onclick="go('settings')">إعدادات</button>
      <button class="ghost" onclick="go('plans')">الباقات</button>
      <button class="ghost" onclick="go('jobs')">المهام</button>
      <button class="ghost" onclick="logout()">خروج</button>
    </div>
  </aside>
  <main class="main">
    <div class="topbar">
      <button class="ghost" id="menu-btn" onclick="toggleSide()">قائمة</button>
      <div class="title" id="top-title">محادثة جديدة</div>
      <button class="ghost" onclick="toggleArchive()" title="المحادثات المؤرشفة">أرشيف</button>
      <button class="ghost" onclick="exportChat()" title="تنزيل المحادثة">تنزيل</button>
      <span class="chip" id="plan-chip"></span>
    </div>
    <div class="scroll" id="view"></div>
  </main>
</div>

<script>
const API = location.origin;
const state = {
  token: localStorage.getItem('nexora_token') || '',
  user: null,
  convs: [],
  conv: null,
  page: 'chat',
  stream: null,
  thinking: localStorage.getItem('nexora_thinking') === '1',
  attached: null,
  toolsSel: null,
  provider: null,
  showArchived: false,
};

const ROTATIONS = [
  'ابحث لي بمصادر حقيقية وأنا ألخّص',
  'اكتب كود، شغّله، وصلّح الخطأ',
  'حوّل فكرتك لخطة قابلة للتنفيذ',
  'ولّد صورة أو لوجو من وصف',
  'حلّل ملف Excel أو PDF وطلّع الأرقام',
];

// dev-only: lets a local headless browser open a signed-in session for visual checks
(function devToken() {
  const match = (location.hash || '').match(/[#&]t=([^&]+)/);
  if (!match) return;
  if (!/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) return;
  const devToken = decodeURIComponent(match[1]);
  localStorage.setItem('nexora_token', devToken);
  state.token = devToken;
  history.replaceState(null, '', location.pathname);
})();

function esc(t) {
  return String(t == null ? '' : t).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function $(id) { return document.getElementById(id); }

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  opts.headers = Object.assign({}, opts.headers || {});
  if (state.token) opts.headers['Authorization'] = 'Bearer ' + state.token;
  if (opts.body && typeof opts.body !== 'string') {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(opts.body);
  }
  try {
    const res = await fetch(API + path, opts);
    let body = null;
    try { body = await res.json(); } catch (e) { body = null; }
    return { ok: res.ok, status: res.status, body };
  } catch (e) {
    return { ok: false, status: 0, body: null };
  }
}

function reasonText(detail, status) {
  if (Array.isArray(detail)) {
    const first = detail[0] || {};
    const field = (first.loc || []).slice(-1)[0] || '';
    if (field === 'password') return 'كلمة السر لازم 8 حروف على الأقل';
    return first.msg || 'البيانات مش مكتملة';
  }
  const map = {
    unknown_user: 'مفيش حساب بالاسم ده — اضغط «حساب جديد» الأول',
    no_password: 'الحساب ده ملوش كلمة سر — اعمل حساب جديد بنفس الاسم',
    bad_password: 'كلمة السر غلط',
    locked: 'الحساب مقفول 10 دقايق بعد محاولات دخول كتير',
    rate_limited: 'محاولات كتير — استنى دقيقة وجرب',
    token_required: 'لازم تسجل دخول تاني',
    account_disabled: 'الحساب موقوف — كلم الدعم',
    email_taken: 'الاسم/الإيميل ده مستخدم بالفعل — سجّل دخول',
    daily_limit: 'وصلت لحد رسايل باقتك النهاردة — رقّي الباقة من صفحة الباقات',
    job_limit: 'وصلت لحد المهام اليومي في باقتك',
    project_limit: 'وصلت لحد عدد المشاريع في باقتك',
    sandbox_limit: 'وصلت لحد تشغيل الكود النهاردة',
    file_too_large: 'الملف كبير — الحد 512 كيلوبايت للملف',
  };
  if (status === 0) return 'النت أو الخادم مشغول — استنى ثانية وجرب';
  if (typeof detail === 'string') return map[detail] || detail;
  return status ? ('خطأ رقم ' + status) : 'حصل خطأ غير متوقع';
}

/* ------------------------------------------------------------- landing */
function rotate() {
  const el = $('rot');
  if (!el) return;
  let i = 0;
  el.textContent = ROTATIONS[0];
  setInterval(() => { i = (i + 1) % ROTATIONS.length; el.style.opacity = 0;
    setTimeout(() => { el.textContent = ROTATIONS[i]; el.style.opacity = 1; }, 260); }, 3200);
}
function landTool(text) { $('land-input').value = text; $('land-input').focus(); }
function landSend() {
  const text = ($('land-input').value || '').trim();
  if (!text) { $('land-input').focus(); return; }
  sessionStorage.setItem('nexora_pending', text);
  if (!state.token) { showAuth('register'); return; }
  startWith(text);
}
async function guestStart() {
  const res = await api('/api/auth/guest', { method: 'POST' });
  if (!res.ok) { showAuth('register'); return; }
  state.token = res.body.token;
  state.user = res.body.user;
  localStorage.setItem('nexora_token', state.token);
  const text = ($('land-input').value || '').trim();
  await boot();
  if (text) { await startWith(text); }
}

function showAuth(kind) {
  $('landing').classList.add('hide');
  $('auth').classList.remove('hide');
  $('auth-hint').textContent = kind === 'register'
    ? 'حساب جديد: اكتب اسم أو إيميل وكلمة سر 8 حروف على الأقل.'
    : 'سجّل دخولك بكلمة السر بتاعتك.';
}
function hideAuth() { $('auth').classList.add('hide'); $('landing').classList.remove('hide'); }

async function doAuth(kind) {
  const device_id = ($('auth-email').value || '').trim();
  const password = $('auth-pass').value || '';
  if (!device_id) { $('auth-hint').textContent = 'اكتب الإيميل أو اسم المستخدم'; return; }
  if (device_id.includes('@') && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(device_id)) {
    $('auth-hint').textContent = 'صيغة الإيميل مش صح — مثال: name@example.com'; return;
  }
  if (!device_id.includes('@') && device_id.length < 3) {
    $('auth-hint').textContent = 'اسم المستخدم لازم 3 حروف على الأقل'; return;
  }
  if (password.length < 8) { $('auth-hint').textContent = 'كلمة السر لازم 8 حروف على الأقل'; return; }
  $('auth-hint').textContent = 'بنتأكد…';
  const res = await api('/api/auth/' + kind, { method: 'POST', body: { device_id, password, name: device_id.split('@')[0] } });
  if (!res.ok) { $('auth-hint').textContent = 'فشل: ' + reasonText(res.body && res.body.detail, res.status); return; }
  state.token = res.body.token;
  state.user = res.body.user;
  localStorage.setItem('nexora_token', state.token);
  $('auth').classList.add('hide');
  await boot();
}

function logout() {
  localStorage.removeItem('nexora_token');
  state.token = ''; state.user = null; state.conv = null;
  location.reload();
}

/* ---------------------------------------------------------------- boot */
async function boot() {
  rotate();
  if (!state.token) { $('landing').classList.remove('hide'); return; }
  const me = await api('/api/auth/me');
  if (!me.ok || !me.body || !me.body.user) {
    localStorage.removeItem('nexora_token');
    state.token = '';
    $('landing').classList.remove('hide');
    return;
  }
  state.user = me.body.user;
  $('landing').classList.add('hide');
  $('app').classList.remove('hide');
  $('plan-chip').textContent = state.user.plan_name || state.user.plan;
  await loadConversations();
  const pending = sessionStorage.getItem('nexora_pending');
  if (pending) { sessionStorage.removeItem('nexora_pending'); await startWith(pending); }
  else if (state.convs.length) { await openConversation(state.convs[0].id); }
  else { renderEmptyChat(); }
}

async function toggleArchive() {
  state.showArchived = !state.showArchived;
  await loadConversations();
  if (state.showArchived) alert('بتعرض المحادثات المؤرشفة — اضغط تاني للرجوع.');
}

function exportChat() {
  if (!state.conv) { alert('افتح محادثة الأول'); return; }
  const lines = [`# ${state.conv.title}`, ''];
  for (const m of state.conv.messages || []) {
    lines.push(m.role === 'user' ? '**أنا:** ' + m.text : '**NEXORA:** ' + m.text, '');
  }
  const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = (state.conv.title || 'nexora-chat') + '.md'; a.click();
  URL.revokeObjectURL(url);
}

async function loadConversations() {
  const res = await api('/api/conversations' + (state.showArchived ? '?archived=true' : ''));
  state.convs = (res.body && res.body.conversations) || [];
  renderConvs();
}

function renderConvs(filter) {
  const list = $('conv-list');
  if (!list) return;
  const needle = (filter || '').toLowerCase();
  const items = state.convs.filter((c) => !needle || (c.title + ' ' + c.preview).toLowerCase().includes(needle));
  list.innerHTML = items.map((c) => `
    <div class="conv ${state.conv && state.conv.id === c.id ? 'active' : ''}" onclick="openConversation('${esc(c.id)}')">
      <div class="t">${c.pinned ? '📌 ' : ''}${esc(c.title)}</div>
      <div class="p">${esc(c.preview || 'فاضية')}</div>
      <div class="acts">
        <button onclick="event.stopPropagation();renameConv('${esc(c.id)}')">إعادة تسمية</button>
        <button onclick="event.stopPropagation();pinConv('${esc(c.id)}',${c.pinned ? 'false' : 'true'})">${c.pinned ? 'إلغاء التثبيت' : 'تثبيت'}</button>
        <button onclick="event.stopPropagation();archiveConv('${esc(c.id)}',${c.archived ? 'false' : 'true'})">${c.archived ? 'رجّع' : 'أرشفة'}</button>
        <button onclick="event.stopPropagation();deleteConv('${esc(c.id)}')">حذف</button>
      </div>
    </div>`).join('') || '<p class="muted" style="padding:8px">مفيش محادثات — ابدأ واحدة جديدة.</p>';
}

function filterConvs(value) { renderConvs(value); }

async function newConversation() {
  const res = await api('/api/conversations', { method: 'POST', body: { title: 'محادثة جديدة' } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  state.conv = res.body.conversation;
  await loadConversations();
  renderChat();
  $('side').classList.remove('open');
}

async function openConversation(id) {
  const res = await api('/api/conversations/' + id);
  if (!res.ok) return;
  state.conv = res.body.conversation;
  renderConvs($('conv-search') ? $('conv-search').value : '');
  renderChat();
  $('side').classList.remove('open');
}

async function renameConv(id) {
  const title = prompt('اسم المحادثة الجديد:');
  if (!title) return;
  await api('/api/conversations/' + id, { method: 'PATCH', body: { title } });
  await loadConversations();
}
async function pinConv(id, pinned) {
  await api('/api/conversations/' + id, { method: 'PATCH', body: { pinned } });
  await loadConversations();
}
async function archiveConv(id, archived) {
  await api('/api/conversations/' + id, { method: 'PATCH', body: { archived: archived !== false } });
  if (state.conv && state.conv.id === id && archived !== false) state.conv = null;
  await loadConversations();
  if (!state.conv) renderEmptyChat();
}
async function deleteConv(id) {
  if (!confirm('تحذف المحادثة نهائي؟')) return;
  await api('/api/conversations/' + id, { method: 'DELETE' });
  if (state.conv && state.conv.id === id) state.conv = null;
  await loadConversations();
  renderEmptyChat();
}

function toggleSide() { $('side').classList.toggle('open'); }
function go(page) { state.page = page; if (page === 'chat') { renderChat(); } else { renderPage(page); } }

/* --------------------------------------------------------------- chat */
function renderEmptyChat() {
  state.conv = null;
  $('top-title').textContent = 'محادثة جديدة';
  $('view').innerHTML = `<div class="empty">
    <div class="logo">NEXORA AI</div>
    <p class="muted">اكتب أي حاجة تحت — أو اختار من الاقتراحات.</p>
    <div class="sugg" style="margin-top:18px">
      ${ROTATIONS.map((r) => `<button onclick="quick('${esc(r)}')">${esc(r)}</button>`).join('')}
    </div></div>`;
  renderComposer();
}
function quick(text) { if (state.conv) { $('input').value = text; sendMessage(); } else { startWith(text); } }

function renderChat() {
  if (!state.conv) { renderEmptyChat(); return; }
  $('top-title').textContent = state.conv.title || 'محادثة';
  const messages = state.conv.messages || [];
  $('view').innerHTML = `<div class="thread" id="thread">${messages.map(renderMsg).join('')}</div>`;
  renderComposer();
  scrollDown();
}

function renderComposer() {
  const holder = document.createElement('div');
  holder.className = 'composer';
  holder.innerHTML = `<div class="box glass">
    <textarea id="input" rows="1" placeholder="اكتب رسالتك… (Enter يرسل، Shift+Enter سطر جديد)"
      oninput="autoGrow(this)" onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendMessage();}"></textarea>
    <div id="tool-picker" class="hide" style="padding:8px 4px 0">
      <div class="tag" style="margin-bottom:6px">اختار الأدوات المسموحة للوكيل في الرسالة دي (سيبها فاضية = كل الأدوات):</div>
      <div id="tool-picker-list" class="row"></div>
    </div>
    <div class="tools">
      <input type="file" id="file" class="hide" onchange="attachFile(this)">
      <button class="ghost" onclick="document.getElementById('file').click()" title="إرفاق ملف">ملف</button>
      <button class="ghost" id="mic-btn" onclick="toggleMic()" title="تسجيل صوتي">صوت</button>
      <button class="ghost ${state.thinking ? 'on' : ''}" id="think-btn" onclick="toggleThinking()" title="وضع التفكير">تفكير</button>
      <button class="ghost" id="tools-btn" onclick="toggleToolPicker()" title="اختار الأدوات">أدوات${state.toolsSel ? ' (' + state.toolsSel.length + ')' : ''}</button>
      <select id="model-pick" style="width:auto;padding:7px 9px;font-size:12px" onchange="state.provider=this.value||null" title="اختيار النموذج">
        <option value="">موديل تلقائي</option>
        <option value="gemini">Gemini</option>
        <option value="pollinations">Pollinations (بدون مفتاح)</option>
        <option value="openrouter">OpenRouter</option>
      </select>
      <span class="tag" id="attach-hint"></span>
      <span style="flex:1"></span>
      <button id="stop-btn" class="ghost hide" onclick="stopStream()">إيقاف</button>
      <button id="send-btn" onclick="sendMessage()">إرسال</button>
    </div></div>`;
  const main = document.querySelector('.main');
  const old = main.querySelector('.composer');
  if (old) old.remove();
  main.appendChild(holder);
}

function renderMsg(m) {
  const isUser = m.role === 'user';
  const tools = (m.tools || []).map((t) => `<span class="chip">${esc(t)}</span>`).join('');
  const srcs = (m.sources || []).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a>`).join('');
  const imgs = (m.images || []).map((n) => `<img src="${API}/api/images/${encodeURIComponent(n)}" alt="">`).join('');
  const body = isUser ? `<span class="txt">${esc(m.text)}</span>` : mdRender(m.text || '');
  return `<div class="msg ${isUser ? 'user' : 'bot'}" data-id="${esc(m.id || '')}">
    ${body}
    ${(tools || m.model) ? `<div style="margin-top:8px">${tools}${m.model ? `<span class="chip">${esc(m.model)}</span>` : ''}</div>` : ''}
    ${imgs ? `<div class="imgs">${imgs}</div>` : ''}
    ${srcs ? `<div class="srcs">${srcs}</div>` : ''}
    <div class="acts">
      <button onclick="copyText(${JSON.stringify(JSON.stringify(m.text || ''))})">نسخ</button>
      ${isUser ? `<button onclick="editMessage(${JSON.stringify(JSON.stringify(m.text || ''))})">تعديل</button>` : `<button onclick="regenerate()">إعادة توليد</button><button onclick="speak(${JSON.stringify(JSON.stringify(m.text || ''))})">سماع</button>`}
    </div></div>`;
}

/* minimal markdown: headings, lists, bold, inline code, code fences, tables, links */
function mdRender(text) {
  const blocks = [];
  let src = String(text || '').replace(/```(\w+)?\n([\s\S]*?)```/g, (m, lang, code) => {
    blocks.push({ lang: lang || 'text', code });
    return `\u0000CODE${blocks.length - 1}\u0000`;
  });
  src = esc(src);
  src = src.replace(/^### (.*)$/gm, '<h3>$1</h3>')
           .replace(/^## (.*)$/gm, '<h2>$1</h2>')
           .replace(/^# (.*)$/gm, '<h1>$1</h1>')
           .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
           .replace(/`([^`]+)`/g, '<code class="inline">$1</code>')
           .replace(/\[([^\]]+)\]\((https?:[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
           .replace(/^\s*[-*] (.*)$/gm, '<li>$1</li>')
           .replace(/^\s*(\d+)\. (.*)$/gm, '<li>$2</li>');
  src = src.replace(/(<li>[\s\S]*?<\/li>)(?!\s*<li>)/g, '<ul>$1</ul>');
  src = src.replace(/\u0000CODE(\d+)\u0000/g, (m, index) => {
    const block = blocks[Number(index)];
    return `<div class="codebox"><div class="head"><span>${esc(block.lang)}</span>
      <span><button class="ghost" style="padding:2px 8px;font-size:11px" onclick="copyCode(${index})">نسخ</button>
      <button class="ghost" style="padding:2px 8px;font-size:11px" onclick="runCode(${index})">تشغيل</button></span></div>
      <pre><code id="code-${index}">${esc(block.code)}</code></pre></div>`;
  });
  window.__codes = blocks;
  return src.replace(/\n{2,}/g, '<br>').replace(/(<\/div>)<br>/g, '$1');
}
function copyCode(index) {
  const block = (window.__codes || [])[index];
  if (block) navigator.clipboard.writeText(block.code);
}
async function runCode(index) {
  const block = (window.__codes || [])[index];
  if (!block) return;
  const langMap = { python: 'python', py: 'python', js: 'javascript', javascript: 'javascript', ts: 'typescript', bash: 'bash', sh: 'bash', c: 'c', cpp: 'cpp', java: 'java', go: 'go', php: 'php', ruby: 'ruby' };
  const language = langMap[(block.lang || '').toLowerCase()] || 'python';
  const out = prompt('نتيجة التشغيل هتظهر هنا بعد التنفيذ في ساندبوكس خارجي. اضغط OK للتشغيل:', '');
  if (out === null) return;
  const res = await api('/api/sandbox/run', { method: 'POST', body: { code: block.code, language } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  alert('المحرك: ' + res.body.engine + '\nالحالة: ' + (res.body.ok ? 'نجح' : 'فشل') + '\n\n' + (res.body.stdout || '') + (res.body.stderr ? '\n[stderr]\n' + res.body.stderr : ''));
}
function copyText(json) { navigator.clipboard.writeText(JSON.parse(json)); }
function editMessage(json) {
  const text = JSON.parse(json);
  if (!state.conv) return;
  const idx = state.conv.messages.findIndex((m) => m.text === text && m.role === 'user');
  if (idx >= 0) state.conv.messages = state.conv.messages.slice(0, idx);
  renderChat();
  $('input').value = text;
  $('input').focus();
}

function autoGrow(el) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 160) + 'px'; }
function scrollDown() { const el = $('view'); if (el) el.scrollTop = el.scrollHeight; }

function toggleThinking() {
  state.thinking = !state.thinking;
  localStorage.setItem('nexora_thinking', state.thinking ? '1' : '0');
  const btn = $('think-btn');
  if (btn) btn.classList.toggle('on', state.thinking);
}

async function attachFile(input) {
  const file = input.files && input.files[0];
  if (!file) return;
  if (file.size > 8 * 1024 * 1024) { $('attach-hint').textContent = 'الملف أكبر من 8 ميجا'; return; }
  $('attach-hint').textContent = 'برفع الملف…';
  const base64 = await new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.readAsDataURL(file);
  });
  const res = await api('/api/files/upload', { method: 'POST', body: { name: file.name, mime: file.type || 'application/octet-stream', data: base64 } });
  if (!res.ok) { $('attach-hint').textContent = reasonText(res.body && res.body.detail, res.status); return; }
  state.attached = { name: file.name, text: res.body.text || '', chars: res.body.chars || 0 };
  $('attach-hint').textContent = 'ملف: ' + file.name + ' (' + (res.body.chars || 0) + ' حرف)';
}

let recognition = null;
function toggleMic() {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) { $('attach-hint').textContent = 'المتصفح مش بيدعم تحويل الصوت لنص'; return; }
  if (recognition) { recognition.stop(); recognition = null; $('mic-btn').textContent = 'صوت'; return; }
  recognition = new Rec();
  recognition.lang = 'ar-EG';
  recognition.interimResults = true;
  recognition.onresult = (event) => {
    let text = '';
    for (let i = event.resultIndex; i < event.results.length; i++) text += event.results[i][0].transcript;
    $('input').value = text;
    autoGrow($('input'));
  };
  recognition.onend = () => { recognition = null; const b = $('mic-btn'); if (b) { b.textContent = 'صوت'; b.classList.remove('rec'); } };
  recognition.start();
  $('mic-btn').textContent = 'إيقاف';
  $('mic-btn').classList.add('rec');
}
function speak(json) {
  const text = JSON.parse(json);
  const utter = new SpeechSynthesisUtterance(String(text).slice(0, 3000));
  const chosen = localStorage.getItem('nexora_voice') || '';
  const voices = window.speechSynthesis ? speechSynthesis.getVoices() : [];
  const match = voices.find((v) => v.name === chosen) || voices.find((v) => v.lang && v.lang.startsWith('ar'));
  if (match) utter.voice = match;
  utter.lang = (match && match.lang) || 'ar-EG';
  utter.rate = Number(localStorage.getItem('nexora_rate') || 1);
  speechSynthesis.cancel();
  speechSynthesis.speak(utter);
}

function voiceOptions() {
  if (!window.speechSynthesis) return [];
  return speechSynthesis.getVoices().filter((v) => v.lang && (v.lang.startsWith('ar') || v.lang.startsWith('en')));
}

function stopStream() {
  if (state.stream) { try { state.stream.abort(); } catch (e) {} state.stream = null; }
  const btn = $('stop-btn'); if (btn) btn.classList.add('hide');
  const send = $('send-btn'); if (send) send.disabled = false;
}

async function startWith(text) {
  await newConversation();
  if (!state.conv) return;
  $('input').value = text;
  await sendMessage();
}

async function sendMessage() {
  if (!state.conv) { const pending = ($('input') && $('input').value) || ''; if (pending) startWith(pending); return; }
  const box = $('input');
  let text = (box.value || '').trim();
  if (!text && !state.attached) return;
  if (state.attached && state.attached.text) {
    text += '\n\n[محتوى الملف ' + state.attached.name + ']\n' + state.attached.text.slice(0, 6000);
  }
  const display = (box.value || '').trim() || ('ملف: ' + (state.attached ? state.attached.name : ''));
  state.attached = null;
  box.value = '';
  autoGrow(box);
  if ($('attach-hint')) $('attach-hint').textContent = '';
  if (state.thinking) text = '[وضع التفكير: اشرح خطواتك باختصار قبل الإجابة]\n' + text;

  const userMsg = { id: 'tmp-u' + Date.now(), role: 'user', text: display };
  state.conv.messages = (state.conv.messages || []).concat([userMsg]);
  const botMsg = { id: 'tmp-b' + Date.now(), role: 'assistant', text: '', tools: [], sources: [], images: [] };
  state.conv.messages.push(botMsg);
  renderChat();
  $('send-btn').disabled = true;
  $('stop-btn').classList.remove('hide');

  await api('/api/conversations/' + state.conv.id + '/messages', { method: 'POST', body: { role: 'user', text: display } });

  try { speechSynthesis.cancel(); } catch (e) {}
  const controller = new AbortController();
  state.stream = controller;
  const history = state.conv.messages.slice(-20).map((m) => ({ role: m.role === 'user' ? 'user' : 'assistant', content: m.text }));
  if (state.conv.summary) history.unshift({ role: 'assistant', content: '[ملخص المحادثة السابقة] ' + state.conv.summary });
  try {
    const res = await fetch(API + '/api/agent/stream', {
      method: 'POST',
      headers: Object.assign({ 'Content-Type': 'application/json' }, state.token ? { 'Authorization': 'Bearer ' + state.token } : {}),
      body: JSON.stringify({ message: text, history, tools: state.toolsSel || null, provider: state.provider || null }),
      signal: controller.signal,
    });
    if (res.status === 402) {
      botMsg.text = 'وصلت لحد رسايل باقتك النهاردة. رقّي الباقة من صفحة الباقات.';
    } else if (!res.ok || !res.body) {
      botMsg.text = 'الخادم مشغول — جرّب تاني بعد ثانية.';
    } else {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop();
        for (const part of parts) {
          const line = part.trim();
          if (!line.startsWith('data:')) continue;
          let payload = null;
          try { payload = JSON.parse(line.slice(5).trim()); } catch (e) { continue; }
          if (payload.delta) { botMsg.text += payload.delta; paintBot(botMsg); }
          if (payload.meta) { botMsg.tools = payload.meta.tools || []; botMsg.model = payload.meta.model || ''; }
          if (payload.done) { botMsg.sources = payload.sources || []; botMsg.images = payload.images || []; }
          if (payload.error) botMsg.text += '\n[تعذر إكمال الرد]';
        }
      }
    }
  } catch (e) {
    if (botMsg.text === '') botMsg.text = '[اتوقف التوليد]';
  }
  state.stream = null;
  paintBot(botMsg);
  $('send-btn').disabled = false;
  $('stop-btn').classList.add('hide');
  await api('/api/conversations/' + state.conv.id + '/messages', {
    method: 'POST',
    body: { role: 'assistant', text: botMsg.text, tools: botMsg.tools, sources: botMsg.sources, images: botMsg.images },
  });
  await loadConversations();
  const fresh = await api('/api/conversations/' + state.conv.id);
  if (fresh.ok) state.conv = fresh.body.conversation;
  if (state.conv && (state.conv.messages || []).length >= 30 && !state.conv.summary) {
    api('/api/conversations/' + state.conv.id + '/summary', { method: 'POST' }).then((res) => {
      if (res.ok && res.body.summary) state.conv.summary = res.body.summary;
    });
  }
  renderChat();
}

function paintBot(botMsg) {
  const thread = $('thread');
  if (!thread) return;
  const nodes = thread.querySelectorAll('.msg');
  const last = nodes[nodes.length - 1];
  if (last && last.classList.contains('bot')) {
    last.outerHTML = renderMsg(botMsg);
  } else {
    thread.innerHTML = state.conv.messages.map(renderMsg).join('');
  }
  scrollDown();
}

function regenerate() {
  if (!state.conv) return;
  const msgs = state.conv.messages || [];
  const lastUser = [...msgs].reverse().find((m) => m.role === 'user');
  if (!lastUser) return;
  const idx = msgs.lastIndexOf(lastUser);
  state.conv.messages = msgs.slice(0, idx);
  renderChat();
  $('input').value = lastUser.text;
  sendMessage();
}

/* ------------------------------------------------------------- pages */
async function renderPage(page) {
  const view = $('view');
  const titles = { agents: 'الوكلاء', projects: 'المشاريع', jobs: 'المهام', plans: 'الباقات',
                   settings: 'الإعدادات', assets: 'الملفات والصور', tools: 'الأدوات', models: 'النماذج' };
  $('top-title').textContent = titles[page] || 'NEXORA';
  const oldComposer = document.querySelector('.main .composer');
  if (oldComposer) oldComposer.remove();
  view.innerHTML = '<p class="muted">…</p>';
  if (page === 'agents') return renderAgents();
  if (page === 'projects') return renderProjects();
  if (page === 'jobs') return renderJobs();
  if (page === 'plans') return renderPlans();
  if (page === 'settings') return renderSettings();
  if (page === 'assets') return renderAssets();
  if (page === 'tools') return renderTools();
  if (page === 'models') return renderModels();
  if (page === 'docs') return renderDocs();
}

async function toggleToolPicker() {
  const panel = $('tool-picker');
  if (!panel) return;
  if (!panel.classList.contains('hide')) { panel.classList.add('hide'); return; }
  const res = await api('/api/tools');
  const tools = (res.body && res.body.tools) || [];
  const selected = state.toolsSel || [];
  $('tool-picker-list').innerHTML = tools.map((t) => `<label class="chip" style="cursor:pointer">
    <input type="checkbox" ${selected.includes(t.name) ? 'checked' : ''} onchange="pickTool('${esc(t.name)}',this.checked)" style="width:auto;margin:0"> ${esc(t.name)}</label>`).join('')
    + `<button class="ghost" style="padding:4px 10px;font-size:11px" onclick="clearToolPick()">كل الأدوات</button>`;
  panel.classList.remove('hide');
}
function pickTool(name, on) {
  const set = new Set(state.toolsSel || []);
  if (on) set.add(name); else set.delete(name);
  state.toolsSel = set.size ? Array.from(set) : null;
  const btn = $('tools-btn');
  if (btn) btn.textContent = 'أدوات' + (state.toolsSel ? ' (' + state.toolsSel.length + ')' : '');
}
function clearToolPick() { state.toolsSel = null; toggleToolPicker(); toggleToolPicker(); }

async function toggleToolPickerPlaceholder() {}

async function renderAgents() {
  const res = await api('/api/agents');
  const agents = (res.body && res.body.agents) || [];
  $('view').innerHTML = `<div class="page">
    <div class="card glass"><b>الوكلاء المتخصصين (${agents.length})</b>
      <p class="muted">الموزّع بيقسّم المهمة على الوكلاء المناسبين ويجمع النتيجة.</p>
      <div class="grid" style="margin-top:10px">
        ${agents.map((a) => `<div class="stat"><b style="font-size:14px">${esc(a.name_ar)}</b><span>${esc(a.brief)}</span></div>`).join('')}
      </div>
      <div style="margin-top:14px"><input id="orch-input" placeholder="اكتب مهمة كبيرة والموزّع هيقسّمها"></div>
      <div class="row" style="margin-top:9px"><button onclick="runOrchestrator()" id="orch-btn">شغّل الوكلاء</button></div>
    </div>
    <div class="card glass"><b>النتيجة</b><div id="orch-out" class="muted">لسه مفيش تشغيل</div></div>
  </div>`;
}

async function runOrchestrator() {
  const text = ($('orch-input').value || '').trim();
  if (!text) return;
  $('orch-btn').disabled = true;
  $('orch-out').innerHTML = 'الوكلاء بيشتغلوا… يتيمهم دقيقة.';
  const res = await api('/api/orchestrate', { method: 'POST', body: { message: text } });
  $('orch-btn').disabled = false;
  if (!res.ok) { $('orch-out').textContent = reasonText(res.body && res.body.detail, res.status); return; }
  $('orch-out').innerHTML = `<div class="msg bot">${mdRender(res.body.reply || '')}</div>
    ${(res.body.steps || []).map((s) => `<div class="stat" style="margin-bottom:8px"><b style="font-size:13px">${esc(s.agent_name)}</b>
      <span>${esc(s.status)} · ${esc(s.text)}</span></div>`).join('')}`;
}

async function renderProjects() {
  const res = await api('/api/projects');
  const items = (res.body && res.body.projects) || [];
  $('view').innerHTML = `<div class="page">
    <div class="card glass"><b>مشاريعك</b>
      <div class="row" style="margin-top:9px"><input id="prj-name" placeholder="اسم المشروع" style="flex:1">
        <button onclick="createProject()">إنشاء</button></div>
      <div style="margin-top:12px">${items.map((p) => `<div class="stat" style="margin-bottom:8px">
        <b style="font-size:14px">${esc(p.name)}</b><span>${esc(p.kind)} · ${esc(p.files_count)} ملف</span>
        <div class="row" style="margin-top:7px">
          <button class="ghost" onclick="openProject('${esc(p.id)}')">فتح</button>
          <button class="ghost" onclick="downloadProject('${esc(p.id)}')">ZIP</button>
          <button class="ghost" onclick="previewProject('${esc(p.id)}')">معاينة برابط</button>
        </div></div>`).join('') || '<p class="muted">مفيش مشاريع لسه.</p>'}</div>
    </div><div id="prj-work"></div></div>`;
}

async function createProject() {
  const name = ($('prj-name').value || '').trim();
  if (!name) return;
  const res = await api('/api/projects', { method: 'POST', body: { name } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  renderProjects();
}

async function downloadProject(id) {
  const res = await fetch(API + '/api/projects/' + id + '/download', { headers: { 'Authorization': 'Bearer ' + state.token } });
  if (!res.ok) { alert('فشل التنزيل: ' + res.status); return; }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = id + '.zip'; a.click();
  URL.revokeObjectURL(url);
}

async function previewProject(id) {
  const res = await api('/api/projects/' + id + '/share', { method: 'POST' });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  const url = API + res.body.url;
  window.open(url, '_blank');
  prompt('رابط المعاينة (أي حد عنده الرابط يقدر يفتحه):', url);
}

async function openProject(id) {
  const res = await api('/api/projects/' + id);
  const project = res.body && res.body.project;
  if (!project) return;
  $('prj-work').innerHTML = `<div class="card glass"><b>${esc(project.name)}</b>
    <div class="row" style="margin-top:9px">
      <input id="file-path" placeholder="مسار الملف مثل main.py" style="flex:1">
      <button class="ghost" onclick="loadFile('${esc(id)}')">فتح</button>
      <button onclick="saveFile('${esc(id)}')">حفظ</button>
      <button class="ghost" onclick="runFile('${esc(id)}')">تشغيل</button>
      <button class="ghost" onclick="deleteFile('${esc(id)}')">حذف</button>
    </div>
    <div class="tag" style="margin-top:9px">${(project.files || []).map((f) => esc(f.path)).join(' · ') || 'مفيش ملفات'}</div>
    <textarea id="file-content" rows="12" placeholder="محتوى الملف…" style="margin-top:9px;font-family:monospace;direction:ltr"></textarea>
    <pre id="run-out" class="hide" style="direction:ltr;text-align:left"></pre></div>`;
}

async function loadFile(id) {
  const path = ($('file-path').value || '').trim();
  const res = await api('/api/projects/' + id + '/file?path=' + encodeURIComponent(path));
  if (!res.ok) { alert('مش موجود'); return; }
  $('file-content').value = res.body.content;
}
async function saveFile(id) {
  const path = ($('file-path').value || '').trim();
  if (!path) { alert('اكتب مسار الملف'); return; }
  const res = await api('/api/projects/' + id + '/file', { method: 'PUT', body: { path, content: $('file-content').value } });
  alert(res.ok ? 'اتحفظ' : reasonText(res.body && res.body.detail, res.status));
}
async function deleteFile(id) {
  const path = ($('file-path').value || '').trim();
  const res = await api('/api/projects/' + id + '/file?path=' + encodeURIComponent(path), { method: 'DELETE' });
  alert(res.ok ? 'اتحذف' : reasonText(res.body && res.body.detail, res.status));
}
async function runFile(id) {
  const path = ($('file-path').value || '').trim();
  const out = $('run-out');
  out.classList.remove('hide');
  out.textContent = 'بيتشغل في ساندبوكس خارجي…';
  const res = await api('/api/projects/' + id + '/run', { method: 'POST', body: { path } });
  if (!res.ok) { out.textContent = reasonText(res.body && res.body.detail, res.status); return; }
  out.textContent = 'المحرك: ' + res.body.engine + ' · ' + (res.body.ok ? 'نجح' : 'فشل') + ' · ' + res.body.elapsed_ms + 'ms\n\n'
    + (res.body.stdout || '') + (res.body.stderr ? '\n[stderr]\n' + res.body.stderr : '');
}

async function renderJobs() {
  const res = await api('/api/jobs');
  const items = (res.body && res.body.jobs) || [];
  $('view').innerHTML = `<div class="page">
    <div class="card glass"><b>مهمة في الخلفية</b>
      <p class="muted">بتتنفذ على مراحل وبتفضل محفوظة حتى لو السيرفر نام.</p>
      <input id="job-msg" placeholder="مثال: ابحث عن أفضل 3 أدوات مجانية لتحليل البيانات وقارنهم">
      <div class="row" style="margin-top:9px"><button onclick="createJob()">ابدأ المهمة</button></div>
    </div>
    <div class="card glass"><b>مهامك</b><div id="jobs-list">${items.map(jobCard).join('') || '<p class="muted">مفيش مهام</p>'}</div></div></div>`;
}

function jobCard(j) {
  const steps = (j.steps || []).map((s) => `<div class="tag">${s.status === 'done' ? '✅' : s.status === 'running' ? '⏳' : '•'} ${esc(s.agent_name || '')} ${esc(s.text)}</div>`).join('');
  return `<div class="stat" style="margin-bottom:9px"><b style="font-size:13px">${esc(j.title)}</b>
    <span>${esc(j.status)} · ${esc(j.progress || 0)}%</span>
    <div style="height:6px;background:rgba(255,255,255,.08);border-radius:999px;margin:7px 0;overflow:hidden">
      <i style="display:block;height:100%;width:${esc(j.progress || 0)}%;background:linear-gradient(90deg,var(--purple),var(--blue))"></i></div>
    ${steps}
    ${(j.status === 'running' || j.status === 'queued') ? `<div class="row" style="margin-top:6px"><button class="ghost" style="padding:4px 9px;font-size:11px" onclick="cancelJob('${esc(j.id)}')">إيقاف المهمة</button></div>` : ''}
    ${j.result ? `<details><summary class="tag">النتيجة</summary><div class="msg bot">${mdRender(j.result)}</div></details>` : ''}
    ${j.error ? `<div class="tag" style="color:var(--bad)">${esc(j.error)}</div>` : ''}</div>`;
}

async function cancelJob(id) {
  const res = await api('/api/jobs/' + id + '/cancel', { method: 'POST' });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  renderJobs();
}

async function createJob() {
  const message = ($('job-msg').value || '').trim();
  if (message.length < 3) return;
  const res = await api('/api/jobs', { method: 'POST', body: { message } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  const jobId = res.body.job.id;
  renderJobs();
  const timer = setInterval(async () => {
    const got = await api('/api/jobs/' + jobId);
    if (!got.ok) return;
    const job = got.body.job;
    const list = $('jobs-list');
    if (list) {
      const rest = await api('/api/jobs');
      const others = ((rest.body && rest.body.jobs) || []).filter((j) => j.id !== jobId);
      list.innerHTML = [jobCard(job)].concat(others.map(jobCard)).join('');
    }
    if (job.status === 'done' || job.status === 'failed') clearInterval(timer);
  }, 4000);
}

async function renderPlans() {
  const res = await api('/api/plans');
  const plans = (res.body && res.body.plans) || [];
  const cur = state.user.plan;
  $('view').innerHTML = `<div class="page">
    <div class="card glass"><b>الباقات</b>
      <p class="muted">الدفع يدوي: فودافون كاش أو USDT. تبعت الطلب والأدمن يفعّل الباقة بعد المراجعة.</p>
      <div class="grid" style="margin-top:12px">
        ${plans.map((p) => `<div class="stat" style="${p.id === cur ? 'border-color:rgba(139,92,246,.6)' : ''}">
          <b style="font-size:15px">${esc(p.name_ar)}</b>
          <div style="font-size:21px;font-weight:900;margin:4px 0">${p.price ? esc(p.price) + ' ' + esc(res.body.currency) : 'مجاني'}</div>
          <span>رسائل: ${p.daily_messages ? esc(p.daily_messages) + '/يوم' : 'غير محدود'}</span>
          <span>مهام: ${p.jobs_per_day ? esc(p.jobs_per_day) + '/يوم' : 'غير محدود'}</span>
          <span>مشاريع: ${p.projects ? esc(p.projects) : 'غير محدود'}</span>
          <span>تشغيل كود: ${p.sandbox_runs_per_day ? esc(p.sandbox_runs_per_day) + '/يوم' : 'غير محدود'}</span>
          ${p.id !== 'free' ? `<button style="margin-top:9px" onclick="pickPlan('${esc(p.id)}',${p.price})">اشترك</button>` : ''}
        </div>`).join('')}
      </div>
    </div>
    <div class="card glass"><b>طلب اشتراك</b>
      <div class="row" style="margin-top:9px">
        <select id="pay-method" style="width:auto">${(res.body.payment_methods || []).map((m) => `<option>${esc(m)}</option>`).join('')}</select>
        <input id="pay-amount" type="number" placeholder="المبلغ" style="width:130px">
        <input id="pay-note" placeholder="رقم المحفظة أو هاش التحويل" style="flex:1">
      </div>
      <div class="row" style="margin-top:9px"><button onclick="submitPayment()">إرسال الطلب</button></div>
      <p class="muted" id="pay-hint"></p>
    </div>
    <div class="card glass"><b>عندك كود تفعيل؟</b>
      <div class="row" style="margin-top:9px"><input id="coupon" placeholder="اكتب الكود" style="flex:1">
        <button onclick="redeemCoupon()">تفعيل</button></div>
      <p class="muted" id="coupon-hint"></p>
    </div></div>`;
}

function pickPlan(tier, price) {
  $('pay-amount').value = price;
  $('pay-hint').textContent = 'الباقة: ' + tier + ' — حوّل المبلغ ثم ابعت الطلب.';
}
async function submitPayment() {
  const res = await api('/api/payment/request', {
    method: 'POST',
    body: { user_id: state.user.id, method: $('pay-method').value, amount: Number($('pay-amount').value || 0), note: ($('pay-note').value || '').trim() },
  });
  $('pay-hint').textContent = res.ok ? 'الطلب اتبعت، استنى تفعيل الأدمن.' : reasonText(res.body && res.body.detail, res.status);
}

async function redeemCoupon() {
  const code = ($('coupon').value || '').trim();
  if (code.length < 3) { $('coupon-hint').textContent = 'اكتب الكود'; return; }
  const res = await api('/api/coupon/redeem', { method: 'POST', body: { code } });
  if (!res.ok) { $('coupon-hint').textContent = 'الكود مش صحيح أو مستخدم'; return; }
  state.user = res.body.plan;
  $('coupon-hint').textContent = 'اتفعّلت باقة ' + (res.body.plan.plan_name || res.body.tier) + ' لمدة ' + res.body.days + ' يوم';
  $('plan-chip').textContent = state.user.plan_name || state.user.plan;
}

async function renderSettings() {
  const mem = await api('/api/memory');
  const count = (mem.body && (mem.body.items || []).length) || 0;
  const me = await api('/api/auth/me');
  if (me.ok) state.user = me.body.user;
  $('view').innerHTML = `<div class="page">
    ${state.user.id.startsWith('guest-') ? `<div class="card glass"><b>احفظ حسابك</b>
      <p class="muted">انت داخل كزائر. اعمل حساب بكلمة سر وهتاخد محادثاتك ومشاريعك معاك.</p>
      <div class="row" style="margin-top:9px">
        <input id="up-id" placeholder="إيميل أو اسم مستخدم" style="flex:1">
        <input id="up-pass" type="password" placeholder="كلمة سر 8 حروف+" style="flex:1">
        <button onclick="upgradeAccount()">احفظ الحساب</button>
      </div><p class="muted" id="up-hint"></p></div>` : ''}
    <div class="card glass"><b>الحساب</b>
      <div class="grid" style="margin-top:9px">
        <div class="stat"><b style="font-size:14px">${esc(state.user.name)}</b><span>${esc(state.user.id)}</span></div>
        <div class="stat"><b style="font-size:14px">${esc(state.user.plan_name || state.user.plan)}</b><span>الباقة</span></div>
        <div class="stat"><b style="font-size:14px">${esc(state.user.used_today)}${state.user.daily_limit ? ' من ' + esc(state.user.daily_limit) : ''}</b><span>رسائل اليوم</span></div>
        <div class="stat"><b style="font-size:14px">${count}</b><span>عناصر ذاكرة</span></div>
      </div>
    </div>
    <div class="card glass"><b>الذاكرة (${count})</b>
      <p class="muted">NEXORA بيحفظ ملاحظاتك ليفتكرها بعدين. تقدر تضيف أو تحذف أي عنصر.</p>
      <div class="row" style="margin-top:9px"><input id="mem-text" placeholder="ملاحظة تحب NEXORA يفتكرها" style="flex:1">
        <button onclick="addMemory()">إضافة</button></div>
      <div style="margin-top:10px">
        ${((mem.body && mem.body.items) || []).map((item, index) => `<div class="stat" style="margin-bottom:8px;display:flex;justify-content:space-between;gap:8px;align-items:center">
          <span style="font-size:13px">${esc(item.text)}</span>
          <button class="ghost" style="padding:4px 9px;font-size:11px" onclick="deleteMemory(${index})">حذف</button></div>`).join('') || '<p class="muted">الذاكرة فاضية.</p>'}
      </div>
      <button class="ghost" style="margin-top:9px" onclick="clearMemory()">مسح كل الذاكرة</button></div>
    <div class="card glass"><b>الملفات والصور</b><p class="muted">كل ملف رفعته وكل صورة اتولدت.</p>
      <button class="ghost" onclick="renderPage('assets')">افتح</button></div>
    <div class="card glass"><b>حذف الحساب</b><p class="muted">بيمسح حسابك وبياناته نهائيًا.</p>
      <button class="ghost" onclick="deleteAccount()">حذف الحساب</button></div>
    <div class="card glass"><b>الصوت</b>
      <p class="muted">اختار صوت القراءة وسرعتها (بيتطبق على زر «سماع»).</p>
      <div class="row" style="margin-top:9px">
        <select id="voice-pick" style="flex:1">${voiceOptions().map((v) => `<option value="${esc(v.name)}" ${localStorage.getItem('nexora_voice') === v.name ? 'selected' : ''}>${esc(v.name)} — ${esc(v.lang)}</option>`).join('') || '<option value="">أصوات المتصفح الافتراضية</option>'}</select>
        <select id="rate-pick" style="width:auto">${[0.8, 1, 1.2, 1.5].map((r) => `<option value="${r}" ${String(localStorage.getItem('nexora_rate') || 1) === String(r) ? 'selected' : ''}>${r}x</option>`).join('')}</select>
        <button onclick="saveVoice()">حفظ</button>
      </div></div>
    <div class="card glass"><b>الدعم والبلاغات</b>
      <p class="muted">اكتب مشكلتك وأدمن NEXORA يرد عليك هنا.</p>
      <textarea id="ticket-text" rows="2" placeholder="اكتب مشكلتك…"></textarea>
      <div class="row" style="margin-top:8px"><button onclick="sendTicket()">إرسال</button></div>
      <div id="ticket-list" style="margin-top:10px">…</div></div>
    <div class="card glass"><b>تثبيت التطبيق</b><p class="muted">من المتصفح: قائمة ← «إضافة إلى الشاشة الرئيسية».</p>
      <p class="tag">${esc(API)}</p></div></div>`;
  loadTickets();
}

async function addMemory() {
  const text = ($('mem-text').value || '').trim();
  if (text.length < 2) return;
  const res = await api('/api/memory', { method: 'POST', body: { text } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  renderSettings();
}
async function deleteMemory(index) {
  const res = await api('/api/memory?index=' + index, { method: 'DELETE' });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  renderSettings();
}
function saveVoice() {
  localStorage.setItem('nexora_voice', $('voice-pick').value || '');
  localStorage.setItem('nexora_rate', $('rate-pick').value || '1');
  alert('اتحفظ — هيتطبق على زر سماع');
}

async function upgradeAccount() {
  const device_id = ($('up-id').value || '').trim();
  const password = $('up-pass').value || '';
  if (device_id.length < 3) { $('up-hint').textContent = 'اكتب إيميل أو اسم مستخدم'; return; }
  if (password.length < 8) { $('up-hint').textContent = 'كلمة السر لازم 8 حروف على الأقل'; return; }
  const res = await api('/api/auth/upgrade', { method: 'POST', body: { device_id, password } });
  if (!res.ok) { $('up-hint').textContent = reasonText(res.body && res.body.detail, res.status); return; }
  state.token = res.body.token;
  state.user = res.body.user;
  localStorage.setItem('nexora_token', state.token);
  $('up-hint').textContent = 'اتحفظ — محادثاتك (' + res.body.migrated.conversations + ') ومشاريعك (' + res.body.migrated.projects + ') معاك.';
  $('plan-chip').textContent = state.user.plan_name || state.user.plan;
  setTimeout(() => renderSettings(), 1200);
}

async function sendTicket() {
  const text = ($('ticket-text').value || '').trim();
  if (text.length < 3) return;
  const res = await api('/api/support', { method: 'POST', body: { text } });
  if (!res.ok) { alert(reasonText(res.body && res.body.detail, res.status)); return; }
  $('ticket-text').value = '';
  loadTickets();
}
async function loadTickets() {
  const res = await api('/api/support');
  const items = (res.body && res.body.tickets) || [];
  const box = $('ticket-list');
  if (!box) return;
  box.innerHTML = items.map((t) => `<div class="stat" style="margin-bottom:8px">
    <b style="font-size:13px">${esc(t.text)}</b>
    <span>${t.status === 'answered' ? '✅ ' + esc(t.reply) : '⏳ مستني رد'}</span>
    <div class="tag">${esc(t.at)}</div></div>`).join('') || '<p class="muted">مفيش بلاغات.</p>';
}

async function clearMemory() {
  if (!confirm('متأكد من مسح الذاكرة؟')) return;
  const res = await api('/api/memory/clear', { method: 'POST', body: { user_id: state.user.id } });
  alert(res.ok ? 'اتمسحت' : reasonText(res.body && res.body.detail, res.status));
  renderSettings();
}
async function deleteAccount() {
  if (!confirm('حذف الحساب نهائي؟')) return;
  const res = await api('/api/account/delete', { method: 'POST', body: { user_id: state.user.id } });
  if (res.ok) { localStorage.removeItem('nexora_token'); location.reload(); }
  else alert(reasonText(res.body && res.body.detail, res.status));
}

async function renderAssets() {
  const res = await api('/api/assets');
  const files = (res.body && res.body.files) || [];
  const images = (res.body && res.body.images) || [];
  $('view').innerHTML = `<div class="page">
    <div class="card glass"><b>الصور المولّدة (${images.length})</b>
      <div class="grid" style="margin-top:9px">
        ${images.map((i) => `<div class="stat"><img src="${API}/api/images/${encodeURIComponent(i.name)}" style="width:100%;border-radius:10px" loading="lazy"><div class="tag">${esc(i.at)}</div></div>`).join('') || '<p class="muted">مفيش صور — اطلب صورة من المحادثة.</p>'}
      </div></div>
    <div class="card glass"><b>الملفات المرفوعة (${files.length})</b>
      ${files.map((f) => `<div class="stat" style="margin-bottom:8px"><b style="font-size:13px">${esc(f.name)}</b><span>${esc(f.bytes)} بايت · ${esc(f.at)}</span></div>`).join('') || '<p class="muted">مفيش ملفات.</p>'}
    </div></div>`;
}

async function renderTools() {
  const res = await api('/api/tools');
  const tools = (res.body && res.body.tools) || [];
  $('view').innerHTML = `<div class="page"><div class="card glass"><b>الأدوات (${tools.length})</b>
    <p class="muted">أدوات حقيقية الوكيل بيستخدمها. الحساسة منها بتحتاج موافقة المالك.</p>
    <div class="grid" style="margin-top:10px">
      ${tools.map((t) => `<div class="stat"><b style="font-size:13px">${esc(t.name)}</b><span>${esc(t.description)}</span>
        ${t.sensitive ? '<span class="chip" style="margin-top:6px">تحتاج موافقة</span>' : ''}
        ${t.enabled === false ? '<span class="chip" style="margin-top:6px">مقفولة</span>' : ''}</div>`).join('')}
    </div></div></div>`;
}

async function renderDocs() {
  $('view').innerHTML = `<div class="page"><div class="card glass"><b>إنشاء مستند</b>
    <p class="muted">اكتب عنوان وسطور (أو صفوف CSV لو Excel) وحمّل الملف — ملفات حقيقية تفتح في Word وExcel.</p>
    <input id="doc-title" placeholder="عنوان المستند">
    <textarea id="doc-text" rows="8" placeholder="سطر لكل فقرة… أو للExcel: الاسم,المبلغ" style="margin-top:9px"></textarea>
    <div class="row" style="margin-top:9px">
      <button onclick="makeDoc('docx')">تحميل Word</button>
      <button class="ghost" onclick="makeDoc('xlsx')">تحميل Excel</button>
    </div>
    <p class="muted" id="doc-hint"></p></div></div>`;
}

async function makeDoc(kind) {
  const title = ($('doc-title').value || '').trim();
  const text = $('doc-text').value || '';
  if (!title && !text.trim()) { $('doc-hint').textContent = 'اكتب عنوان أو محتوى الأول'; return; }
  $('doc-hint').textContent = 'بيتبني…';
  const res = await fetch(API + '/api/docs/create', {
    method: 'POST',
    headers: Object.assign({'Content-Type':'application/json'}, state.token ? {'Authorization':'Bearer ' + state.token} : {}),
    body: JSON.stringify({ kind, title, text }),
  });
  if (!res.ok) {
    let detail = res.status;
    try { const body = await res.json(); detail = body.detail || detail; } catch (e) {}
    $('doc-hint').textContent = reasonText(detail, res.status);
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = kind === 'xlsx' ? 'nexora-sheet.xlsx' : 'nexora-document.docx';
  a.click();
  URL.revokeObjectURL(url);
  $('doc-hint').textContent = 'اتحمّل — افتحه من التنزيلات.';
}

async function renderModels() {
  const res = await api('/api/models');
  const models = (res.body && res.body.models) || [];
  $('view').innerHTML = `<div class="page"><div class="card glass"><b>النماذج والمزوّدين</b>
    <p class="muted">الافتراضي: ${esc(res.body.default)} · الوضع: ${esc(res.body.mode)}</p>
    <div class="grid" style="margin-top:10px">
      ${models.map((m) => `<div class="stat"><b style="font-size:13px">${esc(m.name)}</b>
        <span>${m.ready ? '✅ جاهز' : '— مش متظبط'}${m.free ? ' · مجاني' : ''}${m.keyless ? ' · بدون مفتاح' : ''}</span>
        <div class="tag">${(m.models || []).slice(0, 3).map(esc).join(' · ')}</div></div>`).join('') || '<p class="muted">لا يوجد</p>'}
    </div></div></div>`;
}

/* ----------------------------------------------------------------- pwa */
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
}

boot();
</script>
</body>
</html>
"""
