// Tes frontend: box pratinjau nota di halaman Detail Transaksi (seperti Kasir).
// - Tombol "Pratinjau nota" / Cetak di detail membuka modal #boxNota dengan
//   iframe #notaFrame berisi /api/cetak?id=<notrans> (tanpa &print=1).
// - Tombol lama berbentuk <a target="_blank"> "Cetak faktur" TIDAK lagi jadi
//   jalur utama dari detail (klik membuka modal, bukan tab baru).
// - Tombol Print, Tutup, dan "Buka di tab baru" di dalam modal berfungsi.
// - Modal tetap bisa dipakai ulang untuk transaksi lain (Tutup mengosongkan src).

const fs = require('fs');
const path = require('path');

const htmlPath = path.join(__dirname, '..', 'public', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
let code = m ? m[1] : '';
code = code
  .replace(/\$\('#jam'\)[^\n;]*;?/, '')
  .replace(/setInterval\([\s\S]*?\);/, '')
  .replace(/document\.querySelectorAll\('#menu button'\)\.forEach[\s\S]*?;\\n/, '')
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
    const classes = new Set();
    const el = { sel, value: '', textContent: '', style:{}, dataset:{}, children:[], appendChild(){}, remove(){}, click(){}, focus(){}, contentWindow:{ _printed:0, print(){ this._printed++; } }, querySelector(){return null}, querySelectorAll(){return []},
      classList: { add(c){ classes.add(c); }, remove(c){ classes.delete(c); }, toggle(c){ classes.has(c)?classes.delete(c):classes.add(c); }, contains(c){ return classes.has(c); } } };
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
  notrans: 'ZZTRX-PREVIEW-001', tgltrans: '2026-12-12', jns: 'JUAL',
  kodepelanggan: 'CUST900', nama_pelanggan: 'PELANGGAN UJI',
  jasadesain: 0, biayalain: 0, diskon: 0, total: 34250, uangmuka: 5000, bayar: 10000, kembalian: 0,
  status: 'BELUM', detil: [
    { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 1, hrg_terjual: 34250, subtotal: 34250 }
  ]
};
globalThis.fetch = async function (u, opts) {
  let body = null;
  if (u.indexOf('/api/transaksi?id=') === 0) body = __trx;
  else if (u === '/api/dashboard') body = { trans_hari_ini: 0, omzet_hari_ini: 0, total_barang: 1, total_pelanggan: 1, terakhir: [] };
  else body = { ok: true };
  return { ok: true, status: 200, json: async () => body };
};

(async function () {
  // 0. Detail memuat box pratinjau nota + tombol untuk membukanya
  await bukaTransaksi(__trx.notrans);
  let h = reg('#page').innerHTML;
  check('detail: box pratinjau #boxNota ada', h.includes('id="boxNota"'), h.slice(0, 700));
  check('detail: iframe #notaFrame ada', h.includes('id="notaFrame"'), h.slice(0, 700));
  check('detail: ada tombol buka pratinjau', h.includes('pratinjauNotaDetail()'), h.slice(0, 700));
  check('detail: judul pratinjau ada', h.includes('id="notaJudul"'), h.slice(0, 700));
  check('detail: link tab baru di dalam modal', h.includes('id="notaLinkTab"'), h.slice(0, 700));

  // 1. Klik pratinjau: modal terbuka, iframe terisi URL cetak (tanpa auto-print)
  reg('#boxNota').classList.add('hidden');
  bukaPratinjauNota(__trx.notrans);
  check('klik pratinjau: modal terbuka (hidden lepas)', !reg('#boxNota').classList.contains('hidden'), '');
  check('klik pratinjau: iframe src = /api/cetak?id=notrans', reg('#notaFrame').src === '/api/cetak?id=' + encodeURIComponent(__trx.notrans), reg('#notaFrame').src);
  check('klik pratinjau: TANPA &print=1', reg('#notaFrame').src.indexOf('print=') === -1, reg('#notaFrame').src);
  check('klik pratinjau: judul = notrans', reg('#notaJudul').textContent === __trx.notrans, reg('#notaJudul').textContent);
  check('klik pratinjau: link tab baru terisi', reg('#notaLinkTab').href === '/api/cetak?id=' + encodeURIComponent(__trx.notrans), reg('#notaLinkTab').href);

  // 2. Print dari modal memanggil print() iframe
  const fr = reg('#notaFrame');
  fr.contentWindow._printed = 0;
  cetakDariPreview();
  check('print modal: iframe.print() dipanggil', fr.contentWindow._printed === 1, fr.contentWindow._printed);

  // 3. Tutup: modal tersembunyi lagi, iframe dikosongkan
  tutupPratinjauNota();
  check('tutup: modal hidden lagi', reg('#boxNota').classList.contains('hidden'), '');
  check('tutup: iframe src kosong', !reg('#notaFrame').src, reg('#notaFrame').src);

  // 4. Bisa dipakai ulang untuk transaksi lain
  bukaPratinjauNota('ZZTRX-PREVIEW-002');
  check('pakai ulang: src berganti', reg('#notaFrame').src === '/api/cetak?id=ZZTRX-PREVIEW-002', reg('#notaFrame').src);
  check('pakai ulang: modal terbuka lagi', !reg('#boxNota').classList.contains('hidden'), '');

  // 5. Wrapper detail: memakai _trxDetail yang sedang dibuka
  tutupPratinjauNota();
  await bukaTransaksi(__trx.notrans);
  pratinjauNotaDetail();
  check('wrapper detail: modal terbuka untuk transaksi aktif', !reg('#boxNota').classList.contains('hidden') && reg('#notaFrame').src === '/api/cetak?id=' + encodeURIComponent(__trx.notrans), reg('#notaFrame').src);

  // 6. Guard: tanpa transaksi terbuka -> error, modal tetap tertutup, src tidak terisi
  _trxDetail = null;
  __registered = {};
  reg('#boxNota').classList.add('hidden');
  pratinjauNotaDetail();
  check('guard detail: modal tetap tertutup', reg('#boxNota').classList.contains('hidden'), '');
  check('guard detail: iframe tidak terisi', !reg('#notaFrame').src, reg('#notaFrame').src);
  check('guard detail: pesan error tampil', reg('#msg').innerHTML.includes('belum dibuka'), reg('#msg').innerHTML);
  _trxDetail = __trx;

  // 7. Modal ter-recreate (hidden + kosong) setelah detail di-render ulang
  await bukaTransaksi(__trx.notrans);
  const h2 = reg('#page').innerHTML;
  check('render ulang: box nota ada lagi (hidden)', h2.includes('id="boxNota"') && h2.includes('modal-backdrop hidden'), h2.slice(0, 200));
  check('render ulang: iframe kosong', !reg('#notaFrame').src, reg('#notaFrame').src);

  if (__fails.length) { console.log('\\\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log('\\\\nHASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
