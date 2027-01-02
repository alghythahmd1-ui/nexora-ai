"""The NEXORA web app: the whole product in one page, served by the same API."""
from __future__ import annotations

WEBAPP_HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NEXORA AI — YOUR AI AGENT</title>
<style>
  :root {
    --bg:#05060B; --bg2:#0A0D16; --card:#0F1320; --line:#1C2336;
    --purple:#8B5CF6; --purple2:#A78BFA; --blue:#38BDF8; --sky:#7DD3FC;
    --text:#E8EEF9; --muted:#8A96AC; --ok:#34D399; --bad:#F87171;
  }
  * { box-sizing:border-box; }
  body { margin:0; font-family:'Segoe UI',Tahoma,system-ui,sans-serif; background:
    radial-gradient(1200px 600px at 90% -10%, rgba(139,92,246,.20), transparent 60%),
    radial-gradient(900px 500px at 0% 0%, rgba(56,189,248,.14), transparent 55%), var(--bg);
    color:var(--text); min-height:100vh; }
  a { color:var(--sky); }
  button { font-family:inherit; cursor:pointer; border:0; border-radius:12px; padding:10px 16px;
    background:linear-gradient(135deg,var(--purple),var(--blue)); color:#05060B; font-weight:700; }
  button.ghost { background:#131A29; color:var(--text); border:1px solid var(--line); font-weight:600; }
  button:disabled { opacity:.5; cursor:not-allowed; }
  input, textarea, select { font-family:inherit; background:#0B0F19; color:var(--text);
    border:1px solid var(--line); border-radius:10px; padding:10px 12px; width:100%; }
  .layout { display:flex; min-height:100vh; }
  .side { width:250px; flex:0 0 250px; border-left:1px solid var(--line); padding:16px 12px;
    background:linear-gradient(180deg, rgba(15,19,32,.95), rgba(5,6,11,.95)); }
  .brand { font-weight:800; letter-spacing:.5px; font-size:19px;
    background:linear-gradient(90deg,var(--purple2),var(--sky)); -webkit-background-clip:text; background-clip:text; color:transparent; }
  .brand small { display:block; font-size:10px; letter-spacing:2px; color:var(--muted); -webkit-text-fill-color:var(--muted); }
  .nav { display:flex; flex-direction:column; gap:4px; margin-top:18px; }
  .nav button { background:transparent; color:var(--muted); text-align:right; font-weight:600; padding:10px 12px; }
  .nav button.active { background:#141B2C; color:var(--text); box-shadow:inset 3px 0 0 var(--purple); }
  .main { flex:1; padding:20px; max-width:1100px; }
  .card { background:linear-gradient(180deg, rgba(15,19,32,.92), rgba(10,13,22,.92));
    border:1px solid var(--line); border-radius:16px; padding:16px; margin-bottom:14px; }
  .row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; }
  .stat { background:#0B0F19; border:1px solid var(--line); border-radius:12px; padding:12px; }
  .stat b { display:block; font-size:22px; }
  .stat span { color:var(--muted); font-size:12px; }
  .muted { color:var(--muted); font-size:13px; }
  .msg { padding:12px 14px; border-radius:14px; margin-bottom:10px; line-height:1.7; }
  .msg .txt { white-space:pre-wrap; }
  .msg.user { background:#141B2C; border:1px solid var(--line); }
  .msg.bot { background:linear-gradient(135deg, rgba(139,92,246,.12), rgba(56,189,248,.08)); border:1px solid #23304a; }
  .chip { display:inline-block; font-size:11px; padding:3px 8px; border-radius:999px;
    background:#141B2C; border:1px solid var(--line); color:var(--muted); margin:2px; }
  .composer { position:sticky; bottom:0; background:linear-gradient(0deg, var(--bg) 70%, transparent); padding-top:10px; }
  .composer .box { display:flex; gap:8px; align-items:flex-end; background:var(--card); border:1px solid var(--line); border-radius:16px; padding:10px; }
  .composer textarea { border:0; background:transparent; resize:none; max-height:140px; }
  .item { border:1px solid var(--line); border-radius:12px; padding:10px 12px; margin-bottom:8px; background:#0B0F19; }
  .item b { font-weight:700; }
  .prog { height:8px; background:#0B0F19; border-radius:999px; overflow:hidden; border:1px solid var(--line); }
  .prog i { display:block; height:100%; background:linear-gradient(90deg,var(--purple),var(--blue)); }
  .hide { display:none !important; }
  .login { max-width:420px; margin:12vh auto; }
  pre { white-space:pre-wrap; word-break:break-word; background:#080B13; border:1px solid var(--line); border-radius:10px; padding:10px; }
  .tag { font-size:11px; color:var(--muted); }
  @media (max-width:820px) {
    .layout { flex-direction:column; }
    .side { width:auto; flex:none; border-left:0; border-bottom:1px solid var(--line); }
    .nav { flex-direction:row; overflow-x:auto; }
    .main { padding:12px; }
  }
</style>
</head>
<body>
<div id="auth" class="login card hide">
  <div class="brand">NEXORA AI <small>YOUR AI AGENT</small></div>
  <p class="muted" id="auth-hint">سجّل دخولك أو اعمل حساب جديد.</p>
  <div style="display:grid;gap:8px;margin-top:10px">
    <input id="auth-email" placeholder="الإيميل أو اسم المستخدم" autocomplete="username">
    <input id="auth-pass" type="password" placeholder="كلمة السر (8 حروف على الأقل)" autocomplete="current-password">
    <div class="row">
      <button onclick="doAuth('login')">دخول</button>
      <button class="ghost" onclick="doAuth('register')">حساب جديد</button>
    </div>
  </div>
</div>

<div id="app" class="layout hide">
  <aside class="side">
    <div class="brand">NEXORA AI <small>YOUR AI AGENT</small></div>
    <div class="nav" id="nav"></div>
    <div style="margin-top:18px" class="muted" id="side-user"></div>
  </aside>
  <main class="main" id="main"></main>
</div>

<script>
const API = location.origin;
const state = {
  token: localStorage.getItem('nexora_token') || '',
  user: null,
  page: 'home',
  chats: JSON.parse(localStorage.getItem('nexora_chats') || '[]'),
  activeChat: 0,
  plan: null,
};

const PAGES = [
  ['home', 'الرئيسية'],
  ['chat', 'المحادثة'],
  ['agents', 'الوكلاء'],
  ['projects', 'المشاريع'],
  ['jobs', 'المهام'],
  ['assets', 'الملفات والصور'],
  ['tools', 'الأدوات'],
  ['models', 'النماذج'],
  ['plans', 'الباقات'],
  ['notifications', 'الإشعارات'],
  ['settings', 'الإعدادات'],
];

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
  const res = await fetch(API + path, opts);
  let body = null;
  try { body = await res.json(); } catch (e) { body = null; }
  return { ok: res.ok, status: res.status, body: body };
}

function saveChats() { localStorage.setItem('nexora_chats', JSON.stringify(state.chats.slice(0, 40))); }

function reasonText(detail, status) {
  if (Array.isArray(detail)) {
    const first = detail[0] || {};
    const field = (first.loc || []).slice(-1)[0] || '';
    if (field === 'password') return 'كلمة السر لازم 8 حروف على الأقل';
    return first.msg || 'البيانات مش مكتملة';
  }
  const map = {
    unknown_user: 'مفيش حساب بالاسم ده — اضغط «حساب جديد» الأول',
    email_taken: 'الاسم/الإيميل ده مستخدم بالفعل — سجّل دخول أو استخدم إيميل تاني',
    email_invalid: 'صيغة الإيميل مش صح — مثال: name@example.com',
    server_error: 'الخادم مشغول دلوقتي — استنى ثانية وجرب تاني',
    no_password: 'الحساب ده ملوش كلمة سر — اعمل حساب جديد بنفس الاسم',
    bad_password: 'كلمة السر غلط',
    locked: 'الحساب مقفول 10 دقايق بعد محاولات دخول كتير',
    rate_limited: 'محاولات كتير من نفس الشبكة — استنى دقيقة وجرب',
    token_required: 'لازم تسجل دخول تاني',
    account_disabled: 'الحساب موقوف — كلم الدعم',
  };
  if (typeof detail === 'string') return map[detail] || detail;
  return status ? ('خطأ رقم ' + status) : 'حصل خطأ غير متوقع';
}

function doAuth(kind) {
  const device_id = $('auth-email').value.trim();
  const password = $('auth-pass').value;
  if (!device_id) { $('auth-hint').textContent = 'اكتب الإيميل أو اسم المستخدم'; return; }
  if (device_id.includes('@') && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(device_id)) {
    $('auth-hint').textContent = 'صيغة الإيميل مش صح — مثال: name@example.com';
    return;
  }
  if (!device_id.includes('@') && device_id.length < 3) {
    $('auth-hint').textContent = 'اسم المستخدم لازم 3 حروف على الأقل';
    return;
  }
  if (password.length < 8) { $('auth-hint').textContent = 'كلمة السر لازم 8 حروف على الأقل'; return; }
  $('auth-hint').textContent = 'بنتأكد…';
  api('/api/auth/' + kind, { method: 'POST', body: { device_id, password, name: device_id.split('@')[0] } })
    .catch(() => ({ ok: false, status: 0, body: null }))
    .then((res) => {
      if (res.status === 0) { $('auth-hint').textContent = 'الخادم مشغول أو النت واقف — استنى ثانية وجرب تاني'; return; }
      if (!res.ok) { $('auth-hint').textContent = 'فشل: ' + reasonText(res.body && res.body.detail, res.status); return; }
      state.token = res.body.token;
      state.user = res.body.user;
      localStorage.setItem('nexora_token', state.token);
      boot();
    });
}

async function loadMe() {
  if (!state.token) return false;
  const res = await api('/api/auth/me');
  if (res.ok && res.body && res.body.user) { state.user = res.body.user; return true; }
  return false;
}

async function boot() {
  if (!state.token) { $('auth').classList.remove('hide'); $('app').classList.add('hide'); return; }
  const userRes = await api('/api/auth/me');
  if (userRes.ok && userRes.body && userRes.body.user) {
    state.user = userRes.body.user;
  } else {
    localStorage.removeItem('nexora_token');
    state.token = '';
    $('auth').classList.remove('hide');
    $('app').classList.add('hide');
    return;
  }
  $('auth').classList.add('hide');
  $('app').classList.remove('hide');
  $('side-user').innerHTML = esc(state.user.name) + '<br><span class="tag">' + esc(state.user.plan_name || state.user.plan) + '</span>';
  renderNav();
  go(state.page);
}

function renderNav() {
  $('nav').innerHTML = PAGES.map(([id, label]) =>
    `<button class="${state.page === id ? 'active' : ''}" onclick="go('${id}')">${label}</button>`).join('')
    + `<button onclick="logout()">خروج</button>`;
}

function logout() {
  localStorage.removeItem('nexora_token');
  state.token = ''; state.user = null;
  location.reload();
}

function go(page) {
  state.page = page;
  renderNav();
  const views = { home: viewHome, chat: viewChat, agents: viewAgents, projects: viewProjects,
                  jobs: viewJobs, plans: viewPlans, notifications: viewNotifications, settings: viewSettings,
                  assets: viewAssets, tools: viewTools, models: viewModels };
  (views[page] || viewHome)();
}

/* ------------------------------------------------------------------ home */
async function viewHome() {
  const m = $('main');
  m.innerHTML = `<div class="card"><b>أهلاً ${esc(state.user.name)}</b>
    <p class="muted">NEXORA AI — وكيل ذكي بأدوات حقيقية ووكلاء متخصصين ومشاريع وساندبوكس.</p>
    <div class="grid" style="margin-top:10px">
      <div class="stat"><b>${esc(state.user.plan_name || state.user.plan)}</b><span>باقتك</span></div>
      <div class="stat"><b>${esc(state.user.used_today)}${state.user.daily_limit ? ' من ' + esc(state.user.daily_limit) : ''}</b><span>رسائل اليوم</span></div>
      <div class="stat"><b>${esc((state.user.limits || {}).projects ?? '—')}</b><span>حد المشاريع</span></div>
      <div class="stat"><b>${esc((state.user.limits || {}).agents ?? '—')}</b><span>وكلاء متاحين</span></div>
    </div></div>
    <div class="card"><b>ابدأ بسرعة</b><div class="row" style="margin-top:8px">
      <button onclick="go('chat')">محادثة جديدة</button>
      <button class="ghost" onclick="go('projects')">مشروع جديد</button>
      <button class="ghost" onclick="go('jobs')">مهمة في الخلفية</button>
      <button class="ghost" onclick="go('plans')">الباقات</button>
    </div></div>
    <div class="card"><b>آخر الإشعارات</b><div id="home-notes" class="muted">…</div></div>`;
  const res = await api('/api/notifications');
  const items = (res.body && res.body.notifications) || [];
  $('home-notes').innerHTML = items.length
    ? items.slice(0, 5).map((n) => `<div class="item">${esc(n.text)}<div class="tag">${esc(n.at)}</div></div>`).join('')
    : 'لا يوجد إشعارات';
}

/* ------------------------------------------------------------------ chat */
function newChat() {
  state.chats.unshift({ id: Date.now(), title: 'محادثة جديدة', messages: [] });
  state.activeChat = 0;
  saveChats();
  viewChat();
}

function viewChat() {
  if (!state.chats.length) { state.chats.push({ id: Date.now(), title: 'محادثة جديدة', messages: [] }); saveChats(); }
  const chat = state.chats[state.activeChat];
  $('main').innerHTML = `
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <div class="row">
        <button class="ghost" onclick="newChat()">+ محادثة</button>
        <select style="width:auto" onchange="state.activeChat=Number(this.value);viewChat()">
          ${state.chats.map((c, i) => `<option value="${i}" ${i === state.activeChat ? 'selected' : ''}>${esc(c.title.slice(0, 40))}</option>`).join('')}
        </select>
      </div>
      <div class="row">
        <button class="ghost" onclick="toggleMic()" id="mic-btn">🎤 صوت</button>
        <button class="ghost" onclick="speakLast()">🔊 اسمع</button>
      </div>
    </div>
    <div id="chat-log">${chat.messages.map(renderMsg).join('') || '<p class="muted">اكتب أي حاجة: بحث، كود، صورة، تحليل، خطة…</p>'}</div>
    <div class="composer"><div class="box">
      <textarea id="input" rows="1" placeholder="اكتب رسالتك…" oninput="autoGrow(this)"
        onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendChat();}"></textarea>
      <input type="file" id="file" class="hide" onchange="attachFile(this)">
      <button class="ghost" onclick="document.getElementById('file').click()">📎</button>
      <button onclick="sendChat()" id="send-btn">إرسال</button>
    </div><div class="tag" id="chat-hint"></div></div>`;
  scrollLog();
}

function renderMsg(m) {
  if (m.role === 'user') return `<div class="msg user"><span class="txt">${esc(m.text)}</span></div>`;
  const chips = (m.tools || []).map((t) => `<span class="chip">${esc(t)}</span>`).join('');
  const srcs = (m.sources || []).map((s) => `<div><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a></div>`).join('');
  const imgs = (m.images || []).map((n) => `<img src="${API}/api/images/${encodeURIComponent(n)}" style="max-width:260px;border-radius:12px;margin-top:8px">`).join('');
  return `<div class="msg bot"><span class="txt">${esc(m.text)}</span>${chips ? '<div style="margin-top:8px">' + chips + '</div>' : ''}
    ${srcs ? '<div style="margin-top:8px">' + srcs + '</div>' : ''}${imgs}
    <div class="row" style="margin-top:8px"><button class="ghost" onclick="copyMsg(${m.id})">نسخ</button></div></div>`;
}

function scrollLog() { const el = $('chat-log'); if (el) window.scrollTo(0, document.body.scrollHeight); }
function autoGrow(el) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 140) + 'px'; }
function copyMsg(id) {
  const chat = state.chats[state.activeChat];
  const msg = chat.messages.find((m) => m.id === id);
  if (msg) navigator.clipboard.writeText(msg.text);
}

let attached = null;
function attachFile(input) {
  const file = input.files && input.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async () => {
    const base64 = String(reader.result).split(',')[1] || '';
    $('chat-hint').textContent = 'بقرأ الملف…';
    const res = await api('/api/files/upload', { method: 'POST', body: { name: file.name, mime: file.type || 'application/octet-stream', data: base64 } });
    if (res.ok && res.body) {
      attached = { name: file.name, text: res.body.text || '' };
      $('chat-hint').textContent = 'الملف اترفع: ' + file.name + ' (' + (res.body.chars || 0) + ' حرف)';
    } else {
      $('chat-hint').textContent = 'فشل رفع الملف: ' + res.status;
    }
  };
  reader.readAsDataURL(file);
}

async function sendChat() {
  const box = $('input');
  let text = (box.value || '').trim();
  if (!text && !attached) return;
  const chat = state.chats[state.activeChat];
  if (attached && attached.text) text = text + '\n\n[محتوى الملف ' + attached.name + ']\n' + attached.text.slice(0, 6000);
  const userMsg = { id: Date.now(), role: 'user', text: box.value.trim() || ('ملف: ' + (attached ? attached.name : '')) };
  chat.messages.push(userMsg);
  if (chat.title === 'محادثة جديدة') chat.title = userMsg.text.slice(0, 40);
  const botMsg = { id: Date.now() + 1, role: 'bot', text: '', tools: [], sources: [] };
  chat.messages.push(botMsg);
  attached = null;
  box.value = '';
  saveChats();
  viewChat();
  $('send-btn').disabled = true;
  $('chat-hint').textContent = 'NEXORA بيفكر…';

  const history = chat.messages.slice(-20).map((m) => ({ role: m.role === 'user' ? 'user' : 'assistant', content: m.text }));
  try {
    const res = await fetch(API + '/api/agent/stream', {
      method: 'POST',
      headers: Object.assign({ 'Content-Type': 'application/json' }, state.token ? { 'Authorization': 'Bearer ' + state.token } : {}),
      body: JSON.stringify({ message: text, history }),
    });
    if (res.status === 402) {
      botMsg.text = 'وصلت لحد رسايل باقتك اليومية. اشترك من صفحة الباقات عشان تكمل.';
      saveChats(); viewChat(); return;
    }
    if (!res.ok || !res.body) {
      botMsg.text = 'حصل خطأ في الاتصال بالخادم (' + res.status + ').';
      saveChats(); viewChat(); return;
    }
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
        if (payload.delta) { botMsg.text += payload.delta; refreshLast(botMsg); }
        if (payload.meta) { botMsg.tools = payload.meta.tools || []; botMsg.model = payload.meta.model; }
        if (payload.done) { botMsg.sources = payload.sources || []; botMsg.steps = payload.steps || []; }
        if (payload.error) { botMsg.text += '\n[تعذر إكمال الرد]'; }
      }
    }
  } catch (e) {
    botMsg.text += '\n[انقطع الاتصال]';
  }
  saveChats();
  refreshLast(botMsg);
  $('send-btn').disabled = false;
  $('chat-hint').textContent = botMsg.model ? ('الموديل: ' + botMsg.model) : '';
}

function refreshLast(botMsg) {
  const log = $('chat-log');
  if (!log) return;
  const chat = state.chats[state.activeChat];
  log.innerHTML = chat.messages.map(renderMsg).join('');
  scrollLog();
}

/* voice: browser speech recognition + speech synthesis (works offline, no paid API) */
let recognition = null;
function toggleMic() {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) { $('chat-hint').textContent = 'المتصفح ده مش بيدعم تحويل الصوت لنص'; return; }
  if (recognition) { recognition.stop(); recognition = null; $('mic-btn').textContent = '🎤 صوت'; return; }
  recognition = new Rec();
  recognition.lang = 'ar-EG';
  recognition.interimResults = true;
  recognition.onresult = (event) => {
    let text = '';
    for (let i = event.resultIndex; i < event.results.length; i++) text += event.results[i][0].transcript;
    $('input').value = text;
  };
  recognition.onend = () => { recognition = null; const b = $('mic-btn'); if (b) b.textContent = '🎤 صوت'; };
  recognition.start();
  $('mic-btn').textContent = '⏹ إيقاف';
}

function speakLast() {
  const chat = state.chats[state.activeChat];
  const bot = [...chat.messages].reverse().find((m) => m.role === 'bot' && m.text);
  if (!bot) return;
  const utter = new SpeechSynthesisUtterance(bot.text.slice(0, 3000));
  utter.lang = 'ar-EG';
  speechSynthesis.speak(utter);
}

/* ---------------------------------------------------------------- agents */
async function viewAgents() {
  const res = await api('/api/agents');
  const agents = (res.body && res.body.agents) || [];
  $('main').innerHTML = `
    <div class="card"><b>الوكلاء المتخصصين (${agents.length})</b>
      <p class="muted">الموزّع بيختار الوكلاء المناسبين ويقسّم المهمة عليهم ويجمع النتيجة.</p>
      <div class="grid" style="margin-top:8px">
        ${agents.map((a) => `<div class="stat"><b style="font-size:15px">${esc(a.name_ar)}</b><span>${esc(a.brief)}</span></div>`).join('')}
      </div>
      <div style="margin-top:12px"><input id="orch-input" placeholder="اكتب مهمة كبيرة والموزّع هيقسّمها">
      <div class="row" style="margin-top:8px"><button onclick="runOrchestrator()" id="orch-btn">شغّل الوكلاء</button></div></div>
    </div>
    <div class="card"><b>النتيجة</b><div id="orch-out" class="muted">لسه مفيش تشغيل</div></div>`;
}

async function runOrchestrator() {
  const text = $('orch-input').value.trim();
  if (!text) return;
  $('orch-btn').disabled = true;
  $('orch-out').innerHTML = 'الوكلاء بيشتغلوا… ممكن ياخدوا لحد دقيقة.';
  const res = await api('/api/orchestrate', { method: 'POST', body: { message: text } });
  $('orch-btn').disabled = false;
  if (!res.ok) { $('orch-out').textContent = 'فشل: ' + res.status + ' ' + ((res.body && res.body.detail) || ''); return; }
  const d = res.body;
  $('orch-out').innerHTML = `<div class="msg bot">${esc(d.reply || '')}</div>
    <div>${(d.steps || []).map((s) => `<div class="item"><b>${esc(s.agent_name)}</b> <span class="chip">${esc(s.status)}</span>
      <div class="muted">${esc(s.text)}</div></div>`).join('')}</div>`;
}

/* -------------------------------------------------------------- projects */
async function viewProjects() {
  const res = await api('/api/projects');
  const items = (res.body && res.body.projects) || [];
  $('main').innerHTML = `
    <div class="card"><b>مشاريعك</b>
      <div class="row" style="margin-top:8px">
        <input id="prj-name" placeholder="اسم المشروع" style="flex:1">
        <button onclick="createProject()">إنشاء</button>
      </div>
      <div id="prj-list" style="margin-top:10px">${items.length ? items.map((p) => `
        <div class="item"><b>${esc(p.name)}</b> <span class="tag">${esc(p.kind)} · ${esc(p.files_count)} ملف</span>
        <div class="row" style="margin-top:6px">
          <button class="ghost" onclick="openProject('${esc(p.id)}','${esc(p.name)}')">فتح</button>
          <a class="tag" href="${API}/api/projects/${esc(p.id)}/download" onclick="downloadWithAuth(event,'${esc(p.id)}')">تنزيل ZIP</a>
        </div></div>`).join('') : '<p class="muted">مفيش مشاريع لسه.</p>'}</div>
    </div>
    <div id="prj-workspace"></div>`;
}

async function downloadWithAuth(event, id) {
  event.preventDefault();
  const res = await fetch(API + '/api/projects/' + id + '/download', { headers: { 'Authorization': 'Bearer ' + state.token } });
  if (!res.ok) { alert('فشل التنزيل: ' + res.status); return; }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = id + '.zip'; a.click();
  URL.revokeObjectURL(url);
}

async function createProject() {
  const name = $('prj-name').value.trim();
  if (!name) return;
  const res = await api('/api/projects', { method: 'POST', body: { name } });
  if (!res.ok) { alert('فشل: ' + res.status + ' ' + ((res.body && res.body.detail) || '')); return; }
  viewProjects();
}

async function openProject(id, name) {
  const res = await api('/api/projects/' + id);
  const project = res.body && res.body.project;
  if (!project) { alert('المشروع مش موجود'); return; }
  $('prj-workspace').innerHTML = `
    <div class="card"><b>${esc(project.name)}</b>
      <div class="row" style="margin-top:8px">
        <input id="file-path" placeholder="مسار الملف مثل main.py" style="flex:1">
        <button class="ghost" onclick="loadFile('${esc(id)}')">فتح</button>
        <button onclick="saveFile('${esc(id)}')">حفظ</button>
        <button class="ghost" onclick="runFile('${esc(id)}')">تشغيل</button>
        <button class="ghost" onclick="deleteFile('${esc(id)}')">حذف</button>
      </div>
      <div class="tag" style="margin-top:8px">${(project.files || []).map((f) => esc(f.path) + ' (' + esc(f.size) + ')').join(' · ') || 'مفيش ملفات'}</div>
      <textarea id="file-content" rows="12" placeholder="محتوى الملف…" style="margin-top:8px"></textarea>
      <pre id="run-out" class="hide"></pre>
    </div>`;
}

async function loadFile(id) {
  const path = $('file-path').value.trim();
  const res = await api('/api/projects/' + id + '/file?path=' + encodeURIComponent(path));
  if (!res.ok) { alert('مش موجود'); return; }
  $('file-content').value = res.body.content;
}

async function saveFile(id) {
  const path = $('file-path').value.trim();
  const content = $('file-content').value;
  if (!path) { alert('اكتب مسار الملف'); return; }
  const res = await api('/api/projects/' + id + '/file', { method: 'PUT', body: { path, content } });
  if (!res.ok) { alert('فشل الحفظ: ' + res.status + ' ' + ((res.body && res.body.detail) || '')); return; }
  alert('اتحفظ');
}

async function deleteFile(id) {
  const path = $('file-path').value.trim();
  const res = await api('/api/projects/' + id + '/file?path=' + encodeURIComponent(path), { method: 'DELETE' });
  alert(res.ok ? 'اتحذف' : 'فشل: ' + res.status);
}

async function runFile(id) {
  const path = $('file-path').value.trim();
  const out = $('run-out');
  out.classList.remove('hide');
  out.textContent = 'بيتشغل في ساندبوكس خارجي…';
  const res = await api('/api/projects/' + id + '/run', { method: 'POST', body: { path } });
  if (!res.ok) { out.textContent = 'فشل: ' + res.status + ' ' + ((res.body && res.body.detail) || ''); return; }
  const d = res.body;
  out.textContent = 'المحرك: ' + d.engine + ' · الحالة: ' + (d.ok ? 'نجح' : 'فشل') + ' · ' + d.elapsed_ms + 'ms\n\n'
    + (d.stdout || '') + (d.stderr ? '\n[stderr]\n' + d.stderr : '');
}

/* ------------------------------------------------------------------ jobs */
async function viewJobs() {
  const res = await api('/api/jobs');
  const items = (res.body && res.body.jobs) || [];
  $('main').innerHTML = `
    <div class="card"><b>مهمة في الخلفية</b>
      <p class="muted">المهمة بتتنفذ على مراحل وبتفضل محفوظة حتى لو السيرفر نام.</p>
      <input id="job-msg" placeholder="مثال: ابحث عن أفضل 3 مضادات حيوية طبيعية وقارنهم">
      <div class="row" style="margin-top:8px"><button onclick="createJob()">ابدأ المهمة</button></div>
    </div>
    <div class="card"><b>مهامك</b><div id="jobs-list">${items.map(jobCard).join('') || '<p class="muted">مفيش مهام</p>'}</div></div>`;
}

function jobCard(j) {
  const steps = (j.steps || []).map((s) => `<div class="tag">${s.status === 'done' ? '✅' : s.status === 'running' ? '⏳' : '•'} ${esc(s.agent_name ? s.agent_name + ': ' : '')}${esc(s.text)}</div>`).join('');
  return `<div class="item"><b>${esc(j.title)}</b> <span class="chip">${esc(j.status)}</span>
    <div class="prog" style="margin:6px 0"><i style="width:${esc(j.progress || 0)}%"></i></div>${steps}
    ${j.result ? `<details><summary class="tag">النتيجة</summary><div class="msg bot">${esc(j.result)}</div></details>` : ''}
    ${j.error ? `<div class="tag" style="color:var(--bad)">${esc(j.error)}</div>` : ''}</div>`;
}

async function createJob() {
  const message = $('job-msg').value.trim();
  if (message.length < 3) return;
  const res = await api('/api/jobs', { method: 'POST', body: { message } });
  if (!res.ok) { alert('فشل: ' + res.status + ' ' + ((res.body && res.body.detail) || '')); return; }
  const jobId = res.body.job.id;
  viewJobs();
  const timer = setInterval(async () => {
    const got = await api('/api/jobs/' + jobId);
    if (!got.ok) return;
    const job = got.body.job;
    const list = $('jobs-list');
    if (list) {
      const cards = [jobCard(job)];
      const res2 = await api('/api/jobs');
      const others = ((res2.body && res2.body.jobs) || []).filter((j) => j.id !== jobId);
      list.innerHTML = cards.concat(others.map(jobCard)).join('');
    }
    if (job.status === 'done' || job.status === 'failed') clearInterval(timer);
  }, 4000);
}

/* ---------------------------------------------------------------- assets */
async function viewAssets() {
  const res = await api('/api/assets');
  const d = (res.body || {});
  const files = d.files || [];
  const images = d.images || [];
  $('main').innerHTML = `
    <div class="card"><b>الصور المولّدة (${images.length})</b>
      <div class="grid" style="margin-top:8px">
        ${images.length ? images.map((i) => `<div class="stat">
          <img src="${API}/api/images/${encodeURIComponent(i.name)}" style="width:100%;border-radius:10px" loading="lazy">
          <div class="tag">${esc(i.at)}</div></div>`).join('') : '<p class="muted">مفيش صور لسه — اطلب صورة من المحادثة.</p>'}
      </div></div>
    <div class="card"><b>الملفات المرفوعة (${files.length})</b>
      ${files.length ? files.map((f) => `<div class="item"><b>${esc(f.name)}</b>
        <span class="tag">${esc(f.bytes)} بايت · ${esc(f.mime || '')} · ${esc(f.at)}</span></div>`).join('') : '<p class="muted">مفيش ملفات.</p>'}
    </div>`;
}

/* ----------------------------------------------------------------- tools */
async function viewTools() {
  const res = await api('/api/tools');
  const tools = (res.body && res.body.tools) || [];
  $('main').innerHTML = `<div class="card"><b>الأدوات (${tools.length})</b>
    <p class="muted">دي الأدوات الحقيقية اللي الوكيل بيستخدمها. الأدوات الحساسة بتحتاج موافقة المالك قبل التنفيذ.</p>
    <div class="grid" style="margin-top:10px">
      ${tools.map((t) => `<div class="stat"><b style="font-size:14px">${esc(t.name)}</b>
        <span>${esc(t.description)}</span>
        ${t.sensitive ? '<span class="chip" style="margin-top:6px">تحتاج موافقة</span>' : ''}
        ${t.enabled === false ? '<span class="chip" style="margin-top:6px">مقفولة</span>' : ''}</div>`).join('')}
    </div></div>`;
}

/* ---------------------------------------------------------------- models */
async function viewModels() {
  const res = await api('/api/models');
  const d = (res.body || {});
  const models = d.models || [];
  $('main').innerHTML = `<div class="card"><b>النماذج والمزوّدين</b>
    <p class="muted">الافتراضي: ${esc(d.default)} · الوضع: ${esc(d.mode)}</p>
    <div class="grid" style="margin-top:10px">
      ${models.map((m) => `<div class="stat"><b style="font-size:14px">${esc(m.name)}</b>
        <span>${m.ready ? '✅ جاهز' : '— مش متظبط'}</span></div>`).join('') || '<p class="muted">لا يوجد</p>'}
    </div></div>`;
}

/* ----------------------------------------------------------------- plans */
async function viewPlans() {
  const res = await api('/api/plans');
  const plans = (res.body && res.body.plans) || [];
  const cur = state.user.plan;
  $('main').innerHTML = `
    <div class="card"><b>الباقات</b>
      <p class="muted">الدفع يدوي: فودافون كاش أو USDT. تبعت الطلب، والأدمن يفعّل الباقة بعد المراجعة.</p>
      <div class="grid" style="margin-top:10px">
        ${plans.map((p) => `<div class="stat" style="${p.id === cur ? 'border-color:var(--purple)' : ''}">
          <b style="font-size:16px">${esc(p.name_ar)}</b>
          <div style="font-size:22px;font-weight:800">${p.price ? esc(p.price) + ' ' + esc(res.body.currency) : 'مجاني'}</div>
          <span>رسائل: ${p.daily_messages ? esc(p.daily_messages) + '/يوم' : 'غير محدود'}</span>
          <span>مهام: ${p.jobs_per_day ? esc(p.jobs_per_day) + '/يوم' : 'غير محدود'}</span>
          <span>مشاريع: ${p.projects ? esc(p.projects) : 'غير محدود'}</span>
          <span>تشغيل كود: ${p.sandbox_runs_per_day ? esc(p.sandbox_runs_per_day) + '/يوم' : 'غير محدود'}</span>
          ${p.id !== 'free' ? `<button style="margin-top:8px" onclick="requestPayment('${esc(p.id)}',${p.price})">اشترك</button>` : ''}
        </div>`).join('')}
      </div>
    </div>
    <div class="card"><b>طلب اشتراك</b>
      <div class="row" style="margin-top:8px">
        <select id="pay-method" style="width:auto">${(res.body.payment_methods || []).map((m) => `<option>${esc(m)}</option>`).join('')}</select>
        <input id="pay-amount" type="number" placeholder="المبلغ" style="width:120px">
        <input id="pay-note" placeholder="رقم المحفظة أو هاش التحويل" style="flex:1">
      </div>
      <div class="row" style="margin-top:8px"><button onclick="submitPayment()">إرسال الطلب</button></div>
      <p class="muted" id="pay-hint"></p>
    </div>`;
}

function requestPayment(tier, price) {
  $('pay-amount').value = price;
  $('pay-hint').textContent = 'الباقة المختارة: ' + tier + ' — حوّل المبلغ على فودافون كاش/USDT وبعدها ابعت الطلب.';
}

async function submitPayment() {
  const method = $('pay-method').value;
  const amount = Number($('pay-amount').value || 0);
  const note = $('pay-note').value.trim();
  const res = await api('/api/payment/request', { method: 'POST', body: { user_id: state.user.id, method, amount, note } });
  $('pay-hint').textContent = res.ok ? 'الطلب اتبعت، استنى تفعيل الأدمن.' : ('فشل: ' + res.status);
}

/* ---------------------------------------------------------- notifications */
async function viewNotifications() {
  const res = await api('/api/notifications');
  const items = (res.body && res.body.notifications) || [];
  $('main').innerHTML = `<div class="card"><b>الإشعارات</b>
    ${items.length ? items.map((n) => `<div class="item">${esc(n.text)}<div class="tag">${esc(n.at)}</div></div>`).join('') : '<p class="muted">لا يوجد</p>'}</div>`;
}

/* --------------------------------------------------------------- settings */
async function viewSettings() {
  const mem = await api('/api/memory');
  const count = (mem.body && (mem.body.items || []).length) || 0;
  $('main').innerHTML = `
    <div class="card"><b>الحساب</b>
      <div class="grid" style="margin-top:8px">
        <div class="stat"><b style="font-size:15px">${esc(state.user.name)}</b><span>${esc(state.user.id)}</span></div>
        <div class="stat"><b style="font-size:15px">${esc(state.user.plan_name || state.user.plan)}</b><span>الباقة</span></div>
        <div class="stat"><b style="font-size:15px">${count}</b><span>عناصر ذاكرة</span></div>
      </div>
    </div>
    <div class="card"><b>الذاكرة</b><p class="muted">NEXORA بيحفظ ملاحظاتك عشان يفتكرها في المحادثات الجاية.</p>
      <button class="ghost" onclick="clearMemory()">مسح الذاكرة</button></div>
    <div class="card"><b>حذف الحساب</b><p class="muted">بيمسح حسابك وبياناته من الخادم نهائيًا.</p>
      <button class="ghost" onclick="deleteAccount()">حذف الحساب</button></div>
    <div class="card"><b>الخادم</b><p class="muted">${esc(API)}</p>
      <p class="tag">التطبيق على أندرويد: <a href="https://alghythahmd1-ui.github.io/nexora-ai/" target="_blank" rel="noopener">صفحة التحميل</a></p></div>`;
}

async function clearMemory() {
  if (!confirm('متأكد من مسح الذاكرة؟')) return;
  const res = await api('/api/memory/clear', { method: 'POST', body: { user_id: state.user.id } });
  alert(res.ok ? 'اتمسحت' : 'فشل: ' + res.status);
  viewSettings();
}

async function deleteAccount() {
  if (!confirm('حذف الحساب نهائي؟')) return;
  const res = await api('/api/account/delete', { method: 'POST', body: { user_id: state.user.id } });
  if (res.ok) { localStorage.removeItem('nexora_token'); location.reload(); }
  else alert('فشل: ' + res.status);
}

boot();
</script>
</body>
</html>
"""
