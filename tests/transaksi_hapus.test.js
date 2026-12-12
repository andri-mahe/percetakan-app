// Tes frontend hapus transaksi dari halaman detail Dashboard.
// - Detail transaksi punya tombol "Hapus transaksi" -> hapusTransaksi().
// - Batalkan konfirmasi => TIDAK ada request DELETE (tidak ada data hilang).
// - Konfirmasi => DELETE /api/transaksi?id=<notrans> dengan body konfirmasi=<notrans>,
//   lalu kembali ke Dashboard + pesan sukses.
// - DELETE gagal => pesan error tampil, tidak pindah halaman.

const fs = require('fs');
const path = require('path');

const htmlPath = path.join(__dirname, '..', 'public', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
let code = m ? m[1] : '';
code = code
  .replace(/\$\('#jam'\)[^\n;]*;?/, '')
  .replace(/setInterval\([\s\S]*?\);/, '')
  .replace(/document\.querySelectorAll\('#menu button'\)\.forEach[\s\S]*?;\n/, '')
  .replace(/\(\(function\(\)\{[\s\S]*?\}\)\(\);/, '')
  .replace(/\bload\(\);/, '');

const testCode = `
let __fails = [];
function check(label, cond, extra) {
  if (cond) { console.log('PASS ' + label); }
  else { __fails.push(label); console.log('FAIL ' + label + (extra !== undefined ? ' :: ' + JSON.stringify(extra) : '')); }
}
let __registered = {};
function reg(sel) {
  if (!__registered[sel]) {
    const el = { sel, value: '', innerHTML: '', textContent: '', classList: { add(){}, remove(){}, toggle(){}, contains(){return false;} }, style:{}, dataset:{}, children:[], appendChild(){}, remove(){}, click(){}, focus(){}, querySelector(){return null}, querySelectorAll(){return []} };
    Object.defineProperty(el, 'innerHTML', { get() { return this._html || ''; }, set(v) { this._html = String(v); __registered[sel] = this; } });
    __registered[sel] = el;
  }
  return __registered[sel];
}
document.querySelector = function (sel) { return reg(sel); };
document.querySelectorAll = function () { return []; };
document.getElementById = function (id) { return reg('#' + id); };
window._dashTerakhir = [];

const __trx = {
  notrans: 'ZZTRX-HAPUS-001', tgltrans: '2026-12-12', jns: 'JUAL',
  kodepelanggan: 'CUST900', nama_pelanggan: 'PELANGGAN UJI',
  jasadesain: 0, biayalain: 0, diskon: 0, total: 2000, bayar: 2000, kembalian: 0,
  status: 'SELESAI', detil: [
    { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 2, hrg_terjual: 1000, subtotal: 2000 }
  ]
};
let __deleted = false;
let __confirmAnswer = true;
let __confirmCalls = [];
globalThis.confirm = function (msg) { __confirmCalls.push(String(msg)); return __confirmAnswer; };
let __fetchCalls = [];
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = null, ok = true, status = 200;
  if (u === '/api/dashboard') {
    body = { trans_hari_ini: 0, omzet_hari_ini: 0, total_barang: 1, total_pelanggan: 1,
      terakhir: __deleted ? [] : [{ notrans: __trx.notrans, tgltrans: __trx.tgltrans, nama_pelanggan: __trx.nama_pelanggan, total: __trx.total, status: __trx.status }] };
  } else if (u.indexOf('/api/transaksi?id=') === 0 && (opts && opts.method) === 'DELETE') {
    const sent = JSON.parse((opts && opts.body) || '{}');
    if (sent.konfirmasi === __trx.notrans) { __deleted = true; body = { ok: true, notrans: __trx.notrans, detil_dihapus: 1, stok_dikoreksi: true }; }
    else { ok = false; status = 400; body = { error: 'konfirmasi tidak cocok' }; }
  } else if (u.indexOf('/api/transaksi?id=') === 0) {
    body = __trx;
  } else {
    body = { ok: true };
  }
  return { ok, status, json: async () => body };
};
(async function () {
  __fetchCalls = [];
  await bukaTransaksi(__trx.notrans);
  let h = reg('#page').innerHTML;
  check('detail: tombol Hapus transaksi ada', h.includes('hapusTransaksi()'), h.slice(0, 400));

  // 1. Batal konfirmasi -> tidak ada DELETE
  __confirmAnswer = false; __fetchCalls = []; __deleted = false;
  await hapusTransaksi();
  const delCalls = __fetchCalls.filter(c => c.opts && c.opts.method === 'DELETE');
  check('batal konfirmasi: confirm dipanggil', __confirmCalls.length === 1, __confirmCalls);
  check('batal konfirmasi: TIDAK ada DELETE', delCalls.length === 0, delCalls);
  check('batal konfirmasi: detail tetap tampil', reg('#page').innerHTML.includes(__trx.notrans), '');

  // 2. Konfirmasi -> DELETE dengan konfirmasi=notrans, lalu kembali ke dashboard
  __confirmAnswer = true; __fetchCalls = []; __registered = {};
  await hapusTransaksi();
  const dc = __fetchCalls.find(c => c.opts && c.opts.method === 'DELETE');
  check('konfirmasi: DELETE terkirim', !!dc, __fetchCalls.map(c => c.u));
  check('konfirmasi: URL memuat notrans (encodeURIComponent)', !!dc && dc.u === '/api/transaksi?id=' + encodeURIComponent(__trx.notrans), dc && dc.u);
  let sent = {};
  try { sent = dc ? JSON.parse(dc.opts.body || '{}') : {}; } catch (e) {}
  check('konfirmasi: body konfirmasi = notrans', sent.konfirmasi === __trx.notrans, sent);
  check('konfirmasi: dashboard dimuat ulang', __fetchCalls.some(c => c.u === '/api/dashboard'), __fetchCalls.map(c => c.u));
  h = reg('#msg').innerHTML;
  check('konfirmasi: pesan sukses memuat notrans', h.includes('dihapus') && h.includes(__trx.notrans), h.slice(0, 400));

  // 3. DELETE gagal -> error tampil, tidak pindah
  __trx.notrans = 'ZZTRX-HAPUS-002';
  __registered = {}; __fetchCalls = []; __deleted = false;
  await bukaTransaksi(__trx.notrans);
  globalThis.fetch = async function (u, opts) {
    __fetchCalls.push({ u, opts: opts || {} });
    if (u.indexOf('/api/transaksi?id=') === 0 && (opts && opts.method) === 'DELETE')
      return { ok: false, status: 500, json: async () => ({ error: 'gagal hapus' }) };
    if (u.indexOf('/api/transaksi?id=') === 0) return { ok: true, status: 200, json: async () => __trx };
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  };
  await hapusTransaksi();
  check('gagal hapus: pesan error tampil', reg('#msg').innerHTML.includes('gagal hapus'), reg('#msg').innerHTML);

  if (__fails.length) { console.log('\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log('\\nHASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
