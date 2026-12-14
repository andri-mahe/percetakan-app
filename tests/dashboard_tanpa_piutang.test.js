// Tes dashboard: kartu "Piutang belum lunas" TIDAK ditampilkan.
// Menjalankan fungsi ASLI dash() dari public/index.html dengan DOM palsu minimal.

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
  }
  querySelector(sel) {
    const id = sel.startsWith('#') ? sel.slice(1) : sel;
    const hit = this.children.find(c => c.id === id);
    return hit || new FakeEl('input');
  }
  focus() {}
  scrollIntoView() {}
}
class FakeDocument {
  constructor() { this.byId = {}; this.all = []; }
  register(el) { if (el.id) this.byId['#' + el.id] = el; this.all.push(el); return el; }
  querySelector(sel) { return this.byId[sel] || null; }
  querySelectorAll(sel) {
    if (sel === '#menu button') return this.all.filter(e => e.tagName === 'BUTTON' && e.dataset && e.dataset.t !== undefined);
    return [];
  }
  getElementById(id) { return this.byId['#' + id] || null; }
}

const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error('script tidak ditemukan'); process.exit(2); }
let code = m[1];
code = code.replace(/\(function\(\)\{[^}]*apiGet[^}]*\}\)\(\);/, '');
code = code.replace(/setInterval\([^;]*;/, '');

const doc = new FakeDocument();
const els = {};
['page', 'msg', 'jam', 'trxBox'].forEach((id) => { els[id] = doc.register(new FakeEl('div', id)); });
global.document = doc;
global.window = global;
global.setTimeout = (fn) => 0;
global.setInterval = () => 0;
global.URLSearchParams = URLSearchParams;

const DASH = {
  trans_hari_ini: 3,
  omzet_hari_ini: 362000,
  total_barang: 99,
  total_pelanggan: 433,
  piutang: 123456,
  piutang_count: 7,
  terakhir: [
    { notrans: 'TJ2612-00033', tgltrans: '2026-12-04', nama_pelanggan: 'BENHARD', kodepelanggan: 'C2611001', total: 141950, status: 'SELESAI' },
  ],
};

global.fetch = async (url, opt) => {
  const u = String(url);
  if (u.startsWith('/api/dashboard')) return { ok: true, json: async () => DASH };
  return { ok: true, json: async () => ({}) };
};
global.alert = () => {};

const testCode = `
(function(){
  var failures = [];
  function check(name, cond, detail) {
    if (cond) console.log('PASS  ' + name);
    else { console.log('FAIL  ' + name + (detail ? '  -> ' + detail : '')); failures.push(name); }
  }
  return (async function(){
    check('fungsi dash() ada', typeof dash === 'function');
    await dash();
    var pageHtml = document.querySelector('#page').innerHTML + document.querySelector('#trxBox').innerHTML;
    check('kartu Piutang belum lunas TIDAK tampil', !pageHtml.includes('Piutang belum lunas'), 'teks piutang masih ada di dashboard');
    check('kartu Transaksi hari ini tetap tampil', pageHtml.includes('Transaksi hari ini'));
    check('kartu Omzet hari ini tetap tampil', pageHtml.includes('Omzet hari ini'));
    check('kartu Total barang tetap tampil', pageHtml.includes('Total barang'));
    check('kartu Total pelanggan tetap tampil', pageHtml.includes('Total pelanggan'));
    check('tabel Daftar Transaksi tetap tampil', pageHtml.includes('Daftar Transaksi') && pageHtml.includes('TJ2612-00033'));
    if (failures.length) { console.log('\\\\n' + failures.length + ' tes GAGAL'); process.exit(1); }
    console.log('\\\\nSEMUA TES DASHBOARD LULUS');
  })();
})();
`;
const run = eval(code + String.fromCharCode(10) + ';' + testCode);
Promise.resolve(run).catch(e => { console.error('ERROR TES:', e); process.exit(2); });
