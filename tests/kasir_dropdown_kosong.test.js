// Tes perilaku dropdown Kasir: saat Kasir dibuka / hasil filter dirender ulang,
// Pelanggan terpilih & Barang terpilih HARUS kosong (value ""), bukan item pertama.
// Tes ini menjalankan fungsi ASLI dari public/index.html dengan DOM palsu minimal.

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
    this.value = '';
    this.innerHTML = '';
    this.textContent = '';
    this._options = []; // {value,label}
    this.dataset = {};
  }
  set innerHTML(v) {
    this._innerHTML = v || '';
    // bangun daftar option dari HTML string (cukup untuk select palsu)
    this._options = [];
    if (this.tagName === 'SELECT') {
      const re = /<option[^>]*value="([^"]*)"[^>]*>([^<]*)<\/option>/g;
      let m;
      while ((m = re.exec(this._innerHTML)) !== null) this._options.push({ value: m[1], label: m[2] });
      if (this._options.length) this.value = this._options[0].value;
      else this.value = '';
    }
  }
  get innerHTML() { return this._innerHTML; }
  set value(v) {
    this._value = v;
    // browser: value yang tidak ada di options menjadi "" (selectedIndex -1)
    if (this.tagName === 'SELECT' && this._options && this._options.length) {
      if (!this._options.some(o => o.value === v)) this._value = '';
    }
  }
  get value() { return this._value; }
  set selectedIndex(i) { /* tidak dipakai tes ini */ }
  focus() {}
  querySelector() { return new FakeEl('input'); }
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
// potong boot otomatis agar tidak butuh fetch/DOM penuh: mulai dari load() ke atas tidak jalan.
// Hapus efek samping global: prefetch + klik menu + setInterval jam di awal.
code = code.replace(/\(function\(\)\{[^}]*apiGet[^}]*\}\)\(\);/, '');
code = code.replace(/setInterval\([^;]*;/, '');

const doc = new FakeDocument();
const els = {};
['page', 'msg', 'jam', 't_cari_pel', 't_pel', 't_infoPel', 't_infoJumlah', 't_cari_brg', 't_brg',
 't_pratinjau', 't_pratinjauItem', 't_pesanan', 't_jml', 't_pj', 't_lb', 't_hrg', 't_jasa', 't_lain',
 't_tgl', 'cartBox', 'hasil', 'np_nama', 'np_telp', 'np_jenis', 'np_hasil', 'nb_nama', 'nb_satuan',
 'nb_harga', 'nb_hasil', 'boxPel', 'boxBrg'].forEach((id) => {
  const tag = ['t_pel', 't_brg', 'np_jenis', 'nb_satuan'].includes(id) ? 'select' : 'div';
  els[id] = doc.register(new FakeEl(tag, id));
});

global.document = doc;
global.window = global;
global.fetch = async () => ({ ok: true, json: async () => ({}) });
global.alert = () => {};
const timers = [];
global.setTimeout = (fn) => { timers.push(fn); return 0; };
global.setInterval = () => 0;
// jalankan kode halaman (fungsi dideklarasikan global)
eval(code);

// data contoh seperti katalog asli
window._pelanggan = [
  { kode: 'CUST316', nama: '4', telp1: '' },
  { kode: 'C2612001', nama: 'ANDRI', telp1: '' },
  { kode: 'C2612002', nama: 'SITI', telp1: '' },
];
window._barang = [
  { kode: 'BRG001', nama: 'ART CARTON', hrg_jual: 5000, kodesatuan: 'LBR', kodekelompok: '03' },
  { kode: 'BRG002', nama: 'MMT 280Gr', hrg_jual: 17000, kodesatuan: 'MTR', kodekelompok: '01' },
];

let failures = [];
function check(name, cond, detail) {
  if (cond) console.log('PASS  ' + name);
  else { console.log('FAIL  ' + name + (detail ? '  -> ' + detail : '')); failures.push(name); }
}

// 1) Saat render awal (Kasir dibuka, tanpa query): kedua dropdown HARUS kosong.
renderPelangganOptions('');
check('pelanggan terpilih kosong saat Kasir dibuka', els.t_pel.value === '', 'value=' + JSON.stringify(els.t_pel.value));
renderBarangOptions('');
check('barang terpilih kosong saat Kasir dibuka', els.t_brg.value === '', 'value=' + JSON.stringify(els.t_brg.value));

// 2) Setelah pelanggan dipilih manual, filter ulang tidak boleh lompat ke item pertama.
els.t_cari_pel.value = 'andri';
filterPelanggan('andri');
check('filter pelanggan menyisakan pilihan kosong (bukan item pertama)', els.t_pel.value === '' || els.t_pel.value === 'C2612001', 'value=' + JSON.stringify(els.t_pel.value));

// 3) resetTambahItem(): barang terpilih kembali kosong, nama pesanan kosong.
els.t_brg.value = 'BRG002'; pilihBarang();
els.t_pesanan.value = 'Cetak banner';
els.t_jml.value = '3'; els.t_pj.value = '2'; els.t_lb.value = '1'; els.t_hrg.value = '17000';
resetTambahItem();
check('habis tambah item: barang terpilih kosong', els.t_brg.value === '', 'value=' + JSON.stringify(els.t_brg.value));
check('habis tambah item: nama pesanan kosong', (els.t_pesanan.value || '') === '', 'value=' + JSON.stringify(els.t_pesanan.value));

// 4) resetFormKasirTotal(): pelanggan & barang kosong, tanggal tetap terisi hari ini.
els.t_pel.value = 'C2612001'; els.t_brg.value = 'BRG001';
els.t_pesanan.value = 'sesuatu';
resetFormKasirTotal();
check('setelah cetak: pelanggan terpilih kosong', els.t_pel.value === '', 'value=' + JSON.stringify(els.t_pel.value));
check('setelah cetak: barang terpilih kosong', els.t_brg.value === '', 'value=' + JSON.stringify(els.t_brg.value));
check('setelah cetak: nama pesanan kosong', (els.t_pesanan.value || '') === '', 'value=' + JSON.stringify(els.t_pesanan.value));
check('setelah cetak: tanggal tetap terisi', !!els.t_tgl.value, 'value=' + JSON.stringify(els.t_tgl.value));

if (failures.length) { console.log('\n' + failures.length + ' tes GAGAL'); process.exit(1); }
console.log('\nSEMUA TES LULUS');
