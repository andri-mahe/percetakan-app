// Tes export Excel laporan: file harus berupa workbook SpreadsheetML (.xls)
// yang terbaca rapi di Excel/LibreOffice — bukan CSV titik-koma.
// Menjalankan exportLaporanExcel() ASLI dari public/index.html, menangkap Blob-nya.

const fs = require('fs');
const path = require('path');

class FakeClassList {
  constructor(el) { this.el = el; }
  add(c) { this.el._cls.add(c); }
  remove(c) { this.el._cls.delete(c); }
  toggle(c) { this.el._cls.has(c) ? this.el._cls.delete(c) : this.el._cls.add(c); }
  contains(c) { return this.el._cls.has(c); }
}
class FakeEl {
  constructor(tag, id) {
    this.tagName = (tag || 'div').toUpperCase();
    this.id = id || '';
    this._cls = new Set();
    this.classList = new FakeClassList(this);
    this._value = '';
    this.innerHTML = '';
    this.textContent = '';
    this.dataset = {};
    this.children = [];
    this.onclick = null;
    this.href = '';
    this.download = '';
  }
  querySelector(sel) {
    const id = sel.startsWith('#') ? sel.slice(1) : sel;
    const hit = this.children.find(c => c.id === id);
    return hit || new FakeEl('input');
  }
  appendChild(c) { this.children.push(c); return c; }
  remove() {}
  click() { this._clicked = true; }
  focus() {}
  scrollIntoView() {}
}
class FakeDocument {
  constructor() { this.byId = {}; this.all = []; this.body = new FakeEl('body'); }
  register(el) { if (el.id) this.byId['#' + el.id] = el; this.all.push(el); return el; }
  querySelector(sel) { return this.byId[sel] || null; }
  querySelectorAll(sel) {
    if (sel === '#menu button') return this.all.filter(e => e.tagName === 'BUTTON' && e.dataset && e.dataset.t !== undefined);
    return [];
  }
  getElementById(id) { return this.byId['#' + id] || null; }
  createElement(tag) { return new FakeEl(tag); }
}

const html = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error('script tidak ditemukan'); process.exit(2); }
let code = m[1];
code = code.replace(/\(function\(\)\{[^}]*apiGet[^}]*\}\)\(\);/, '');
code = code.replace(/setInterval\([^;]*;/, '');

const doc = new FakeDocument();
const els = {};
['page', 'msg', 'jam'].forEach((id) => { els[id] = doc.register(new FakeEl('div', id)); });
global.document = doc;
global.window = global;
global.setTimeout = (fn) => 0;
global.setInterval = () => 0;
global.URLSearchParams = URLSearchParams;

const LAP = {
  per_bulan: [
    { bulan: '2026-12', jml: 33, penjualan_barang: 5564260, jasa: 0, biaya_lain: 0, diskon: 0, total: 5564260, selisih: 0 },
    { bulan: '2026-11', jml: 474, penjualan_barang: 57967011, jasa: 0, biaya_lain: 0, diskon: 10000, total: 57957011, selisih: 0 },
  ],
  per_kel_bulanan: [
    { bulan: '2026-12', kodekelompok: '01', namakelompok: 'MMT', jmltrx: 22, penjualan_barang: 2306710, jasa: 0, biaya_lain: 0, diskon: 0, total: 2306710,
      produk: [{ namabarang: 'Mmt 280G', kodebarang: 'BRG001', qty: 32, subtotal: 1623585 }] },
  ],
  per_barang: [
    { kodebarang: 'BRG001', namabarang: 'Mmt 280G (Banner)', jml_transaksi: 10, qty: 32, pendapatan_barang: 1623585 },
  ],
  per_hari: [
    { tgl: '2026-12-04', jml: 33, penjualan_barang: 5564260, jasa: 0, biaya_lain: 0, diskon: 0, omzet: 5564260, selisih: 0 },
  ],
  per_kel_harian: [
    { tgl: '2026-12-04', kodekelompok: '01', namakelompok: 'MMT', jmltrx: 20, penjualan_barang: 2000000, jasa: 0, biaya_lain: 0, diskon: 0, total: 2000000,
      produk: [{ namabarang: 'Mmt 280G', kodebarang: 'BRG001', qty: 10, subtotal: 500000 }] },
  ],
  terlaris: [{ kodebarang: 'BRG001', namabarang: 'Mmt 280G (Banner)', qty: 32, nilai: 1623585 }],
};

global.fetch = async (url, opt) => {
  const u = String(url);
  if (u.startsWith('/api/laporan')) return { ok: true, json: async () => LAP };
  return { ok: true, json: async () => ({}) };
};
global.alert = () => {};

let capturedBlob = null;
const RealBlob = Blob;
global.Blob = class extends RealBlob {
  constructor(parts, opts) { super(parts, opts); capturedBlob = { parts, opts, text: parts.join('') }; }
};
global.URL.createObjectURL = () => 'blob:fake';
global.URL.revokeObjectURL = () => {};

const testCode = `
(function(){
  var failures = [];
  function check(name, cond, detail) {
    if (cond) console.log('PASS  ' + name);
    else { console.log('FAIL  ' + name + (detail ? '  -> ' + detail : '')); failures.push(name); }
  }
  return (async function(){
    check('fungsi exportLaporanExcel() ada', typeof exportLaporanExcel === 'function');
    window._laporan = null;
    await exportLaporanExcel();
    var x = window.__captured();
    check('Blob export tertangkap', !!x);
    if (!x) { console.log('\\\\n1 tes GAGAL'); process.exit(1); }
    check('tipe MIME Excel', (x.opts && x.opts.type || '').includes('application/vnd.ms-excel'), x.opts && x.opts.type);
    var t = x.text;
    check('isi adalah workbook Excel (xml header + Workbook)', t.includes('<?xml') && t.includes('<Workbook') && t.includes('urn:schemas-microsoft-com:office:excel'));
    check('BUKAN CSV titik-koma lama (_csvCell)', !t.includes('\"Bulan\";'));
    check('ada sheet Laporan Percetakan', t.includes('Worksheet ss:Name='));
    check('judul section ada & utuh', t.includes('Keuangan Bulanan'));
    check('header kolom lengkap terbaca (Total Keseluruhan, Penjualan Barang)', t.includes('Total Keseluruhan') && t.includes('Penjualan Barang'));
    check('angka uang memakai format ribuan #,##0', t.includes('#,##0'));
    check('angka poin 5564260 tampil apa adanya di XML', t.includes('5564260'));
    check('lebar kolom didefinisikan (ss:Width / Column)', /ss:Width=/.test(t) || t.includes('<Column'));
    check('selisih 0 tertulis', t.includes('>0<') || t.includes('>0</Cell>') || />0\\s*</.test(t));
    // XML harus well-formed kasar: tag Workbook ditutup
    check('Workbook ditutup dengan benar', t.includes('</Workbook>'));
    if (failures.length) { console.log('\\\\n' + failures.length + ' tes GAGAL'); process.exit(1); }
    console.log('\\\\nSEMUA TES EXPORT EXCEL LULUS');
  })();
})();
`;
global.__captured = () => capturedBlob;
window.__captured = () => capturedBlob;
const run = eval(code + String.fromCharCode(10) + ';' + testCode);
Promise.resolve(run).catch(e => { console.error('ERROR TES:', e); process.exit(2); });
