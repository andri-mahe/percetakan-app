// Tes frontend input Uang Muka & Bayar di Kasir.
// - kasir() merender field #t_umuka dan #t_bayar.
// - renderCart() totbar menampilkan Kekurangan (total-umuka-bayar) live,
//   dan Kembalian bila umuka+bayar melebihi total.
// - simpanTransaksi()/simpanDanPrint() mengirim uangmuka, bayar, kembalian.
// - resetTambahItem() & resetFormKasirTotal() mengosongkan kedua field.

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
let __savedNotrans = 'ZZTRX-UMBYR-001';
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = { ok: true };
  if (u === '/api/barang?page=1&per_page=500') {
    body = [{ kode: 'BRG900', nama: 'Barang Uji TES', hrg_jual: 1000, hrg_beli: 0, kodesatuan: 'PCS', stok_awal: 0, stok_masuk: 0, stok_keluar: 0, stok_opname: 0 }];
  } else if (u === '/api/pelanggan') {
    body = [{ kode: 'CUST900', nama: 'PELANGGAN UJI TES' }];
  } else if (u === '/api/transaksi') {
    body = { ok: true, notrans: __savedNotrans, total: 34250 };
  }
  return { ok: true, status: 200, json: async () => body };
};
let __item = { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 1, panjang: 0, lebar: 0, hrg_terjual: 34250, subtotal: 34250 };
(async function () {
  __fetchCalls = []; __opened = [];
  await kasir();
  let h = reg('#page').innerHTML;
  check('kasir: field Uang Muka (#t_umuka) ada', h.includes('id="t_umuka"') && h.includes('Uang Muka'), h.slice(0, 300));
  check('kasir: field Bayar (#t_bayar) ada', h.includes('id="t_bayar"') && h.includes('Bayar (Rp)'), h.slice(0, 300));

  // Total 34.250, UM 5.000, Bayar 10.000 -> Kekurangan 19.250 di totbar
  cart = [Object.assign({}, __item)];
  reg('#t_umuka').value = '5000';
  reg('#t_bayar').value = '10000';
  renderCart();
  let tot = reg('#cartBox').innerHTML;
  check('totbar: Uang Muka 5.000 tampil', tot.includes('Uang Muka') && tot.includes('5.000'), tot.slice(0, 400));
  check('totbar: Bayar 10.000 tampil', tot.includes('Bayar') && tot.includes('10.000'), tot.slice(0, 400));
  check('totbar: Kekurangan 19.250 tampil', tot.includes('Kekurangan') && tot.includes('19.250'), tot.slice(0, 400));

  // Kelebihan bayar: UM 5.000 + Bayar 30.000 = 35.000 > 34.250 -> Kembalian 750
  reg('#t_bayar').value = '30000';
  renderCart();
  tot = reg('#cartBox').innerHTML;
  check('totbar: Kembalian 750 tampil saat lebih bayar', tot.includes('Kembalian') && tot.includes('750'), tot.slice(0, 400));

  // simpanDanPrint mengirim uangmuka, bayar, kembalian dengan benar
  reg('#t_pel').value = 'CUST900';
  reg('#t_umuka').value = '5000';
  reg('#t_bayar').value = '10000';
  cart = [Object.assign({}, __item)];
  renderCart();
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  const postCall = __fetchCalls.find(c => c.u === '/api/transaksi');
  const sent = postCall ? JSON.parse(postCall.opts.body || '{}') : {};
  check('simpan&print: body uangmuka=5000', Number(sent.uangmuka) === 5000, sent);
  check('simpan&print: body bayar=10000', Number(sent.bayar) === 10000, sent);
  check('simpan&print: body kembalian=0', Number(sent.kembalian || 0) === 0, sent);
  check('simpan&print: nota dibuka sebagai preview modal (iframe, tanpa tab baru)', reg('#notaFrame').src === '/api/cetak?id=' + __savedNotrans && __opened.length === 0 && !reg('#boxNota').classList.contains('hidden'), [reg('#notaFrame').src, __opened]);

  // simpanTransaksi biasa juga mengirim ketiganya (kasus lebih bayar)
  reg('#t_pel').value = 'CUST900';
  reg('#t_umuka').value = '5000';
  reg('#t_bayar').value = '30000';
  cart = [Object.assign({}, __item)];
  __fetchCalls = []; __opened = [];
  await simpanTransaksi();
  const postCall2 = __fetchCalls.find(c => c.u === '/api/transaksi');
  const sent2 = postCall2 ? JSON.parse(postCall2.opts.body || '{}') : {};
  check('simpan biasa: body uangmuka=5000 bayar=30000', Number(sent2.uangmuka) === 5000 && Number(sent2.bayar) === 30000, sent2);
  check('simpan biasa: body kembalian=750', Number(sent2.kembalian) === 750, sent2);

  // resetTambahItem mengosongkan kedua field (pola Jasa/Biaya Lain)
  reg('#t_umuka').value = '5000';
  reg('#t_bayar').value = '10000';
  resetTambahItem();
  check('resetTambahItem: #t_umuka kosong/0', String(reg('#t_umuka').value) === '0' || reg('#t_umuka').value === '', reg('#t_umuka').value);
  check('resetTambahItem: #t_bayar kosong/0', String(reg('#t_bayar').value) === '0' || reg('#t_bayar').value === '', reg('#t_bayar').value);

  // resetFormKasirTotal juga mengosongkan keduanya
  reg('#t_umuka').value = '7000';
  reg('#t_bayar').value = '9000';
  resetFormKasirTotal();
  check('resetTotal: #t_umuka kosong/0', String(reg('#t_umuka').value) === '0' || reg('#t_umuka').value === '', reg('#t_umuka').value);
  check('resetTotal: #t_bayar kosong/0', String(reg('#t_bayar').value) === '0' || reg('#t_bayar').value === '', reg('#t_bayar').value);
  check('resetTotal: keranjang kosong', (cart || []).length === 0, cart);

  if (__fails.length) { console.log(String.fromCharCode(10) + 'HASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log(String.fromCharCode(10) + 'HASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
const run = eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
