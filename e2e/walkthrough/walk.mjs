// A complete run-through of NutriSense: one child's case from home to Puskesmas and back, in the real app.
//   node walk.mjs <out-dir>            (env SLOW, default 3; BASE, default http://localhost:8000)
// Needs the API serving the web build on BASE with a FRESH demo database, and walk-stage.html, gsap.min.js and fonts/
// in the web dir (record.sh sets this up). The app is shown in Indonesian, as mothers and Kader use it; the captions
// beside the phone are in English. Frames are taken straight from Chrome (CDP screencast) and laid on a fixed 30 fps
// grid of finished-video time, so playback never jumps. Writes <out>/frames/, <out>/frames.txt and <out>/beats.json.
import fs from 'fs';
import { createRequire } from 'module';

const require = createRequire(new URL('../package.json', import.meta.url));
const { chromium } = require('playwright');

const BASE = process.env.BASE || 'http://localhost:8000', PW = 'Demo1234!';
const OUT = process.argv[2];
const S = Number(process.env.SLOW || 3);
const beats = [], warnings = [];
const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
await ctx.addInitScript((S) => {
  if (window === window.top) return;
  addEventListener('pointerdown', (e) => {
    const d = document.createElement('div');
    Object.assign(d.style, { position: 'fixed', left: `${e.clientX - 22}px`, top: `${e.clientY - 22}px`, width: '44px', height: '44px', borderRadius: '50%',
      background: 'rgba(255,138,91,.35)', border: '2px solid rgba(255,138,91,.9)', pointerEvents: 'none', zIndex: 99999, transition: `transform ${0.5 * S}s ease, opacity ${0.5 * S}s ease` });
    document.documentElement.appendChild(d); requestAnimationFrame(() => { d.style.transform = 'scale(1.8)'; d.style.opacity = '0'; }); setTimeout(() => d.remove(), 700 * S);
  }, true);
  const scroller = (el) => { for (let p = el; p; p = p.parentElement) { const o = getComputedStyle(p).overflowY; if (p.scrollHeight > p.clientHeight + 4 && /(auto|scroll)/.test(o)) return p; } return document.scrollingElement; };
  window.__glide = (el, dy, ms) => new Promise((res) => {
    const y0 = el.scrollTop, max = el.scrollHeight - el.clientHeight, to = Math.max(0, Math.min(max, y0 + dy)), t0 = performance.now(); ms *= S;
    const f = (t) => { const k = Math.min(1, (t - t0) / ms), e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; el.scrollTop = y0 + (to - y0) * e; if (k < 1) requestAnimationFrame(f); else res(); };
    requestAnimationFrame(f); });
  window.__scrollAt = (x, y, dy, ms) => window.__glide(scroller(document.elementFromPoint(x, y) || document.body), dy, ms);
  window.__center = async (e) => { const r = e.getBoundingClientRect();
    if (r.top >= 0 && r.bottom <= innerHeight) { const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); if (t && (t === e || e.contains(t) || t.contains(e))) return false; }
    const dy = r.top + r.height / 2 - innerHeight / 2; await window.__glide(scroller(e.parentElement || e), dy, Math.min(1000, 450 + Math.abs(dy) * 0.6)); return true; };
}, S);
const page = await ctx.newPage();
page.setDefaultTimeout(20000);
await page.goto(`${BASE}/walk-stage.html?slow=${S}`);
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(600);
const app = page.frame({ name: 'app' });

// ---------- frame capture on a fixed grid ----------
const FPS = 30;
fs.mkdirSync(`${OUT}/frames`, { recursive: true });
const list = [];
let latest = null, latestCount = 0, slots = 0, nFrames = 0, capT0 = 0;
const flushLatest = () => { if (latest && latestCount) list.push(`file '${latest}'\nduration ${(latestCount / FPS).toFixed(6)}`); latestCount = 0; };
const fillGrid = (upTo) => { if (!latest) return; while (capT0 + (slots / FPS) * S <= upTo) { latestCount++; slots++; } };
const cdp = await ctx.newCDPSession(page);
cdp.on('Page.screencastFrame', (f) => {
  cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  fillGrid(f.metadata.timestamp); flushLatest();
  latest = `frames/${String(nFrames++).padStart(6, '0')}.jpg`;
  fs.writeFileSync(`${OUT}/${latest}`, Buffer.from(f.data, 'base64'));
});

