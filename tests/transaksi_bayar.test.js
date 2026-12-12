// Tes frontend input Uang Muka & Bayar di halaman Detail Transaksi.
// - bukaTransaksi() menampilkan #d_umuka & #d_bayar terisi nilai tersimpan.
// - renderSisaPembayaran() menghitung Kekurangan/Kembalian live dari total.
// - simpanPembayaran() POST /api/transaksi/bayar {notrans, uangmuka, bayar}.
// - nilai negatif ditolak di klien (tidak ada POST).
// - setelah sukses, detail dirender ulang dengan nilai baru.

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
    Object.defineProperty(el, 'innerHTML', { get() { return this._html || ''; }, set(v) { this._html = String(v); } });
    __registered[sel] = el;
  }
  return __registered[sel];
}
document.querySelector = function (sel) { return reg(sel); };
document.querySelectorAll = function () { return []; };
document.getElementById = function (id) { return reg('#' + id); };

let __trx = {
  notrans: 'ZZTRX-BAYAR-001', tgltrans: '2026-12-11', jns: 'JUAL',
  kodepelanggan: 'C2612001', nama_pelanggan: 'C2612001',
  jasadesain: 0, biayalain: 0, diskon: 0, total: 34250,
  uangmuka: 0, bayar: 0, kembalian: 0, status: 'BELUM',
  detil: [{ kodebarang: 'BRG048', namapesanan: 'Brosur A4 2 Sisi', satuanjual: 'LBR', jmljual: 1, hrg_terjual: 34250, subtotal: 34250 }]
};
let __fetchCalls = [];
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = null, ok = true, status = 200;
  if (u.indexOf('/api/transaksi?id=') === 0) {
    body = JSON.parse(JSON.stringify(__trx));
  } else if (u === '/api/transaksi/bayar') {
    const sent = JSON.parse((opts && opts.body) || '{}');
    const total = __trx.total;
    const um = Number(sent.uangmuka || 0), by = Number(sent.bayar || 0);
    const kemb = Math.max(0, um + by - total);
    __trx = Object.assign({}, __trx, { uangmuka: um, bayar: by, kembalian: kemb });
    body = { ok: true, notrans: __trx.notrans, uangmuka: um, bayar: by, kembalian: kemb, kekurangan: Math.max(0, total - um - by) };
  } else { body = { ok: true }; }
  return { ok, status, json: async () => body };
};
(async function () {
  await bukaTransaksi(__trx.notrans);
  let h = reg('#page').innerHTML;
  check('detail: input Uang Muka ada', h.includes('id="d_umuka"'), h.slice(0, 300));
  check('detail: input Bayar ada', h.includes('id="d_bayar"'), h.slice(0, 300));
  check('detail: tombol Simpan pembayaran ada', h.includes('simpanPembayaran()'), h.slice(0, 300));
  check('detail: nilai awal terisi 0', reg('#d_umuka').value === '0' && reg('#d_bayar').value === '0', [reg('#d_umuka').value, reg('#d_bayar').value]);

  // live hitung kekurangan
  reg('#d_umuka').value = '5000';
  reg('#d_bayar').value = '10000';
  renderSisaPembayaran();
  let sisa = reg('#d_sisa').innerHTML;
  check('live: Kekurangan Rp 19.250', sisa.includes('Kekurangan') && sisa.includes('19.250'), sisa);

  // lebih bayar -> kembalian
  reg('#d_umuka').value = '0';
  reg('#d_bayar').value = '40000';
  renderSisaPembayaran();
  sisa = reg('#d_sisa').innerHTML;
  check('live: Kembalian Rp 5.750', sisa.includes('Kembalian') && sisa.includes('5.750'), sisa);

  // simpan
  reg('#d_umuka').value = '5000';
  reg('#d_bayar').value = '10000';
  __fetchCalls = [];
  await simpanPembayaran();
  const pc = __fetchCalls.find(c => c.u === '/api/transaksi/bayar');
  check('simpan: POST /api/transaksi/bayar terkirim', !!pc, __fetchCalls.map(c => c.u));
  const sent = pc ? JSON.parse(pc.opts.body || '{}') : {};
  check('simpan: body notrans + angka', sent.notrans === __trx.notrans && sent.uangmuka === 5000 && sent.bayar === 10000, sent);
  check('simpan: nilai detail ter-update', __trx.uangmuka === 5000 && __trx.bayar === 10000, __trx);
  check('simpan: detail render ulang nilai baru', reg('#d_sisa').innerHTML.includes('19.250') && reg('#d_bayar').value === '10000', [reg('#d_sisa').innerHTML, reg('#d_bayar').value]);

  // validasi negatif di klien
  reg('#d_umuka').value = '-1';
  reg('#d_bayar').value = '10000';
  __fetchCalls = [];
  await simpanPembayaran();
  check('negatif: tidak ada POST', __fetchCalls.filter(c => c.u === '/api/transaksi/bayar').length === 0, __fetchCalls.map(c => c.u));
  check('negatif: pesan error tampil', reg('#msg').innerHTML.toLowerCase().includes('negatif') || reg('#msg').innerHTML.includes('tidak valid'), reg('#msg').innerHTML);

  // baris legacy: uangmuka 0 tapi bayar sudah terisi -> prefill apa adanya
  __trx = Object.assign({}, __trx, { uangmuka: 0, bayar: 5000, kembalian: 0, total: 34250 });
  invalidateCache();
  await bukaTransaksi(__trx.notrans);
  check('legacy: prefill 0 / 5.000', reg('#d_umuka').value === '0' && reg('#d_bayar').value === '5000', [reg('#d_umuka').value, reg('#d_bayar').value]);
  check('legacy: Kekurangan 29.250', reg('#d_sisa').innerHTML.includes('29.250'), reg('#d_sisa').innerHTML);

  // lunas: UM + Bayar pas total
  reg('#d_umuka').value = '0';
  reg('#d_bayar').value = '34250';
  renderSisaPembayaran();
  check('lunas: tampil Lunas', /Lunas/.test(reg('#d_sisa').innerHTML), reg('#d_sisa').innerHTML);

  // pengaman klik ganda: saat _bayarProses true tidak ada POST tambahan
  reg('#d_umuka').value = '0';
  reg('#d_bayar').value = '34250';
  __fetchCalls = [];
  const p1 = simpanPembayaran();
  const p2 = simpanPembayaran();
  await Promise.all([p1, p2]);
  const nBayar = __fetchCalls.filter(c => c.u === '/api/transaksi/bayar').length;
  check('klik ganda: hanya 1 POST', nBayar === 1, nBayar);

  if (__fails.length) { console.log('\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log('\\nHASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
