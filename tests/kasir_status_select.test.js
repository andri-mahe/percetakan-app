// Tes frontend pemilihan Status (BELUM/SELESAI) di Kasir.
// - kasir() merender <select id="t_status"> dengan opsi BELUM & SELESAI,
//   default SELESAI.
// - simpanTransaksi()/simpanDanPrint() mengirim status dari select ke body POST.
// - resetFormKasirTotal() mengembalikan status ke default SELESAI.
// - resetTambahItem() (reset tingkat item) TIDAK mengubah status transaksi.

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
document.createElement = function () { return { href:'', download:'', click(){}, remove(){} }; };
document.body = { appendChild(){} };
window._laporan = null;
let __fetchCalls = [];
window.open = function (u) { return { focus(){} }; };
globalThis.Blob = class { constructor(parts, opts){} };
globalThis.URL = { createObjectURL(){ return 'blob:uji'; }, revokeObjectURL(){} };
let __savedNotrans = 'ZZTRX-STATUS-001';
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = { ok: true };
  if (u === '/api/barang?page=1&per_page=500') {
    body = [{ kode: 'BRG900', nama: 'Barang Uji TES', hrg_jual: 1000, hrg_beli: 0, kodesatuan: 'PCS', stok_awal: 0, stok_masuk: 0, stok_keluar: 0, stok_opname: 0 }];
  } else if (u === '/api/pelanggan') {
    body = [{ kode: 'CUST900', nama: 'PELANGGAN UJI TES' }];
  } else if (u === '/api/transaksi') {
    body = { ok: true, notrans: __savedNotrans, total: 1000 };
  }
  return { ok: true, status: 200, json: async () => body };
};
let __item = { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 1, panjang: 0, lebar: 0, hrg_terjual: 1000, subtotal: 1000 };
(async function () {
  await kasir();
  const h = reg('#page').innerHTML;
  check('kasir: select #t_status ada', h.includes('id="t_status"'), h.slice(0, 400));
  check('kasir: opsi BELUM ada', /<option[^>]*value=\\\"BELUM\\\"/.test(h) || h.includes('value=\\"BELUM\\"'), h.slice(0, 600));
  check('kasir: opsi SELESAI ada', h.includes('value=\\"SELESAI\\"'), h.slice(0, 600));
  check('kasir: default terpilih SELESAI', /<option[^>]*value=\\\"SELESAI\\\"[^>]*selected/.test(h), h.slice(0, 600));

  // simpanTransaksi mengirim status BELUM
  reg('#t_pel').value = 'CUST900';
  reg('#t_status').value = 'BELUM';
  cart = [Object.assign({}, __item)];
  __fetchCalls = [];
  await simpanTransaksi();
  let post = __fetchCalls.find(c => c.u === '/api/transaksi');
  let sent = post ? JSON.parse(post.opts.body || '{}') : {};
  check('simpanTransaksi: body status=BELUM', String(sent.status) === 'BELUM', sent);

  // simpanDanPrint juga mengirim status (SELESAI)
  reg('#t_pel').value = 'CUST900';
  reg('#t_status').value = 'SELESAI';
  cart = [Object.assign({}, __item)];
  __fetchCalls = [];
  await simpanDanPrint();
  post = __fetchCalls.find(c => c.u === '/api/transaksi');
  sent = post ? JSON.parse(post.opts.body || '{}') : {};
  check('simpanDanPrint: body status=SELESAI', String(sent.status) === 'SELESAI', sent);

  // resetFormKasirTotal -> status kembali default SELESAI
  reg('#t_status').value = 'BELUM';
  resetFormKasirTotal();
  check('resetFormKasirTotal: status kembali SELESAI', String(reg('#t_status').value) === 'SELESAI', reg('#t_status').value);

  // resetTambahItem (reset item) TIDAK mengubah status
  reg('#t_status').value = 'BELUM';
  resetTambahItem();
  check('resetTambahItem: status transaksi TIDAK berubah', String(reg('#t_status').value) === 'BELUM', reg('#t_status').value);

  if (__fails.length) { console.log(String.fromCharCode(10) + 'HASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log(String.fromCharCode(10) + 'HASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