// ---------- helpers (times are in finished-video milliseconds) ----------
let t0 = Date.now();
const beat = (ms = 1000) => page.waitForTimeout(ms * S);
const mark = (kind, label) => beats.push({ t: (Date.now() - t0) / 1000 / S, kind, label });
const J = (fn, ...a) => page.evaluate(([f, args]) => { window[f](...args); }, [fn, a]);
const T = (s, exact = true) => app.getByText(s, { exact }).filter({ visible: true }).last();
const T1 = (s, exact = true) => app.getByText(s, { exact }).filter({ visible: true }).first();
const F = (l) => app.getByLabel(l).filter({ visible: true }).last();
const box = async (loc) => {
  const ctl = loc.locator('xpath=ancestor-or-self::*[@role="button" or @role="switch" or @role="checkbox" or @role="tab" or @role="radio" or @role="link" or self::button or self::input or self::textarea][1]');
  return ((await ctl.count().catch(() => 0)) ? await ctl.boundingBox().catch(() => null) : null) ?? (await loc.boundingBox().catch(() => null));
};
const into = async (loc) => { if (await loc.evaluate((e) => window.__center(e))) await beat(150); };
const point = async (loc, glide = 600) => { const b = await box(loc); if (!b) return null; const x = b.x + b.width / 2, y = b.y + b.height / 2; await J('finger', x, y, glide); await beat(glide + 80); return { b, x, y }; };
const tap = async (loc, after = 900) => { await into(loc); const p = await point(loc); if (p) await J('ring', p.b); await beat(380); await J('press'); await loc.click(); await J('ring', null);
  if (p) await J('finger', p.x + 50, p.y + 70, 420); await beat(after); };
const type = async (loc, s, delay = 60) => { await into(loc); const p = await point(loc); if (p) await J('ring', p.b); await J('press'); await loc.click();
  if (p) await J('finger', p.x + 120, p.y + 80, 420); await J('ring', null); await loc.pressSequentially(s, { delay: delay * S }); await beat(400); };
const show = async (loc, ms = 2600) => { await into(loc).catch(() => {}); const b = await box(loc); if (b) await J('ring', b); await beat(ms); await J('ring', null); await beat(200); };
const scroll = async (y, ms) => { await J('fingerHide'); await app.evaluate(([dy, t]) => window.__scrollAt(195, 420, dy, t), [y, ms ?? Math.min(1600, 600 + Math.abs(y) * 0.9)]); await beat(300); };
const go = async (p, wait = 1700) => { await J('fingerHide'); await J('veil', 1); await beat(300); await app.goto(`${BASE}${p}`); await beat(wait * 0.6); await J('veil', 0); await beat(wait * 0.4 + 300); };
const cap = async (text, sub = '', ms = 1500) => { mark('cap', text); await J('cap', text, sub); await beat(ms); };
const scene = async (text) => { mark('scene', text); await J('scene', text); await beat(900); };
const success = async (text, ms = 2200, color) => { mark('success', text); await J('success', text, color); await beat(ms); };
const call = async (method, p, body, tok) => { const r = await fetch(`${BASE}${p}`, { method, headers: { 'content-type': 'application/json', ...(tok ? { Authorization: `Bearer ${tok}` } : {}) }, body: body ? JSON.stringify(body) : undefined }); let j = null; try { j = await r.json(); } catch { /* empty */ } return { status: r.status, json: j }; };
const login = async (email) => (await call('POST', '/api/auth/login', { email, password: PW })).json.access_token;
const signIn = async (tok, path) => {
  await J('veil', 1); await beat(300);
  await app.goto(`${BASE}/login`); await app.evaluate((t) => { localStorage.clear(); if (t) localStorage.setItem('nutrisense.token', t); }, tok);
  await app.goto(`${BASE}${path}`); await page.waitForTimeout(1600);
  for (let i = 0; tok && i < 3 && /\/login/.test(app.url()); i++) { await app.evaluate((t) => localStorage.setItem('nutrisense.token', t), tok); await app.goto(`${BASE}${path}`); await page.waitForTimeout(1600); }
  await beat(500); await J('veil', 0); await beat(700);
};
// A scene that fails is logged and the story goes on, so one broken step never loses the whole recording.
const part = async (name, fn) => {
  try { await fn(); } catch (e) {
    warnings.push(`${name}: ${e.message.split('\n')[0].slice(0, 200)}`); console.log('WARN', name, e.message.split('\n')[0].slice(0, 200));
    await page.screenshot({ path: `${OUT}/warn-${warnings.length}.png` }).catch(() => {});
    await J('fingerHide'); await J('ring', null);
  }
};

