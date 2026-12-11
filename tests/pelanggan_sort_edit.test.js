// Tes halaman Pelanggan: sort/filter kode pelanggan + form tambah & edit.
// Menjalankan fungsi ASLI dari public/index.html dengan DOM palsu.
// PENTING: kode halaman + tes dijalankan dalam SATU eval agar binding
// `let _pelF` dsb. adalah binding yang sama (seperti satu <script> di browser).

// ---------- DOM palsu minimal ----------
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
    this._innerHTML = '';
    this.textContent = '';
    this._options = [];
    this.dataset = {};
    this.children = [];
  }
  set innerHTML(v) {
    this._innerHTML = v || '';
    this._options = [];
    if (this.tagName === 'SELECT') {
      const re = /<option[^>]*value="([^"]*)"[^>]*>([\s\S]*?)<\/option>/g;
      let mm;
      while ((mm = re.exec(this._innerHTML)) !== null) this._options.push({ value: mm[1], label: mm[2] });
      if (this._options.length) this._value = this._options[0].value; else this._value = '';
    }
    const reId = /<(input|select|button|textarea|p|div|span)[^>]*\bid="([^"]+)"/g;
    let mm;
    while ((mm = reId.exec(this._innerHTML)) !== null) {
      const child = new FakeEl(mm[1], mm[2]);
      this.children.push(child);
      if (!global.__doc.byId['#' + mm[2]]) global.__doc.register(child);
    }
  }
  get innerHTML() { return this._innerHTML; }
  set value(v) {
    this._value = v;
    if (this.tagName === 'SELECT' && this._options && this._options.length) {
      if (!this._options.some(o => o.value === v)) this._value = '';
    }
  }
  get value() { return this._value; }
  focus() {}
  querySelector(sel) {
    const id = sel.startsWith('#') ? sel.slice(1) : sel;
    const hit = this.children.find(c => c.id === id);
    return hit || new FakeEl('input');
  }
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

