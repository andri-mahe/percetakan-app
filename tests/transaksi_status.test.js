// Tes frontend ubah status dari dashboard.
// - dash(): tiap baris punya tombol "Ubah status" berbasis INDEX (tanpa kode di inline JS).
// - bukaTransaksiIdx(): membuka halaman detail lengkap (detil barang + dropdown status).
// - simpanStatusTransaksi(): POST ke /api/transaksi/status, re-render detail & dashboard.
// - laporan(): menampilkan rekap bayar ("Sudah bayar (SELESAI)" / "Belum bayar (BELUM)").
// - exportLaporanExcel(): section rekap bayar ikut ke file Excel.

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
let __blobParts = null, __blobType = '';
globalThis.Blob = class { constructor(parts, opts){ __blobParts = parts; __blobType = (opts && opts.type) || ''; } };
globalThis.URL = { createObjectURL(){ return 'blob:uji'; }, revokeObjectURL(){} };
let __trxDetail = {
  notrans: 'ZZTRX-STATUS-001', tgltrans: '2026-12-11', jns: 'JUAL',
  kodepelanggan: 'CUST900', nama_pelanggan: 'PELANGGAN UJI',
  jasadesain: 100, biayalain: 50, diskon: 25, total: 2125, bayar: 0, kembalian: 0,
  status: 'BELUM', catatan: 'catatan uji',
  detil: [
    { kodebarang: 'BRG900', namapesanan: 'Banner uji', satuanjual: 'PCS', jmljual: 2, hrg_terjual: 1000, subtotal: 2000 }
  ]
};
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = null;
  if (u === '/api/dashboard') {
    body = { trans_hari_ini: 1, omzet_hari_ini: 2125, total_barang: 99, total_pelanggan: 434,
      terakhir: [{ notrans: __trxDetail.notrans, tgltrans: '2026-12-11', nama_pelanggan: 'PELANGGAN UJI', total: 2125, status: 'BELUM' }] };
  } else if (u.indexOf('/api/transaksi?id=') === 0) {
    body = __trxDetail;
  } else if (u === '/api/transaksi/status') {
    const sent = JSON.parse((opts && opts.body) || '{}');
    if (sent.status === 'SELESAI') __trxDetail = Object.assign({}, __trxDetail, { status: 'SELESAI' });
    body = { ok: true, notrans: sent.notrans, status: sent.status };
  } else if (u.indexOf('/api/laporan') === 0) {
    body = { per_bulan: [{ bulan: '2026-12', jml: 3, penjualan_barang: 2000, jasa: 100, biaya_lain: 50, diskon: 25, total: 2125, selisih: 0 }],
      per_hari: [], per_barang: [], terlaris: [], per_kel_bulanan: [], per_kel_harian: [], kelompok: [],
      ringkasan: { pendapatan_barang: 2000, jasa_desain: 100, jumlah_barang_terjual: 1, dari: '2026-12-01', sampai: '2026-12-31', kelompok: '', sort: 'desc', gabungan: false,
        bayar_selesai_jml: 1, bayar_selesai_nominal: 2125, bayar_belum_jml: 2, bayar_belum_nominal: 3000 },
      bayar: { selesai_jml: 1, selesai_nominal: 2125, belum_jml: 2, belum_nominal: 3000 },
      bayar_per_bulan: [{ bulan: '2026-12', selesai_jml: 1, selesai_nominal: 2125, belum_jml: 2, belum_nominal: 3000 }] };
  } else {
    body = { ok: true };
  }
  return { ok: true, status: 200, json: async () => body };
};
(async function () {
  __fetchCalls = [];
  await dash();
  let h = reg('#page').innerHTML + reg('#trxBox').innerHTML;
  check('dashboard: tombol Ubah status ada (index)', h.includes('bukaTransaksiIdx(0)'), h.slice(0, 300));
  check('dashboard: tidak ada notrans di inline JS', !h.includes("bukaTransaksi('" + __trxDetail.notrans), h.slice(0, 300));
  check('dashboard: status BELUM tampil', h.includes('BELUM'), h.slice(0, 300));

  await bukaTransaksiIdx(0);
  await new Promise(r => setTimeout(r, 0));
  h = reg('#page').innerHTML;
  check('detail: judul notrans tampil', h.includes(__trxDetail.notrans), h.slice(0, 300));
  check('detail: rincian barang tampil', h.includes('Banner uji'), h.slice(0, 300));
  check('detail: dropdown status ada', h.includes('id="d_status"'), h.slice(0, 200));
  check('detail: opsi BELUM/SELESAI lengkap', h.includes('value="BELUM"') && h.includes('value="SELESAI"'), h.slice(0, 400));
  check('detail: tombol Simpan status ada', h.includes('simpanStatusTransaksi()'), h.slice(0, 200));
  check('detail: tombol cetak faktur (buka preview) ada', h.includes('pratinjauNotaDetail()') && h.includes('Cetak faktur'), h.slice(0, 200));

  reg('#d_status').value = 'SELESAI';
  __fetchCalls = [];
  await simpanStatusTransaksi();
  const postCall = __fetchCalls.find(c => c.u === '/api/transaksi/status');
  check('simpan: POST /api/transaksi/status terkirim', !!postCall, __fetchCalls);
  const sent = postCall ? JSON.parse(postCall.opts.body || '{}') : {};
  check('simpan: body notrans+status benar', sent.notrans === __trxDetail.notrans && sent.status === 'SELESAI', sent);
  h = reg('#page').innerHTML;
  check('simpan: detail render ulang status SELESAI', h.includes('SELESAI'), h.slice(0, 300));

  __fetchCalls = [];
  await laporan();
  h = reg('#page').innerHTML;
  check('laporan: rekap bayar ada', h.includes('Sudah bayar (SELESAI)') && h.includes('Belum bayar (BELUM)'), h.slice(0, 400));
  check('laporan: nominal belum tampil', h.includes('Rp 3.000'), h.slice(0, 400));

  await exportLaporanExcel();
  const txt = (__blobParts || []).join('');
  check('excel: workbook XML', txt.includes('<Workbook') && txt.includes('</Workbook>'), txt.slice(0, 200));
  check('excel: section rekap bayar ada', txt.includes('Rekap Bayar per Bulan') && txt.includes('Transaksi Selesai') && txt.includes('Nominal Selesai') && txt.includes('Transaksi Belum') && txt.includes('Nominal Belum'), txt.slice(-800));
  check('excel: angka bayar/belum ada', txt.includes('3000') && txt.includes('2125'), txt.slice(0, 300));

  if (__fails.length) { console.log('\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log('\\nHASIL: SEMUA LULUS');
})();
`;

const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
const run = eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