// ---------- demo data ----------
const tok = { maria: await login('ibu.maria@nutrisense.id'), kader: await login('kader.oesapa@nutrisense.id'),
  doc: await login('doctor@nutrisense.id'), off: await login('officer@nutrisense.id') };
const kids = Object.fromEntries((await call('GET', '/api/children', null, tok.maria)).json.map((c) => [c.name.split(' ')[0], c]));
const BUDI = kids.Budi.id;
const PREG = (await call('GET', '/api/pregnancies', null, tok.maria)).json[0].id;
// Budi's package from last month: collected before the story starts, so today's measurement asks for a new one.
for (const r of (await call('GET', `/api/supply-requests?child_id=${BUDI}`, null, tok.maria)).json) {
  if (r.status === 'ready_for_pickup' && r.locker) await call('POST', `/api/lockers/by-code/${r.locker.code}/pickup`, { pickup_code: r.pickup_code }, tok.kader);
}
const CASE = (await call('GET', '/api/cases', null, tok.kader)).json.find((c) => c.child_id === BUDI)?.id;

const CHAPTERS = [
  // [emoji, prog label, chapter line, who, where, colour]
  ['👩', 'Mother', 'Chapter 1 · Mother at home', 'Ibu Maria Fanggidae', 'Mother of Budi (2 y 6 m) and Adel · Oesapa, Kota Kupang · 24 weeks pregnant', '#FF8A5B'],
  ['🧑‍⚕️', 'Kader', 'Chapter 2 · Kader', 'Kader Martha Lay', 'Community health volunteer for the Oesapa posyandu', '#2FB38A'],
  ['🩺', 'Doctor', 'Chapter 3 · Puskesmas doctor', 'dr. Yohanes Benu, Sp.A', 'Paediatrician who reviews the AI results for the area', '#46A6E8'],
  ['📊', 'Health office', 'Chapter 4 · Health officer', 'dr. Agnes Tallo', 'Health office (Dinkes): dashboard, risk map and nutrition packages', '#7B66F0'],
  ['👩', 'Mother again', 'Chapter 5 · Mother, a few days later', 'Ibu Maria Fanggidae', 'Messages, the package code, cooking, Nuri and the pregnancy', '#FF6FA0'],
  ['🧑‍⚕️', 'Posyandu', 'Chapter 6 · Posyandu day', 'Kader Martha Lay', 'Hands over the package and measures Budi again', '#2FB38A'],
];
let chapterNo = -1;
const chapter = async (title, sub) => {
  chapterNo += 1;
  const [em, , line, who, where, color] = CHAPTERS[chapterNo];
  mark('chapter', line);
  await J('card', `<div class="em">${em}</div><div class="k">${line}</div><div class="t">${title}</div><div class="s">${sub}</div><div class="brand">🌱 NutriSense &amp; N.E.X.U.S.</div>`, color);
  await beat(3600);
  await J('setRole', chapterNo, em, line, who, where, color);
};
const enter = async (tokKey, path) => { await signIn(tokKey ? tok[tokKey] : null, path); await J('cardHide'); await beat(900); };

// ---------- the opening card covers the phone while the first screen loads ----------
await J('setProg', CHAPTERS.map((c) => c[1]));
await app.goto(`${BASE}/login`); await app.evaluate(() => localStorage.clear()); await app.goto(`${BASE}/login`); await page.waitForTimeout(1500);

