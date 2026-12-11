// Tes frontend preview nota di dalam Kasir (modal), bukan tab baru.
// - simpanDanPrint(): POST sukses -> modal #boxNota terbuka dengan iframe
//   #notaFrame src=/api/cetak?id=<notrans> (TANPA print=1 otomatis),
//   form Kasir tetap di-reset, banner sukses tetap tampil.
// - Keranjang kosong / pelanggan kosong / POST gagal -> modal TIDAK dibuka.
// - cetakDariPreview(): memanggil print() pada iframe nota.
// - tutupPratinjauNota(): modal tertutup & src iframe dikosongkan.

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
    const el = { sel, value: '', textContent: '', style:{}, dataset:{}, children:[], appendChild(){}, remove(){}, click(){}, focus(){}, querySelector(){return null}, querySelectorAll(){return []},
      classList: { _s:new Set(), add(c){this._s.add(c)}, remove(c){this._s.delete(c)}, toggle(c,f){ if(f===undefined){ this._s.has(c)?this._s.delete(c):this._s.add(c);} else { f?this._s.add(c):this._s.delete(c);} }, contains(c){return this._s.has(c)} } };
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
let __savedNotrans = 'ZZTRX-MODAL-001';
let __failPost = false;
let __iframePrintCalls = 0;
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  if (u === '/api/barang?page=1&per_page=500') {
    return { ok: true, status: 200, json: async () => [{ kode: 'BRG900', nama: 'Barang Uji TES', hrg_jual: 1000, hrg_beli: 0, kodesatuan: 'PCS', stok_awal: 0, stok_masuk: 0, stok_keluar: 0, stok_opname: 0 }] };
  }
  if (u === '/api/pelanggan') {
    return { ok: true, status: 200, json: async () => [{ kode: 'CUST900', nama: 'PELANGGAN UJI TES' }] };
  }
  if (u === '/api/transaksi') {
    if (__failPost) throw new Error('Simulasi gagal <uji>');
    return { ok: true, status: 201, json: async () => ({ ok: true, notrans: __savedNotrans, total: 1000 }) };
  }
  return { ok: true, status: 200, json: async () => ({}) };
};
let __item = { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 1, panjang: 0, lebar: 0, hrg_terjual: 1000, subtotal: 1000 };
(async function () {
  __fetchCalls = []; __opened = []; __failPost = false;
  await kasir();
  let h = reg('#page').innerHTML;
  check('kasir: modal preview #boxNota ada', h.includes('id="boxNota"'), h.slice(0, 300));
  check('kasir: iframe #notaFrame ada', h.includes('id="notaFrame"'), h.slice(0, 300));
  check('kasir: tombol Print di modal ada', h.includes('cetakDariPreview()'), h.slice(0, 300));
  check('kasir: tombol Tutup di modal ada', h.includes('tutupPratinjauNota()'), h.slice(0, 300));
  // Cascade CSS: .modal-backdrop.hidden harus menang atas display:flex
  const cssText = (typeof html !== 'undefined' && html) ? String(html) : '';
  check('css: .modal-backdrop.hidden{display:none} ada', cssText.includes('.modal-backdrop.hidden{display:none}'), 'cek stylesheet');
  // iframe fake: contentWindow.print harus bisa dipanggil
  reg('#notaFrame').contentWindow = { print(){ __iframePrintCalls++; } };
  reg('#boxNota').classList.add('hidden');

  // Sukses: POST -> modal terbuka (iframe src tanpa print=1), TANPA tab baru, form reset
  cart = [Object.assign({}, __item)];
  reg('#t_pel').value = 'CUST900';
  reg('#t_umuka').value = '200';
  reg('#t_bayar').value = '300';
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  const postCall = __fetchCalls.find(c => c.u === '/api/transaksi');
  check('simpan&print: POST transaksi terkirim', !!postCall, __fetchCalls.map(c=>c.u));
  check('simpan&print: modal terbuka (hidden dicabut)', !reg('#boxNota').classList.contains('hidden'), '');
  check('simpan&print: iframe src ke /api/cetak?id=NOTRANS', String(reg('#notaFrame').src||'') === '/api/cetak?id=' + __savedNotrans, reg('#notaFrame').src);
  check('simpan&print: src TANPA print=1 (tidak auto-print)', !String(reg('#notaFrame').src||'').includes('print=1'), reg('#notaFrame').src);
  check('simpan&print: TIDAK membuka tab baru', __opened.length === 0, __opened);
  check('simpan&print: form Kasir di-reset (umuka/bayar 0)', String(reg('#t_umuka').value) === '0' && String(reg('#t_bayar').value) === '0', [reg('#t_umuka').value, reg('#t_bayar').value]);
  check('simpan&print: banner sukses tampil', reg('#hasil').innerHTML.includes(__savedNotrans), reg('#hasil').innerHTML.slice(0,200));

  // Tombol Print di modal -> print() pada iframe
  __iframePrintCalls = 0;
  cetakDariPreview();
  check('cetakDariPreview: iframe.print() terpanggil 1x', __iframePrintCalls === 1, __iframePrintCalls);

  // Tutup -> modal hidden lagi, src dikosongkan
  tutupPratinjauNota();
  check('tutup: modal hidden lagi', reg('#boxNota').classList.contains('hidden'), '');
  check('tutup: iframe src dikosongkan', String(reg('#notaFrame').src||'') === '', reg('#notaFrame').src);

  // Keranjang kosong -> modal tidak dibuka, tidak ada POST
  cart = [];
  reg('#t_pel').value = 'CUST900';
  __fetchCalls = []; __opened = [];
  reg('#boxNota').classList.add('hidden');
  await simpanDanPrint();
  check('keranjang kosong: modal TIDAK dibuka', reg('#boxNota').classList.contains('hidden'), '');
  check('keranjang kosong: tidak ada POST & tidak ada tab', !__fetchCalls.find(c=>c.u==='/api/transaksi') && __opened.length === 0, __fetchCalls.map(c=>c.u));

  // Pelanggan kosong -> modal tidak dibuka
  cart = [Object.assign({}, __item)];
  reg('#t_pel').value = '';
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  check('pelanggan kosong: modal TIDAK dibuka', reg('#boxNota').classList.contains('hidden'), '');
  check('pelanggan kosong: tidak ada POST', !__fetchCalls.find(c=>c.u==='/api/transaksi'), __fetchCalls.map(c=>c.u));

  // POST gagal -> modal tidak dibuka, error tampil ter-escape
  cart = [Object.assign({}, __item)];
  reg('#t_pel').value = 'CUST900';
  __failPost = true;
  __fetchCalls = []; __opened = [];
  await simpanDanPrint();
  __failPost = false;
  check('POST gagal: modal TIDAK dibuka', reg('#boxNota').classList.contains('hidden'), '');
  check('POST gagal: error tampil ter-escape', reg('#hasil').innerHTML.includes('Gagal menyimpan') && !reg('#hasil').innerHTML.includes('<uji>'), reg('#hasil').innerHTML.slice(0,200));
  check('POST gagal: tidak ada tab baru', __opened.length === 0, __opened);

  if (__fails.length) { console.log(String.fromCharCode(10) + 'HASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log(String.fromCharCode(10) + 'HASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
const run = eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
