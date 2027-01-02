"""Owner-only admin panel (single page, no build step)."""

PANEL_HTML = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NEXORA AI - لوحة الإدارة</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; font:15px/1.6 system-ui, "Segoe UI", Tahoma, sans-serif; background:#070A12; color:#E7ECF3; }
  header { padding:16px 18px; border-bottom:1px solid #1B2436; display:flex; gap:12px; align-items:center; flex-wrap:wrap; }
  h1 { font-size:16px; margin:0; letter-spacing:1px; }
  .badge { font-size:11px; padding:3px 9px; border-radius:999px; background:#10252B; color:#55E5D8; border:1px solid #1E3A40; }
  main { padding:16px; max-width:980px; margin:0 auto; }
  input, button, textarea { font:inherit; }
  input[type=password], input[type=text] { width:100%; padding:11px 13px; border-radius:12px; border:1px solid #1F2A3D; background:#111827; color:#E7ECF3; }
  button { padding:9px 16px; border-radius:11px; border:0; background:#55E5D8; color:#070A12; font-weight:700; cursor:pointer; }
  button.ghost { background:#16203A; color:#CFE3FF; }
  button.warn { background:#F87171; color:#1A0A0A; }
  .card { background:#0E1422; border:1px solid #1B2436; border-radius:16px; padding:14px; margin-bottom:14px; }
  .row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; }
  .stat { background:#111827; border-radius:12px; padding:11px; text-align:center; }
  .stat b { display:block; font-size:20px; color:#55E5D8; }
  .stat span { font-size:11px; color:#8B9AB3; }
  pre { background:#0A0F1A; padding:10px; border-radius:10px; overflow:auto; font-size:12px; margin:0; }
  .item { border-top:1px solid #1B2436; padding:10px 0; }
  .item:first-child { border-top:0; }
  .muted { color:#8B9AB3; font-size:12px; }
  a { color:#7DD3FC; }
  .tabs { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px; }
  .tabs button { background:#111827; color:#9FB0C8; }
  .tabs button.active { background:#55E5D8; color:#070A12; }
</style>
</head>
<body>
<header>
  <h1>NEXORA AI</h1>
  <span class="badge" id="mode">—</span>
  <span class="badge" id="status">غير متصل</span>
</header>
<main>
  <div class="card" id="login">
    <div class="row">
      <input id="key" type="password" placeholder="مفتاح الإدارة" autocomplete="off">
      <button onclick="saveKey()">دخول</button>
    </div>
    <p class="muted">المفتاح بيتحفظ في المتصفح بس ومش بيتبعت لأي مكان غير الخادم.</p>
  </div>

  <div id="panel" style="display:none">
    <div class="tabs">
      <button data-tab="overview" class="active">نظرة عامة</button>
      <button data-tab="pending">موافقات</button>
      <button data-tab="tasks">المهام</button>
      <button data-tab="errors">الأخطاء</button>
      <button data-tab="files">الملفات</button>
      <button data-tab="payments">الاشتراكات</button>
      <button data-tab="users">المستخدمين</button>
      <button data-tab="plans">الباقات</button>
      <button data-tab="notifications">الإشعارات</button>
      <button data-tab="revenue">الإيرادات</button>
      <button data-tab="coupons">الكوبونات</button>
      <button data-tab="support">الدعم</button>
      <button data-tab="audit">سجل الإدارة</button>
      <button data-tab="providers">المزوّدين</button>
      <button data-tab="logout" class="ghost">خروج</button>
    </div>
    <div id="content"></div>
  </div>
</main>
<script>
const $ = (id) => document.getElementById(id);
const state = { tab: 'overview', key: sessionStorage.getItem('nexora_key') || '' };

function api(path, options) {
  return fetch(path, Object.assign({ headers: { 'X-NEXORA-ADMIN-KEY': state.key } }, options || {}))
    .then(async (r) => ({ ok: r.ok, status: r.status, body: await r.json().catch(() => ({})) }));
}

function saveKey() {
  state.key = $('key').value.trim();
  sessionStorage.setItem('nexora_key', state.key);
  boot();
}

function logout() {
  state.key = '';
  sessionStorage.removeItem('nexora_key');
  $('panel').style.display = 'none';
  $('login').style.display = 'block';
}

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

async function boot() {
  if (!state.key) { $('login').style.display = 'block'; return; }
  const health = await fetch('/health').then((r) => r.json()).catch(() => ({}));
  $('mode').textContent = health.mode === 'ai' ? 'ذكاء اصطناعي' : 'وضع تجريبي';
  const result = await api('/api/admin/overview');
  if (!result.ok) {
    $('status').textContent = result.status === 401 ? 'المفتاح غلط' : 'تعذر الدخول';
    $('login').style.display = 'block';
    return;
  }
  $('login').style.display = 'none';
  $('panel').style.display = 'block';
  $('status').textContent = 'متصل';
  render(result.body);
}

async function render(overview) {
  if (state.tab === 'overview') {
    const s = overview.stats || {};
    $('content').innerHTML = `
      <div class="card">
        <div class="grid">
          <div class="stat"><b>${esc(overview.mode)}</b><span>الوضع</span></div>
          <div class="stat"><b>${esc(overview.model || '—')}</b><span>الموديل</span></div>
          <div class="stat"><b>${esc(s.tasks ?? 0)}</b><span>مهام</span></div>
          <div class="stat"><b>${esc(s.pending ?? 0)}</b><span>موافقات معلقة</span></div>
          <div class="stat"><b>${esc(s.errors ?? 0)}</b><span>أخطاء</span></div>
          <div class="stat"><b>${esc((overview.tools || []).length)}</b><span>أدوات</span></div>
        </div>
      </div>
      <div class="card"><b>الأدوات المتاحة</b><p class="muted">${esc((overview.tools || []).join(' · '))}</p></div>
      <div class="card"><b>آخر الملاحظات</b>${(overview.notes || []).map((n) => `<div class="item">${esc(n.text)}<div class="muted">${esc(n.at)}</div></div>`).join('') || '<p class="muted">لا يوجد</p>'}</div>`;
    return;
  }
  if (state.tab === 'pending') {
    const res = await api('/api/admin/pending');
    const items = res.body.pending || [];
    $('content').innerHTML = `<div class="card"><b>إجراءات محتاجة موافقتك</b>
      ${items.map((p) => `<div class="item">
        <div><b>${esc(p.tool)}</b> <span class="muted">${esc(p.at)}</span></div>
        <pre>${esc(JSON.stringify(p.arguments, null, 2))}</pre>
        <div class="row" style="margin-top:8px">
          <button onclick="decide('${esc(p.id)}','approve')">موافقة وتنفيذ</button>
          <button class="warn" onclick="decide('${esc(p.id)}','reject')">رفض</button>
        </div>
      </div>`).join('') || '<p class="muted">مفيش حاجة معلقة</p>'}</div>`;
    return;
  }
  if (state.tab === 'tasks') {
    const res = await api('/api/admin/tasks');
    $('content').innerHTML = `<div class="card"><b>سجل المهام</b>${(res.body.tasks || []).map((t) => `
      <div class="item"><div><b>${esc(t.title)}</b> <span class="muted">${esc(t.status)} · ${esc(t.at)}</span></div>
      <div class="muted">${esc((t.tools || []).join(' · '))}</div></div>`).join('') || '<p class="muted">لا يوجد</p>'}</div>`;
    return;
  }
  if (state.tab === 'errors') {
    const res = await api('/api/admin/errors');
    $('content').innerHTML = `<div class="card"><b>سجل الأخطاء</b>${(res.body.errors || []).map((e) => `
      <div class="item"><div class="muted">${esc(e.at)} · ${esc(e.where)}</div><pre>${esc(e.detail)}</pre></div>`).join('') || '<p class="muted">لا يوجد</p>'}</div>`;
    return;
  }
  if (state.tab === 'payments') {
    const res = await api('/api/admin/payments');
    const rows = res.body.payments || [];
    const st = (res.body.stats || {});
    const cfg = st.settings || {};
    const cards = rows.map((p) => `<div class="item">
        <div><b>${esc(p.user_name || p.user_id)}</b> <span class="muted">${esc(p.method)} · ${esc(p.amount)} ${esc(p.currency)} · ${esc(p.status)} · ${esc(p.created_at)}</span></div>
        ${p.note ? `<div class="muted">${esc(p.note)}</div>` : ''}
        ${p.has_image ? `<button class="ghost" onclick="showImage('${esc(p.id)}')">عرض صورة التحويل</button>` : '<div class="muted">مفيش صورة مرفقة</div>'}
        <div id="img-${esc(p.id)}"></div>
        ${p.status === 'pending' ? `<div class="row" style="margin-top:8px">
          <button onclick="decidePayment('${esc(p.id)}','approve')">موافقة وتفعيل برو</button>
          <button class="warn" onclick="decidePayment('${esc(p.id)}','reject')">رفض</button>
        </div>` : ''}
      </div>`).join('');
    $('content').innerHTML = `
      <div class="card">
        <div class="grid">
          <div class="stat"><b>${esc(st.users ?? 0)}</b><span>مستخدمين</span></div>
          <div class="stat"><b>${esc(st.pro ?? 0)}</b><span>برو</span></div>
          <div class="stat"><b>${esc(st.free ?? 0)}</b><span>مجاني</span></div>
          <div class="stat"><b>${esc(st.pending_payments ?? 0)}</b><span>مدفوعات معلقة</span></div>
        </div>
      </div>
      <div class="card"><b>إعدادات الخطط</b>
        <div class="row" style="margin-top:8px;gap:8px;flex-wrap:wrap">
          <label class="muted">حد الرسايل اليومي (مجاني)<br><input id="set-limit" type="number" value="${esc(cfg.free_daily_limit ?? 10)}"></label>
          <label class="muted">سعر برو<br><input id="set-price" type="number" value="${esc(cfg.pro_price ?? 100)}"></label>
          <label class="muted">مدة برو (أيام)<br><input id="set-days" type="number" value="${esc(cfg.pro_days ?? 30)}"></label>
          <label class="muted">العملة<br><input id="set-currency" value="${esc(cfg.currency ?? 'EGP')}"></label>
          <button onclick="savePlan()">حفظ</button>
        </div>
      </div>
      <div class="card"><b>طلبات الاشتراك</b>${cards || '<p class="muted">مفيش طلبات لسه</p>'}</div>`;
    return;
  }
  if (state.tab === 'users') {
    const res = await api('/api/admin/users');
    const users = res.body.users || [];
    const stats = res.body.stats || {};
    $('content').innerHTML = `
      <div class="card"><div class="grid">
        <div class="stat"><b>${esc(stats.users ?? users.length)}</b><span>مستخدمين</span></div>
        <div class="stat"><b>${esc(stats.paid_users ?? 0)}</b><span>مشتركين مدفوعين</span></div>
        <div class="stat"><b>${esc(stats.pending_payments ?? 0)}</b><span>مدفوعات معلقة</span></div>
        <div class="stat"><b>${esc(stats.disabled ?? 0)}</b><span>موقوفين</span></div>
      </div></div>
      <div class="card"><b>المستخدمين (${users.length})</b>
      ${users.map((u) => `<div class="item">
        <div><b>${esc(u.name || 'مستخدم')}</b> <span class="muted">${esc(u.id)} · ${esc(u.created_at || '')}</span></div>
        <div class="muted">الباقة: ${esc(u.plan)} · استخدم اليوم: ${esc(u.used_today)}${u.daily_limit ? ' / ' + esc(u.daily_limit) : ' (غير محدود)'}${u.disabled ? ' · موقوف' : ''}</div>
        <div class="row" style="margin-top:6px">
          ${['free','plus','pro','business','enterprise'].map((t) => `<button class="ghost" onclick="setUserPlan('${esc(u.id)}','${t}')">${t}</button>`).join('')}
          <button class="ghost" onclick="toggleUser('${esc(u.id)}', ${u.disabled ? 'false' : 'true'})">${u.disabled ? 'تفعيل' : 'إيقاف'}</button>
        </div>
      </div>`).join('') || '<p class="muted">لا يوجد مستخدمين بعد</p>'}</div>`;
    return;
  }
  if (state.tab === 'plans') {
    const res = await api('/api/admin/plans');
    const plans = res.body.plans || {};
    $('content').innerHTML = `<div class="card"><b>الباقات والأسعار (${esc(res.body.currency || 'EGP')})</b>
      <p class="muted">الصفر معناها غير محدود. عدّل الأرقام واضغط حفظ.</p>
      ${Object.entries(plans).map(([id, p]) => `<div class="item">
        <div><b>${esc(p.name_ar || id)}</b> <span class="muted">${esc(id)}</span></div>
        <div class="row" style="flex-wrap:wrap;gap:6px;margin-top:6px">
          <label class="muted">السعر <input id="pl-${id}-price" type="number" value="${esc(p.price)}" style="width:80px"></label>
          <label class="muted">رسائل/يوم <input id="pl-${id}-daily" type="number" value="${esc(p.daily_messages)}" style="width:80px"></label>
          <label class="muted">مهام/يوم <input id="pl-${id}-jobs" type="number" value="${esc(p.jobs_per_day)}" style="width:80px"></label>
          <label class="muted">مشاريع <input id="pl-${id}-projects" type="number" value="${esc(p.projects)}" style="width:80px"></label>
          <label class="muted">تشغيل كود/يوم <input id="pl-${id}-sandbox" type="number" value="${esc(p.sandbox_runs_per_day)}" style="width:80px"></label>
        </div>
      </div>`).join('')}
      <div class="row" style="margin-top:10px"><button onclick="savePlans()">حفظ كل الباقات</button></div></div>`;
    return;
  }
  if (state.tab === 'notifications') {
    const res = await api('/api/admin/notifications');
    const items = res.body.notifications || [];
    $('content').innerHTML = `<div class="card"><b>إرسال إشعار للمستخدمين</b>
      <textarea id="ntf-text" rows="3" placeholder="نص الإشعار" style="width:100%;margin-top:8px"></textarea>
      <div class="row" style="margin-top:8px"><button onclick="sendNotification()">إرسال</button></div></div>
      <div class="card"><b>الإشعارات السابقة</b>
      ${items.map((n) => `<div class="item">${esc(n.text)}<div class="muted">${esc(n.at)} · ${esc(n.audience)}</div></div>`).join('') || '<p class="muted">لا يوجد</p>'}</div>`;
    return;
  }
  if (state.tab === 'revenue') {
    const res = await api('/api/admin/revenue');
    const d = res.body || {};
    const months = Object.entries(d.by_month || {});
    $('content').innerHTML = `
      <div class="card"><div class="grid">
        <div class="stat"><b>${esc(d.total_revenue ?? 0)} ${esc(d.currency || '')}</b><span>إجمالي الإيرادات</span></div>
        <div class="stat"><b>${esc(d.mrr_estimate ?? 0)}</b><span>إيراد شهري متوقع</span></div>
        <div class="stat"><b>${esc(d.paid_users ?? 0)}</b><span>مشتركين مدفوعين</span></div>
        <div class="stat"><b>${esc(d.pending_payments ?? 0)}</b><span>مدفوعات معلقة</span></div>
      </div></div>
      <div class="card"><b>استهلاك النماذج (آخر الأيام)</b>
        <div id="usage-box" class="muted">…</div>
      </div>
      <div class="card"><b>الإيراد حسب الشهر</b>
        ${months.map(([m, v]) => `<div class="item"><b>${esc(m)}</b> <span class="muted">${esc(v)}</span></div>`).join('') || '<p class="muted">لا يوجد مدفوعات مؤكدة بعد</p>'}
      </div>`;
    const usage = await api('/api/admin/usage');
    const days = Object.entries(usage.body.usage || {}).sort().reverse().slice(0, 7);
    const box = document.getElementById('usage-box');
    if (box) {
      box.innerHTML = days.map(([day, rows]) => `<div class="item"><b>${esc(day)}</b>
        ${Object.entries(rows).map(([provider, row]) => `<div class="muted">${esc(provider)}: ${esc(row.calls)} استدعاء · ${esc(row.errors)} خطأ · ${esc(Math.round((row.ms || 0) / 1000))} ثانية</div>`).join('')}
      </div>`).join('') || '<p class="muted">مفيش استهلاك مسجل بعد</p>';
    }
    return;
  }
  if (state.tab === 'coupons') {
    const res = await api('/api/admin/coupons');
    const items = res.body.coupons || [];
    $('content').innerHTML = `
      <div class="card"><b>كوبون جديد</b>
        <div class="row" style="margin-top:8px;flex-wrap:wrap;gap:6px">
          <input id="cp-code" placeholder="الكود" style="width:140px">
          <input id="cp-days" type="number" value="30" style="width:90px" placeholder="أيام">
          <select id="cp-tier" style="width:auto"><option>pro</option><option>plus</option><option>business</option><option>enterprise</option></select>
          <input id="cp-uses" type="number" value="1" style="width:90px" placeholder="مرات">
          <button onclick="createCoupon()">إنشاء</button>
        </div>
      </div>
      <div class="card"><b>الكوبونات (${items.length})</b>
        ${items.map((c) => `<div class="item"><b>${esc(c.code)}</b>
          <span class="muted">${esc(c.tier)} · ${esc(c.days)} يوم · استُخدم ${esc(c.uses)}/${esc(c.max_uses)}${c.active ? '' : ' · موقوف'}</span></div>`).join('') || '<p class="muted">لا يوجد</p>'}
      </div>`;
    return;
  }
  if (state.tab === 'support') {
    const res = await api('/api/admin/support');
    const items = res.body.tickets || [];
    $('content').innerHTML = `<div class="card"><b>بلاغات المستخدمين (${items.length})</b>
      ${items.map((t) => `<div class="item">
        <div><b>${esc(t.user_id)}</b> <span class="muted">${esc(t.at)} · ${esc(t.status)}</span></div>
        <div>${esc(t.text)}</div>
        ${t.reply ? `<div class="muted">الرد: ${esc(t.reply)}</div>` : `<div class="row" style="margin-top:6px"><button class="ghost" onclick="replyTicket('${esc(t.id)}')">رد</button></div>`}
      </div>`).join('') || '<p class="muted">لا يوجد بلاغات</p>'}</div>`;
    return;
  }
  if (state.tab === 'audit') {
    const res = await api('/api/admin/audit');
    const log = res.body.log || [];
    $('content').innerHTML = `<div class="card"><b>سجل العمليات الإدارية</b>
      ${log.map((l) => `<div class="item"><b>${esc(l.action)}</b> <span class="muted">${esc(l.at)}</span><div class="muted">${esc(l.detail)}</div></div>`).join('') || '<p class="muted">لا يوجد</p>'}</div>`;
    return;
  }
  if (state.tab === 'providers') {
    const res = await api('/api/admin/providers');
    const rows = res.body.providers || [];
    $('content').innerHTML = `<div class="card"><b>مزوّدو الذكاء الاصطناعي</b>
      <p class="muted">اللي مكتوب «متاح» شغال دلوقتي. اللي محتاج مفتاح: حطه هنا وبيتحفظ على الخادم بس.</p>
      ${rows.map((p) => `<div class="item">
        <div><b>${esc(p.label)}</b>
          <span class="badge">${p.configured ? 'متاح' : 'محتاج مفتاح'}</span>
          <span class="muted">${p.needs_card ? 'محتاج كارت' : 'مجاني'}${p.keyless ? ' · بدون مفتاح' : ''}</span>
        </div>
        <div class="muted">${esc(p.notes || '')}</div>
        <div class="row" style="margin-top:6px;gap:6px;flex-wrap:wrap">
          ${p.keyless ? '' : `<input id="pk-${esc(p.name)}" placeholder="API key" style="min-width:240px">
          <button onclick="saveProviderKey('${esc(p.name)}')">حفظ</button>`}
          <button class="ghost" onclick="testProvider('${esc(p.name)}')">اختبار برد حقيقي</button>
        </div>
        <div id="pt-${esc(p.name)}" class="muted"></div>
      </div>`).join('')}
    </div>`;
    return;
  }
  if (state.tab === 'files') {
    const res = await api('/api/admin/files');
    $('content').innerHTML = `<div class="card"><b>ملفات مساحة العمل</b>${(res.body.entries || []).map((f) => `
      <div class="item">${esc(f.name)} <span class="muted">${f.dir ? 'مجلد' : f.bytes + ' بايت'}</span></div>`).join('') || '<p class="muted">فاضية</p>'}</div>`;
  }
}

const PROVIDER_ENV = { gemini: 'GEMINI_API_KEY', groq: 'GROQ_API_KEY', openrouter: 'OPENROUTER_API_KEY', cerebras: 'CEREBRAS_API_KEY', mistral: 'MISTRAL_API_KEY', openai: 'OPENAI_API_KEY', anthropic: 'ANTHROPIC_API_KEY' };

async function saveProviderKey(name) {
  const env = PROVIDER_ENV[name];
  const box = document.getElementById('pk-' + name);
  if (!env || !box) return;
  const res = await api('/api/admin/providers', { method: 'POST', body: JSON.stringify({ env, value: box.value.trim() }) });
  box.value = '';
  alert(res.ok ? 'اتحفظ' : 'فشل: ' + res.status);
  render({});
}

async function testProvider(name) {
  const out = document.getElementById('pt-' + name);
  if (out) out.textContent = 'بجرّب…';
  const res = await api('/api/admin/providers/test', { method: 'POST', body: JSON.stringify({ name }) });
  const body = res.body || {};
  if (out) {
    out.textContent = body.ok ? ('رد حقيقي: ' + body.reply) : ('فشل: ' + JSON.stringify((body.attempts || [])[0] || {}));
  }
}

async function showImage(id) {
  const res = await api(`/api/admin/payments/${id}/image`);
  const src = (res.body && res.body.image) || '';
  const box = document.getElementById('img-' + id);
  if (!box) return;
  box.innerHTML = src ? `<img src="${esc(src)}" style="max-width:100%;border-radius:12px;margin-top:8px">` : '<p class="muted">مفيش صورة</p>';
}

async function decidePayment(id, decision) {
  const res = await api(`/api/admin/payments/${id}/${decision}`, { method: 'POST' });
  alert(res.ok ? (decision === 'approve' ? 'تم التفعيل' : 'تم الرفض') : 'فشل: ' + res.status);
  render({});
}

async function replyTicket(id) {
  const reply = prompt('الرد على المستخدم:');
  if (!reply) return;
  const res = await api('/api/admin/support/' + encodeURIComponent(id), { method: 'POST', body: { reply } });
  alert(res.ok ? 'اتبعت' : 'فشل: ' + res.status);
  render({});
}

async function createCoupon() {
  const body = {
    code: document.getElementById('cp-code').value.trim(),
    days: Number(document.getElementById('cp-days').value || 30),
    tier: document.getElementById('cp-tier').value,
    max_uses: Number(document.getElementById('cp-uses').value || 1),
  };
  const res = await api('/api/admin/coupons', { method: 'POST', body });
  alert(res.ok ? 'اتعمل الكوبون' : 'فشل: ' + res.status);
  render({});
}

async function setUserPlan(id, plan) {
  const res = await api(`/api/admin/users/${encodeURIComponent(id)}/plan`, { method: 'POST', body: JSON.stringify({ plan }) });
  alert(res.ok ? 'اتغيّرت الباقة' : 'فشل: ' + res.status);
  render({});
}

async function toggleUser(id, disabled) {
  const res = await api(`/api/admin/users/${encodeURIComponent(id)}/status`, { method: 'POST', body: JSON.stringify({ disabled }) });
  alert(res.ok ? 'اتحفظ' : 'فشل: ' + res.status);
  render({});
}

async function savePlans() {
  const ids = ['free', 'plus', 'pro', 'business', 'enterprise'];
  const plans = {};
  for (const id of ids) {
    plans[id] = {
      price: Number(document.getElementById(`pl-${id}-price`).value),
      daily_messages: Number(document.getElementById(`pl-${id}-daily`).value),
      jobs_per_day: Number(document.getElementById(`pl-${id}-jobs`).value),
      projects: Number(document.getElementById(`pl-${id}-projects`).value),
      sandbox_runs_per_day: Number(document.getElementById(`pl-${id}-sandbox`).value),
    };
  }
  const res = await api('/api/admin/plans', { method: 'POST', body: JSON.stringify({ plans }) });
  alert(res.ok ? 'اتحفظت الباقات' : 'فشل: ' + res.status);
  render({});
}

async function sendNotification() {
  const text = document.getElementById('ntf-text').value.trim();
  if (!text) { alert('اكتب النص الأول'); return; }
  const res = await api('/api/admin/notifications', { method: 'POST', body: JSON.stringify({ text }) });
  alert(res.ok ? 'اتبعت' : 'فشل: ' + res.status);
  render({});
}

async function savePlan() {
  const body = {
    free_daily_limit: Number(document.getElementById('set-limit').value),
    pro_price: Number(document.getElementById('set-price').value),
    pro_days: Number(document.getElementById('set-days').value),
    currency: document.getElementById('set-currency').value,
  };
  const res = await api('/api/admin/settings', { method: 'POST', body: JSON.stringify(body) });
  alert(res.ok ? 'اتحفظ' : 'فشل: ' + res.status);
  render({});
}

async function decide(id, action) {
  const res = await api(`/api/admin/${action}/${id}`, { method: 'POST' });
  alert(res.ok ? (action === 'approve' ? 'تم التنفيذ' : 'تم الرفض') : 'فشل: ' + res.status);
  render(await api('/api/admin/overview').then((r) => r.body));
}

document.querySelectorAll('.tabs button').forEach((button) => {
  button.addEventListener('click', () => {
    if (button.dataset.tab === 'logout') { logout(); return; }
    state.tab = button.dataset.tab;
    document.querySelectorAll('.tabs button').forEach((b) => b.classList.remove('active'));
    button.classList.add('active');
    render({});
  });
});

boot();
</script>
</body>
</html>
"""