t0 = Date.now(); capT0 = t0 / 1000;
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
const ticker = setInterval(() => fillGrid(Date.now() / 1000 - 0.8), 200);

mark('intro', 'NutriSense');
await J('card', `${await page.evaluate(() => window.nuri())}<div class="k">A complete run-through</div><div class="t">NutriSense &amp; N.E.X.U.S.</div>
  <div class="s">Stunting prevention for mothers, Kader and Puskesmas in East Nusa Tenggara.<br>One child, Budi, from Ibu Maria’s phone to the Puskesmas and back.</div>
  <div class="brand">The app is shown in Indonesian, as families use it · captions in English · all names and values are demo data</div>`, '#6C5CE7');
await beat(6500);

// ===== Chapter 1: mother =====
await chapter('Ibu Maria checks on Budi', 'Ibu Maria signs in, measures Budi, reads the result, and reports that Budi is breathing badly.');
await enter(null, '/login');
await part('mother login', async () => {
  await scene('Signing in');
  await cap('Ibu Maria signs in with an email address or a phone number', '“Masuk” = sign in');
  await tap(T('✉️ Email'), 600);
  await type(F('✉️ Email'), 'ibu.maria@nutrisense.id', 35);
  await type(F('🔑 Kata sandi'), PW, 50);
  await tap(T('Masuk'), 300);
  await app.waitForURL(/\/home/, { timeout: 20000 }); await beat(1800);
});
await part('mother home', async () => {
  await scene('Home: what to do today');
  await cap('Home opens on the family member who needs attention most', 'A to-do list for today, the next posyandu date, and quick buttons');
  await beat(1500); await scroll(450); await beat(1200); await scroll(-450, 800);
});
await part('budi profile', async () => {
  await scene('Budi’s profile');
  await go(`/child/${BUDI}`);
  await cap('Budi’s growth is shown in words and colours, not z-scores', 'For mothers the app avoids SD numbers: “Sedikit di bawah rata-rata” = a little below average');
  await beat(1800);
});
await part('measure', async () => {
  await scene('Recording a measurement');
  await cap('Ibu Maria taps “Catat tumbuh” (record growth)');
  await tap(app.getByRole('button', { name: /Catat tumbuh/ }).filter({ visible: true }).first(), 1500);
  await cap('Step 1: how to position the child, with pictures', 'Lying down under 2 years, standing from 2 years');
  await beat(1500); await tap(T('Lanjut'), 1200);
  await cap('Step 2: short instructions for the scale and the board');
  await beat(1000); await tap(T('Saya siap memasukkan angka'), 1000);
  await cap('Step 3: the weight and height from the scale and the board');
  await type(F('⚖️ Berat badan (kg)'), '12.1'); await type(F(/Panjang badan|Tinggi badan/), '86.0');
  await cap('Swollen feet? No', 'Oedema of both feet is a sign of severe malnutrition');
  await tap(T('Tidak'), 900); await tap(T('Lanjut'), 1400);
  await cap('Step 4: check the numbers once more, then save');
  await beat(1200); await tap(T('Simpan'), 300); await T('Pengukuran tersimpan', false).waitFor({ timeout: 30000 });
  await success('✓ Saved');
});
await part('result', async () => {
  await scene('The result, in plain words');
  await cap('The AI compares Budi with the WHO growth standards and with earlier measurements', 'Result labelled “Panduan awal”: preliminary guidance, not a diagnosis');
  await beat(1800); await scroll(520); await beat(1600);
  await cap('What to do next, in plain steps', 'Re-measure in 2 weeks, add one food group, ORS and zinc, contact the Kader. The Kader is asked to visit within 7 days');
  await scroll(520); await beat(2200); await scroll(520); await beat(1600);
});
await part('growth chart', async () => {
  await scene('Growth chart');
  await go(`/child/${BUDI}/history`);
  await cap('Every measurement on the WHO growth chart', 'Height-for-age, weight-for-age and weight-for-height');
  await beat(1500); await tap(T('Berat'), 1500);
});
await part('symptom danger', async () => {
  await scene('Budi is breathing badly');
  await go(`/child/${BUDI}/symptoms`);
  await cap('Symptom check: tap pictures, or describe it in words', 'Danger signs are always at the top');
  await beat(1200);
  await cap('Ibu Maria types: “his breathing is fast and his chest pulls in”');
  await type(F('💬 Ceritakan kondisi anak (bahasa apa saja)'), 'napasnya cepat dan dadanya tertarik ke dalam', 40);
  await tap(T('Periksa gejala', false), 300); await T('Dipahami sebagai', false).waitFor({ timeout: 30000 }); await beat(800);
  await J('fingerHide');
  await cap('Two danger signs: fast breathing and chest indrawing', 'An emergency: go to the Puskesmas now, with buttons for directions, the Puskesmas, 119 and the Kader');
  await show(app.getByText(/Perlu pertolongan/).filter({ visible: true }).first(), 2800);
  await success('🚨 The Kader is alerted', 2400, '#E5484D');
  await cap('At the same moment the Kader, the officer and the doctor get an emergency alert', 'This works with or without AI consent, and offline reports are sent when the signal returns');
  await beat(2400);
});

