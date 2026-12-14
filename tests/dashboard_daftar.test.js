// Tes Dashboard: daftar transaksi per bulan + filter status BELUM/SELESAI +
// pencarian + halaman (pagination), tetap dengan tombol Ubah status/Hapus.

const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8');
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
    const el = { sel, value: '', innerHTML: '', textContent: '', type: '', classList: { add(){}, remove(){}, toggle(){}, contains(){return false;} }, style:{}, dataset:{}, children:[], appendChild(){}, remove(){}, click(){}, focus(){}, querySelector(){return null}, querySelectorAll(){return []} };
    Object.defineProperty(el, 'innerHTML', { get() { return this._html || ''; }, set(v) { this._html = String(v); } });
    __registered[sel] = el;
  }
  return __registered[sel];
}
document.querySelector = function (sel) { return reg(sel); };
document.querySelectorAll = function () { return []; };
document.getElementById = function (id) { return reg('#' + id); };
window._dashTerakhir = [];

const __rows = {
  semua: [
    { notrans: 'TRX20261214-0003', tgltrans: '2026-12-14', total: 50000, status: 'BELUM', kodepelanggan: 'C1', nama_pelanggan: 'ANDRI' },
    { notrans: 'TRX20261214-0002', tgltrans: '2026-12-14', total: 40000, status: 'SELESAI', kodepelanggan: 'C2', nama_pelanggan: 'KIKY' },
    { notrans: 'TRX20261214-0001', tgltrans: '2026-12-14', total: 30000, status: 'BELUM', kodepelanggan: 'C1', nama_pelanggan: 'ANDRI' }
  ],
  belum: [
    { notrans: 'TRX20261214-0003', tgltrans: '2026-12-14', total: 50000, status: 'BELUM', kodepelanggan: 'C1', nama_pelanggan: 'ANDRI' },
    { notrans: 'TRX20261214-0001', tgltrans: '2026-12-14', total: 30000, status: 'BELUM', kodepelanggan: 'C1', nama_pelanggan: 'ANDRI' }
  ]
};
let __fetchCalls = [];
function __meta(o) {
  return Object.assign({ trx_total: 3, trx_page: 1, trx_per_page: 25, trx_total_pages: 1,
    trx_bulan: '2026-12', trx_status: 'SEMUA', trx_q: '', trx_sort: 'baru' }, o || {});
}
globalThis.fetch = async function (u, opts) {
  __fetchCalls.push({ u, opts: opts || {} });
  let body = null, ok = true, status = 200;
  if (u === '/api/dashboard') {
    body = __meta({ trans_hari_ini: 3, omzet_hari_ini: 120000, total_barang: 78, total_pelanggan: 450, terakhir: __rows.semua });
  } else if (u.indexOf('/api/dashboard?') === 0) {
    const qs = new URLSearchParams(u.split('?')[1]);
    const st = (qs.get('status') || 'SEMUA').toUpperCase();
    const pg = Number(qs.get('page') || 1);
    const per = Number(qs.get('per_page') || 25);
    if (qs.get('q') === 'zzz') {
      body = __meta({ terakhir: [], trx_total: 0, trx_page: 1, trx_per_page: per, trx_total_pages: 1,
        trx_bulan: qs.get('bulan'), trx_status: st, trx_q: 'zzz', trx_sort: qs.get('sort') || 'baru' });
    } else {
      const rows = st === 'BELUM' ? __rows.belum : __rows.semua;
      body = __meta({ terakhir: rows, trx_total: rows.length, trx_page: pg, trx_per_page: per,
        trx_total_pages: 2, trx_bulan: qs.get('bulan'), trx_status: st,
        trx_q: qs.get('q') || '', trx_sort: qs.get('sort') || 'baru' });
    }
  } else { body = { ok: true }; }
  return { ok, status, json: async () => body };
};