// ---------- ekstrak script halaman ----------
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error('script tidak ditemukan'); process.exit(2); }
let code = m[1];
code = code.replace(/\(function\(\)\{[^}]*apiGet[^}]*\}\)\(\);/, '');
code = code.replace(/setInterval\([^;]*;/, '');

const doc = new FakeDocument();
global.__doc = doc;
const els = {};
['page', 'msg', 'jam'].forEach((id) => { els[id] = doc.register(new FakeEl('div', id)); });
global.document = doc;
global.window = global;

const DATA = [
  { kode: 'CUST316', nama: '4', alamat: '', kota: '', provinsi: '', telp1: '', telp2: '', email: '', min_beli: 0, aktif: 1 },
  { kode: 'C2612001', nama: 'ANDRI', alamat: 'Jl. Lama', kota: 'Kota Lama', provinsi: '', telp1: '0811', telp2: '', email: '', min_beli: 0, aktif: 1 },
  { kode: 'C2611290', nama: 'ABABIL', alamat: '', kota: '', provinsi: '', telp1: '', telp2: '', email: '', min_beli: 0, aktif: 1 },
  { kode: 'CL001', nama: 'CL BARU', alamat: '', kota: '', provinsi: '', telp1: '', telp2: '', email: '', min_beli: 0, aktif: 1 },
  { kode: 'x' + String.fromCharCode(92,39) + ');alert(1);//', nama: 'PAYLOAD', alamat: '', kota: '', provinsi: '', telp1: '', telp2: '', email: '', min_beli: 0, aktif: 1 },
];
const calls = [];
function jenisDariKode(k) {
  k = String(k || '').toUpperCase();
  if (k.startsWith('C.AGENT')) return 'C.AGENT';
  if (k.startsWith('CUST')) return 'CUST';
  if (k.startsWith('CL') && /^\d+$/.test(k.slice(2))) return 'CL';
  if (k.startsWith('CS') && /^\d+$/.test(k.slice(2))) return 'CS';
  if (/^C\d+$/.test(k)) return 'C';
  return '';
}
global.fetch = async (url, opt) => {
  calls.push({ url, opt });
  const u = String(url);
  if (u.startsWith('/api/pelanggan') && (!opt || !opt.method || opt.method === 'GET')) {
    const qs = new URLSearchParams(u.split('?')[1] || '');
    let rows = DATA.slice();
    const jenis = (qs.get('jenis') || '').toUpperCase();
    if (jenis) rows = rows.filter(r => jenisDariKode(r.kode) === jenis);
    const q = (qs.get('q') || '').toLowerCase();
    if (q) rows = rows.filter(r => (r.nama + ' ' + r.kode).toLowerCase().includes(q));
    const sort = qs.get('sort') || 'nama';
    const desc = (qs.get('arah') || 'asc') === 'desc';
    rows.sort((a, b) => {
      const ka = sort === 'kode' ? a.kode : (a.nama + '|' + a.kode);
      const kb = sort === 'kode' ? b.kode : (b.nama + '|' + b.kode);
      return (ka < kb ? -1 : ka > kb ? 1 : 0) * (desc ? -1 : 1);
    });
    return { ok: true, json: async () => rows };
  }
  if (u === '/api/pelanggan' && opt && opt.method === 'POST') {
    const body = JSON.parse(opt.body || '{}');
    return { ok: true, json: async () => ({ ok: true, kode: body.kode || 'CUST317' }) };
  }
  return { ok: true, json: async () => ({}) };
};
global.alert = () => {};
global.setTimeout = (fn) => 0;
global.setInterval = () => 0;
global.URLSearchParams = URLSearchParams;

// ---------- bagian tes: digabung ke eval yang sama dengan kode halaman ----------
const testCode = `
(function(){
  var failures = [];
  function check(name, cond, detail) {
    if (cond) console.log('PASS  ' + name);
    else { console.log('FAIL  ' + name + (detail ? '  -> ' + detail : '')); failures.push(name); }
  }
  function $(id) { return document.querySelector('#' + id); }
  return (async function(){
    check('fungsi pelanggan() ada', typeof pelanggan === 'function');
    check('fungsi terapkanPelanggan() ada', typeof terapkanPelanggan === 'function');
    check('fungsi editPelanggan() ada', typeof editPelanggan === 'function');
    check('fungsi editPelangganIdx() ada', typeof editPelangganIdx === 'function');
    check('fungsi simpanPelanggan() ada', typeof simpanPelanggan === 'function');
    check('fungsi tambahPelangganBaruForm() ada', typeof tambahPelangganBaruForm === 'function');

    _pelF = {sort:'nama',arah:'asc',jenis:'',q:''};
    await pelanggan();
    var pageHtml = document.querySelector('#page').innerHTML;
    check('halaman punya kontrol Urutkan', pageHtml.includes('Urutkan') && pageHtml.includes('id="pel_sort"'), 'pel_sort tidak ada');
    check('halaman punya kontrol Arah', pageHtml.includes('id="pel_arah"'), 'pel_arah tidak ada');
    check('halaman punya kontrol Jenis kode', pageHtml.includes('id="pel_jenis"'), 'pel_jenis tidak ada');
    check('label jenis cust ada', pageHtml.includes('cust — pelanggan lama'));
    check('label jenis c.agent ada', pageHtml.includes('c.agent'));
    check('label jenis cl ada', pageHtml.includes('cl — pelanggan baru ditawari/dichat langsung admin'));
    check('label jenis cs ada', pageHtml.includes('cs — pelanggan lama bumdes/anton'));
    check('halaman punya tombol Tambah Pelanggan', pageHtml.includes('Tambah Pelanggan') && pageHtml.includes('tambahPelangganBaruForm'));
    check('tabel punya tombol Edit berbasis index', pageHtml.includes('editPelangganIdx('), 'editPelangganIdx tidak ada di tabel');
    check('kode payload tidak masuk ke onclick inline', !pageHtml.includes("editPelanggan('x"), 'payload kode bocor ke onclick');
    check('daftar tampil semua (default)', pageHtml.includes('ABABIL') && pageHtml.includes('CL BARU'));
    var payloadIdx = _pelRows.findIndex(v => v.nama === 'PAYLOAD');
    editPelangganIdx(payloadIdx);
    check('edit via index tetap membaca kode payload sebagai data, bukan JS', ($('p_kode') || {}).value === ('x' + String.fromCharCode(92,39) + ');alert(1);//'), 'p_kode=' + ($('p_kode') || {}).value);

    _pelF = {sort:'kode',arah:'desc',jenis:'C',q:''};
    await pelanggan();
    pageHtml = document.querySelector('#page').innerHTML;
    check('filter jenis C hanya tampilkan deret lama', pageHtml.includes('C2612001') && pageHtml.includes('C2611290') && !pageHtml.includes('CUST316') && !pageHtml.includes('CL001'));
    var i2001 = pageHtml.indexOf('C2612001'), i1290 = pageHtml.indexOf('C2611290');
    check('sort kode desc: C2612001 sebelum C2611290', i2001 > -1 && i1290 > -1 && i2001 < i1290);

    editPelanggan('C2612001');
    check('edit mengisi kode (readonly)', $('p_kode') && $('p_kode').value === 'C2612001', 'p_kode=' + ($('p_kode') || {}).value);
    check('edit mengisi nama', $('p_nama') && $('p_nama').value === 'ANDRI');
    check('edit mengisi alamat/kota/telp', $('p_alamat') && $('p_alamat').value === 'Jl. Lama' && $('p_kota').value === 'Kota Lama' && $('p_telp1').value === '0811');
    editPelanggan('C2611290');
    check('klik Edit kedua tetap menampilkan form (bukan toggle sembunyi)', $('p_form') && !($('p_form').classList.contains('hidden')) && $('p_kode').value === 'C2611290', 'p_kode=' + ($('p_kode') || {}).value);
    tambahPelangganBaruForm();
    check('klik Tambah saat form terbuka tetap menampilkan form kosong', $('p_form') && !($('p_form').classList.contains('hidden')) && $('p_kode').value === '', 'p_kode=' + ($('p_kode') || {}).value);
    editPelanggan('C2612001');

    window.__calls.length = 0;
    $('p_nama').value = 'ANDRI EDIT';
    await simpanPelanggan();
    var post = window.__calls.find(c => c.url === '/api/pelanggan' && c.opt && c.opt.method === 'POST');
    check('simpan edit memanggil POST /api/pelanggan', !!post);
    if (post) {
      var body = JSON.parse(post.opt.body);
      check('POST edit berisi kode lama + nama baru', body.kode === 'C2612001' && body.nama === 'ANDRI EDIT', JSON.stringify(body));
    }
    check('pesan sukses tertulis ke #p_hasil hasil render ulang', (($('p_hasil') || {}).textContent || '').includes('Tersimpan: ANDRI EDIT'), 'p_hasil=' + (($('p_hasil') || {}).textContent || ''));

    tambahPelangganBaruForm();
    check('form tambah mengosongkan kode', ($('p_kode') || {}).value === '');
    $('p_nama').value = 'PELANGGAN BARU';
    $('p_jenis').value = 'CL';
    window.__calls.length = 0;
    await simpanPelanggan();
    var post2 = window.__calls.find(c => c.url === '/api/pelanggan' && c.opt && c.opt.method === 'POST');
    check('simpan tambah memanggil POST', !!post2);
    if (post2) {
      var body2 = JSON.parse(post2.opt.body);
      check('POST tambah berisi jeniskode CL & kode kosong', (body2.kode || '') === '' && (body2.jeniskode || '').toUpperCase() === 'CL', JSON.stringify(body2));
    }

    if (failures.length) { console.log('\\n' + failures.length + ' tes GAGAL'); process.exit(1); }
    console.log('\\nSEMUA TES HALAMAN PELANGGAN LULUS');
  })();
})();
`;
global.__calls = calls;
window.__calls = calls;
const run = eval(code + '\n;' + testCode);
Promise.resolve(run).catch(e => { console.error('ERROR TES:', e); process.exit(2); });