// ===== Chapter 2: Kader =====
await chapter('An emergency alert', 'The Kader sees the alert, calls the family and writes a note that Ibu Maria can read.');
await enter('kader', '/home');
await part('kader home', async () => {
  await scene('The Kader’s area');
  await cap('The Kader’s area at a glance: children, pregnant mothers, who to visit first', '“Prioritas kunjungan” = visit priority. Budi is now first, marked “Darurat” (emergency)');
  await beat(1600); await scroll(600); await beat(1600); await scroll(-600, 900);
});
await part('kader notification', async () => {
  await scene('“DARURAT: Budi Fanggidae”');
  await go('/notifications');
  await cap('The emergency alert is at the top, in red');
  await show(T1(/DARURAT: Budi/, false), 2000);
  await tap(T1(/DARURAT: Budi/, false), 1800);
});
await part('kader case', async () => {
  await scene('Budi’s case');
  if (!/\/case\//.test(app.url()) && CASE) await go(`/case/${CASE}`);
  await cap('The case shows why, and one tap calls the family', '“Telepon keluarga” = call the family');
  await show(T('Telepon keluarga', false), 2000);
  await cap('The case is marked “Ditangani” (being handled)');
  await tap(T('Ditangani'), 1400);
  await cap('A note for the family: “Called. Budi is going to the Puskesmas now, I will go along.”', 'Shared with the family by one switch');
  await type(F('Tambah catatan'), 'Sudah ditelepon. Budi dibawa ke Puskesmas sekarang, saya temani.', 25);
  await tap(F('👪 Bagikan catatan ini ke keluarga'), 700);
  await tap(T('Tambah catatan'), 300); await T('Dibagikan ke keluarga', false).waitFor({ timeout: 15000 });
  await success('✓ Note shared');
});

// ===== Chapter 3: doctor =====
await chapter('A doctor checks the AI', 'At the Puskesmas, dr. Yohanes examines Budi and confirms or changes the AI result.');
await enter('doc', '/cases');
await part('doctor list', async () => {
  await scene('Cases waiting for review');
  await cap('Emergency and high-risk cases come first');
  await beat(2000);
});
await part('doctor case', async () => {
  await scene('Reviewing Budi’s result');
  await go(`/case/${CASE}`);
  await cap('The AI result for staff: level, urgency and the reasons', 'Set by a clinical rule (danger signs), not only by the model');
  await scroll(500); await beat(2200);
  await cap('“Detail teknis”: z-scores and what weighed most in the model');
  await tap(T('Detail teknis', false), 1400); await beat(1500); await scroll(500); await beat(1200);
  await cap('The doctor confirms “Risiko tinggi” (high risk) and adds a clinical note', 'Every AI result can be confirmed or changed by a health worker; the family sees the note');
  await tap(T('Risiko tinggi'), 700);
  await type(F('Catatan klinis'), 'Diperiksa di Puskesmas: pneumonia. Antibiotik, kontrol 3 hari. Lanjut pantau gizi.', 20);
  await tap(T('Simpan'), 1600);
  await success('✓ Reviewed');
});

// ===== Chapter 4: officer =====
await chapter('The health office view', 'The officer sees the whole area, then approves Budi’s nutrition package.');
await enter('off', '/dashboard');
await part('dashboard', async () => {
  await scene('Dashboard');
  await cap('Stunting measured in the area, against the district’s SSGI 2024 figure', 'Open cases, children to review, children whose growth is slowing');
  await beat(1800); await scroll(650); await beat(1800);
  await cap('Measurements flagged for a check, and a risk map by village', '“Peta risiko per desa”: each village next to its district’s SSGI 2024 figure');
  await scroll(650); await beat(1200);
  await show(T1('Peta risiko per desa', false), 1400); await scroll(420); await beat(2400);
});
let REQ = null;
await part('package', async () => {
  REQ = (await call('GET', `/api/supply-requests?child_id=${BUDI}`, null, tok.off)).json.find((r) => r.status === 'pending_approval');
  if (!REQ) throw new Error('no pending package for Budi');
  await scene('Approving Budi’s package');
  await go(`/supply/${REQ.id}`);
  await cap('Budi’s measurement asked for a package: PMT biscuits, moringa powder, ORS + zinc', 'The app compares the ways to deliver it: a nearby locker or road delivery from a hub');
  await beat(1500); await scroll(600); await beat(1800);
  await cap('The officer approves it: “Setujui”', 'Stock is reserved in the posyandu locker and the family gets a pickup code');
  await tap(T('Setujui'), 2000);
  await success('✓ Package approved');
});

// ===== Chapter 5: mother again =====
await chapter('A few days later', 'Budi is recovering. Ibu Maria reads the messages, gets the package code and plans meals.');
await enter('maria', '/notifications');
await part('mother notifications', async () => {
  await scene('Messages for Ibu Maria');
  await cap('Messages arrive in Indonesian: the package is ready, and a message from a health worker', '“Paket gizi siap diambil” · “Pesan dari tenaga kesehatan”');
  await beat(2600);
});
await part('mother recommendation', async () => {
  await go(`/child/${BUDI}`);
  await cap('The doctor’s reviewed note shows on Budi’s profile as a recommendation', '“Rekomendasi tenaga kesehatan” = recommendation from a health worker');
  await show(T1('Rekomendasi tenaga kesehatan', false), 2600);
});
await part('pickup code', async () => {
  await scene('Collecting the package');
  await go('/pickups');
  await cap('The package is ready at the posyandu locker', 'A 6-digit code and a QR code, free of charge, valid for 3 days');
  await show(app.getByText(/^\d{6}$/).filter({ visible: true }).first(), 3000);
});
await part('nutriscan', async () => {
  await scene('What to cook today?');
  await go(`/food/${BUDI}?action=pick`);
  await cap('NutriScan: Ibu Maria picks the foods at home today');
  for (const f of ['Telur ayam rebus', 'Bayam', 'Nasi putih']) await tap(F(f), 450);
  await tap(T('✨ Cari menu terbaik'), 300); await T('Semua bahan tersedia', false).waitFor({ timeout: 20000 });
  await cap('The best dish for Budi from those foods, with a recipe in household measures');
  await beat(1500); await tap(T('Lihat resep'), 1400); await scroll(600); await beat(1600);
  await tap(T('✓ Sudah dimasak? Catat'), 1000); await T('Tersimpan di catatan makan', false).waitFor({ timeout: 15000 });
  await success('✓ Meal logged');
});
await part('nuri', async () => {
  await scene('Asking Nuri');
  await go('/assistant');
  await cap('Nuri, the assistant, answers short questions, also offline', 'Labelled as AI guidance, not a doctor');
  await tap(T('Makan'), 800);
  await tap(app.getByText('Apa menu untuk anak susah makan?').filter({ visible: true }).last(), 300);
  await T('Nuri — panduan AI', false).waitFor({ timeout: 30000 }); await beat(2600);
});
await part('pregnancy', async () => {
  await scene('Ibu Maria’s pregnancy');
  await go(`/pregnancy/${PREG}`);
  await cap('Ibu Maria is 24 weeks pregnant: due date, check-up schedule (K1–K6) and danger signs', 'The same app follows the first 1,000 days, from pregnancy on');
  await beat(1800); await scroll(600); await beat(1800); await scroll(600); await beat(1400);
});

// ===== Chapter 6: posyandu =====
await chapter('Posyandu day', 'The Kader opens the locker with Ibu Maria’s code and measures Budi again.');
await enter('kader', '/scan');
await part('locker', async () => {
  const mine = (await call('GET', `/api/supply-requests?child_id=${BUDI}`, null, tok.maria)).json.find((r) => r.status === 'ready_for_pickup');
  if (!mine) throw new Error('package not ready for pickup');
  await scene('Opening the locker');
  await cap('Ibu Maria shows the code; the Kader types it (or scans the QR)', `Locker ${mine.locker?.code ?? ''}`);
  if (mine.locker && !(await app.getByText(new RegExp(mine.locker.code)).filter({ visible: true }).count())) {
    await tap(T('Ganti loker', false), 700); await tap(T1(new RegExp(`^${mine.locker.code}`), false), 700);
  }
  await type(F('Atau masukkan kode 6 digit'), mine.pickup_code, 120);
  await tap(T('Buka loker'), 300); await T('Loker terbuka – paket diserahkan', false).waitFor({ timeout: 15000 });
  await success('🔓 Locker open');
  await cap('The package is handed over and the family gets a message', '“Loker terbuka – paket diserahkan”');
  await beat(1600);
});
await part('kader measure', async () => {
  await scene('Measuring Budi at the posyandu');
  await go(`/child/${BUDI}/measure`);
  await tap(T('Lanjut'), 900); await tap(T('Saya siap memasukkan angka'), 900);
  await cap('Weight and height, and now head circumference (optional)', 'The hint says how: around the widest part of the head, above the eyebrows and ears');
  await type(F('⚖️ Berat badan (kg)'), '12.4'); await type(F(/Panjang badan|Tinggi badan/), '86.3');
  await type(F('🧒 Lingkar kepala (cm)'), '48.6');
  await tap(T('Tidak'), 700); await tap(T('Lanjut'), 1300);
  await tap(T('Simpan'), 300); await T('Pengukuran tersimpan', false).waitFor({ timeout: 30000 });
  await success('✓ Saved');
  await cap('Health workers see head circumference with its WHO z-score', 'Below −2 SD the card asks for a check and links to the development checklist. Mothers do not see it, and it does not change the risk model or triage');
  await show(T1('Lingkar kepala', false), 3200);
  await scroll(500); await beat(1800);
});

// ---------- closing card ----------
await J('fingerHide'); await J('ring', null);
mark('outro', 'end');
await J('card', `${await page.evaluate(() => window.nuri())}<div class="t" style="font-size:80px">One child, one connected team</div>
  <div class="list">👩 The mother measures, asks and reports at home<br>🧑‍⚕️ The Kader is alerted at once and follows up<br>👩‍⚕️ A doctor checks every AI result<br>📊 The Puskesmas sees the area and sends nutrition packages<br>📦 Packages are collected at the posyandu locker</div>
  <div class="brand">🌱 NutriSense &amp; N.E.X.U.S. · demo data</div>`, '#6C5CE7', true);
await beat(7500);
mark('end', 'end');

clearInterval(ticker);
await cdp.send('Page.stopScreencast');
fillGrid(Date.now() / 1000); flushLatest();
list.push(`file '${latest}'`);
fs.writeFileSync(`${OUT}/frames.txt`, list.join('\n') + '\n');
fs.writeFileSync(`${OUT}/beats.json`, JSON.stringify(beats, null, 1));
fs.writeFileSync(`${OUT}/warnings.txt`, warnings.join('\n') + '\n');
console.log(warnings.length ? `DONE with ${warnings.length} warnings` : 'OK', (slots / FPS).toFixed(1), 's', nFrames, 'frames');
await browser.close();
