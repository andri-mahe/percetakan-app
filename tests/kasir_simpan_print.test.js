// Tes frontend tombol "Simpan Transaksi & Print" di Kasir.
// - Tombol ada di actions Kasir, onclick simpanDanPrint().
// - simpanDanPrint(): POST /api/transaksi (sama seperti simpanTransaksi),
//   lalu window.open('/api/cetak?id=<notrans>&print=1') untuk auto-print,
//   lalu resetFormKasirTotal() (form kosong, tanggal hari ini tetap).
// - Bila keranjang kosong / pelanggan belum dipilih: error, TIDAK membuka print.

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
let __opened = [];
window.open = function (u) { __opened.push(u); return { focus(){} }; };
globalThis.Blob = class { constructor(parts, opts){} };
globalThis.URL = { createObjectURL(){ return 'blob:uji'; }, revokeObjectURL(){} };
let __savedNotrans = 'ZZTRX-PRINT-001';
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = { ok: true };
  if (u === '/api/barang?page=1&per_page=500') {
    body = [{ kode: 'BRG900', nama: 'Barang Uji TES', hrg_jual: 1000, hrg_beli: 0, kodesatuan: 'PCS', stok_awal: 0, stok_masuk: 0, stok_keluar: 0, stok_opname: 0 }];
  } else if (u === '/api/pelanggan') {
    body = [{ kode: 'CUST900', nama: 'PELANGGAN UJI TES' }];
  } else if (u === '/api/transaksi') {
    body = { ok: true, notrans: __savedNotrans, total: 2000 };
  }
  return { ok: true, status: 200, json: async () => body };
};
(async function () {
  __fetchCalls = []; __opened = [];
  await kasir();
  let h = reg('#page').innerHTML;
  check('kasir: tombol Simpan Transaksi & Print ada', h.includes('Simpan Transaksi &amp; Print') && h.includes('simpanDanPrint()'), h.slice(0, 400));
  check('kasir: tombol Simpan Transaksi lama tetap ada', h.includes('Simpan Transaksi'), h.slice(0, 200));

  // Isi form kasir seperti user: pelanggan terpilih, 1 item di keranjang.
  reg('#t_pel').value = 'CUST900';
  reg('#t_brg').value = 'BRG900';
  reg('#t_jml').value = '2';
  cart = [{ kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 2, hrg_terjual: 1000, subtotal: 2000 }];
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  const postCall = __fetchCalls.find(c => c.u === '/api/transaksi');
  check('simpan&print: POST /api/transaksi terkirim', !!postCall, __fetchCalls);
  const sent = postCall ? JSON.parse(postCall.opts.body || '{}') : {};
  check('simpan&print: body pelanggan+detil benar', sent.kodepelanggan === 'CUST900' && Array.isArray(sent.detil) && sent.detil.length === 1, sent);
  check('simpan&print: nota dibuka sebagai preview modal (iframe, tanpa tab baru)', reg('#notaFrame').src === '/api/cetak?id=' + __savedNotrans && __opened.length === 0 && !reg('#boxNota').classList.contains('hidden'), [reg('#notaFrame').src, __opened]);
  check('simpan&print: keranjang dikosongkan', (cart || []).length === 0, cart);
  check('simpan&print: dropdown pelanggan kosong lagi', reg('#t_pel').value === '', reg('#t_pel').value);
  check('simpan&print: banner hasil tetap menampilkan notrans', reg('#hasil').innerHTML.includes(__savedNotrans) || reg('#page').innerHTML.includes('ZZTRX'), reg('#hasil').innerHTML.slice(0, 200));

  cart = [];
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  check('keranjang kosong: tidak ada POST transaksi', !__fetchCalls.find(c => c.u === '/api/transaksi'), __fetchCalls);
  check('keranjang kosong: print TIDAK dibuka', __opened.length === 0, __opened);

  cart = [{ kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 1, hrg_terjual: 1000, subtotal: 1000 }];
  reg('#t_pel').value = '';
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  check('pelanggan kosong: tidak ada POST transaksi', !__fetchCalls.find(c => c.u === '/api/transaksi'), __fetchCalls);
  check('pelanggan kosong: print TIDAK dibuka', __opened.length === 0, __opened);

  // Jalur gagal POST (review suggestion): fetch melempar -> error tampil,
  // print TIDAK dibuka, keranjang TIDAK ikut kosong.
  reg('#t_pel').value = 'CUST900';
  __fetchCalls = []; __opened = [];
  __origFetch = globalThis.fetch;
  globalThis.fetch = async function (u, opts) {
    __fetchCalls.push({ u, opts: opts || {} });
    if (u === '/api/transaksi') throw new Error('jaringan putus <uji>');
    return __origFetch(u, opts);
  };
  await simpanDanPrint();
  check('POST gagal: print TIDAK dibuka', __opened.length === 0, __opened);
  check('POST gagal: pesan error tampil (ter-escape)', reg('#hasil').innerHTML.includes('Gagal menyimpan') && !reg('#hasil').innerHTML.includes('<uji>'), reg('#hasil').innerHTML.slice(0, 200));
  check('POST gagal: keranjang tetap utuh', cart.length === 1, cart);
  globalThis.fetch = __origFetch;

  if (__fails.length) { console.log(String.fromCharCode(10) + 'HASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log(String.fromCharCode(10) + 'HASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
const run = eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