(async function () {
  // 1. Render awal
  __fetchCalls = [];
  await dash();
  let h = reg('#page').innerHTML;
  check('dasbor: KPI tetap ada', h.includes('Transaksi hari ini') && h.includes('Total pelanggan'), h.slice(0, 200));
  check('dasbor: kontrol bulan ada (input month)', h.includes('id="trx_bulan"') && h.includes('type="month"'), '');
  check('dasbor: filter status ada', h.includes('id="trx_status"') && h.includes('>BELUM<') && h.includes('>SELESAI<'), '');
  check('dasbor: kotak cari ada', h.includes('id="trx_q"'), '');
  check('dasbor: pilihan urut ada', h.includes('id="trx_sort"'), '');
  check('dasbor: wadah daftar #trxBox ada', h.includes('id="trxBox"'), '');
  check('dasbor: bulan terisi dari server', reg('#trx_bulan').value === '2026-12', reg('#trx_bulan').value);

  // 2. Baris + tombol aksi per baris
  let box = reg('#trxBox').innerHTML;
  check('daftar: 3 baris dirender', (box.match(/<tr>/g) || []).length >= 3, box.slice(0, 400));
  check('daftar: ada tombol Ubah status', box.includes('bukaTransaksiIdx(0)') && box.includes('Ubah status'), '');
  check('daftar: ada tombol Hapus transaksi', box.includes('hapusTransaksiIdx(0)') && box.includes('Hapus transaksi'), '');
  check('daftar: _dashTerakhir ikut halaman aktif', window._dashTerakhir.length === 3 && window._dashTerakhir[0].notrans === 'TRX20261214-0003', window._dashTerakhir);
  check('daftar: info jumlah transaksi', box.includes('3') && /transaksi/i.test(box), '');

  // 3. Filter status BELUM -> fetch dengan status=BELUM & page balik ke 1
  __fetchCalls = [];
  reg('#trx_status').value = 'BELUM';
  reg('#trx_sort').value = 'baru';
  reg('#trx_q').value = '';
  await ubahFilterTrx();
  const callStatus = __fetchCalls.find(c => c.u.indexOf('/api/dashboard?') === 0);
  check('filter status: fetch status=BELUM', !!callStatus && callStatus.u.includes('status=BELUM'), callStatus && callStatus.u);
  check('filter status: selalu halaman 1', !!callStatus && callStatus.u.includes('page=1'), callStatus && callStatus.u);
  check('filter status: hanya baris BELUM', (reg('#trxBox').innerHTML.match(/BELUM/g) || []).length >= 2
    && !reg('#trxBox').innerHTML.includes('SELESAI'), reg('#trxBox').innerHTML.slice(0, 300));

  // 4. Pencarian mengirim q
  __fetchCalls = [];
  reg('#trx_q').value = 'KIKY';
  await muatTrx(1);
  const callQ = __fetchCalls.find(c => c.u.indexOf('/api/dashboard?') === 0);
  check('cari: q ikut terkirim', !!callQ && /q=KIKY/i.test(callQ.u), callQ && callQ.u);
  check('cari: hanya_trx=1 (tidak query KPI)', !!callQ && callQ.u.includes('hanya_trx=1'), '');

  // 5. Hasil kosong
  __fetchCalls = [];
  reg('#trx_q').value = 'zzz';
  await muatTrx(1);
  check('kosong: ada pesan tidak ada transaksi', /tidak ada transaksi/i.test(reg('#trxBox').innerHTML), reg('#trxBox').innerHTML.slice(0, 300));

  // 6. Pagination
  __fetchCalls = [];
  reg('#trx_q').value = '';
  await muatTrx(1);
  box = reg('#trxBox').innerHTML;
  check('pager: tampil Halaman 1 dari 2', /Halaman\\s*1\\s*dari\\s*2/.test(box), box.slice(-500));
  check('pager: tombol Berikutnya ada', box.includes('muatTrx(2)'), '');
  __fetchCalls = [];
  await muatTrx(2);
  const callPage2 = __fetchCalls.find(c => c.u.indexOf('/api/dashboard?') === 0);
  check('pager: halaman 2 dikirim', !!callPage2 && callPage2.u.includes('page=2'), callPage2 && callPage2.u);

  // 7. per_page
  __fetchCalls = [];
  reg('#trx_per').value = '50';
  await ubahFilterTrx();
  const callPer = __fetchCalls.find(c => c.u.indexOf('/api/dashboard?') === 0);
  check('per_page: 50 terkirim & balik halaman 1', !!callPer && callPer.u.includes('per_page=50') && callPer.u.includes('page=1'), callPer && callPer.u);

  // 8. Ganti bulan reset ke halaman 1
  __fetchCalls = [];
  _trxFilter.page = 3;
  reg('#trx_bulan').value = '2026-11';
  await ubahFilterTrx();
  const callBulan = __fetchCalls.find(c => c.u.indexOf('/api/dashboard?') === 0);
  check('bulan: dikirim + halaman reset', !!callBulan && callBulan.u.includes('bulan=2026-11') && callBulan.u.includes('page=1'), callBulan && callBulan.u);

  // 9. Escape: nama pelanggan berbahaya tidak jadi HTML
  window._trxFilter = { bulan: '2026-12', status: 'SEMUA', sort: 'baru', q: '', page: 1, per_page: 25 };
  renderTrxDaftar(__meta({ terakhir: [{ notrans: 'X1', tgltrans: '2026-12-14', total: 1000, status: 'BELUM', kodepelanggan: 'C1', nama_pelanggan: '<img src=x onerror=alert(1)>' }] }));
  check('escape: nama pelanggan di-escape', !reg('#trxBox').innerHTML.includes('<img src=x'), reg('#trxBox').innerHTML.slice(0, 300));

  if (__fails.length) { console.log('\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
  console.log('\\nHASIL: SEMUA LULUS');
})();
`;

const wrapped = ';(function(){\n' + code + '\n' + testCode + '\n})();';
const prelude = `
globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
`;
try {
  eval(prelude + code + String.fromCharCode(10) + ';' + testCode);
} catch (e) {
  console.log('FAIL exception :: ' + e.message);
  process.exit(1);
}
