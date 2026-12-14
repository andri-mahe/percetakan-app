// Tes frontend: ukuran MTR (panjang x lebar) tidak boleh tampil salah.
// - Input 4 x 2 (jumlah 1) harus tampil "4 × 2", BUKAN 8 x 4.
// - Harga & subtotal dihitung dari luas (4*2=8 m²).
// - Ukuran desimal (0.1 x 0.2) tidak boleh memunculkan derau float seperti
//   0.020000000000000004; harus 0.02.
const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
let code = m ? m[1] : '';
code = code
  .replace(/setInterval\([\s\S]*?\);/, '')
  .replace(/\(\(function\(\)\{[\s\S]*?\}\)\(\);/, '')
  .replace(/\bload\(\);/, '');

const testCode = `
let __fails = [];
function check(label, cond, extra) {
  if (cond) console.log('PASS ' + label);
  else { __fails.push(label); console.log('FAIL ' + label + (extra !== undefined ? ' :: ' + JSON.stringify(extra) : '')); }
}
let __registered = {};
function reg(sel) {
  if (!__registered[sel]) {
    const classes = new Set();
    const el = { sel, value: '', textContent: '', style:{}, dataset:{}, children:[], appendChild(){}, remove(){}, click(){}, focus(){},
      classList:{ add(c){classes.add(c)}, remove(c){classes.delete(c)}, toggle(c){classes.has(c)?classes.delete(c):classes.add(c)}, contains(c){return classes.has(c)} } };
    __registered[sel] = el;
  }
  return __registered[sel];
}
document.querySelector = s => reg(s);
document.querySelectorAll = () => [];
document.getElementById = id => reg('#' + id);
window._barang = [
  { kode:'BRG-MTR', nama:'Mmt 280Gr', kodesatuan:'MTR', hrg_jual:17000, hrg_beli:10000 },
  { kode:'BRG-PCS', nama:'Jilid', kodesatuan:'PCS', hrg_jual:5000, hrg_beli:1000 }
];
// --- 1. MTR 4 x 2, jumlah 1 ---
reg('#t_brg').value = 'BRG-MTR';
reg('#t_jml').value = '1';
reg('#t_pj').value = '4';
reg('#t_lb').value = '2';
reg('#t_hrg').value = '0';
pratinjauItem();
let t = reg('#t_pratinjauItem').textContent;
check('preview 4x2: menampilkan 4 × 2 (bukan 8 x 4)', t.indexOf('4 × 2') !== -1, t);
check('preview 4x2: luas 8 m² tampil', /8\\s*(m²|MTR)/.test(t), t);
check('preview 4x2: subtotal 136.000', t.indexOf('136.000') !== -1, t);
check('preview 4x2: tidak ada "8 x 4"', t.indexOf('8 x 4') === -1, t);

cart = [];
addCart();
check('keranjang 4x2: jmljual = luas 8', cart[0] && cart[0].jmljual === 8, cart[0]);
check('keranjang 4x2: panjang 4 & lebar 2 tersimpan', cart[0] && cart[0].panjang === 4 && cart[0].lebar === 2, cart[0]);
check('keranjang 4x2: subtotal 136.000', cart[0] && cart[0].subtotal === 136000, cart[0] && cart[0].subtotal);
renderCart();
let hc = reg('#cartBox').innerHTML;
check('tabel keranjang: ukuran tampil 4 × 2', hc.indexOf('4 × 2') !== -1, hc);

// --- 2. Desimal: 0.1 x 0.2 (luas 0.02) ---
reg('#t_brg').value = 'BRG-MTR';
reg('#t_jml').value = '1';
reg('#t_pj').value = '0.1';
reg('#t_lb').value = '0.2';
pratinjauItem();
t = reg('#t_pratinjauItem').textContent;
check('preview desimal: 0.1 × 0.2 tampil', t.indexOf('0.1 × 0.2') !== -1, t);
check('preview desimal: luas 0.02 (bukan derau float)', t.indexOf('0.02') !== -1 && t.indexOf('00000000') === -1, t);
cart = [];
addCart();
check('keranjang desimal: jmljual = 0.02', cart[0] && cart[0].jmljual === 0.02, cart[0] && cart[0].jmljual);

// --- 3. Jumlah 2 x 4 x 2 ---
reg('#t_brg').value = 'BRG-MTR';
reg('#t_jml').value = '2';
reg('#t_pj').value = '4';
reg('#t_lb').value = '2';
pratinjauItem();
t = reg('#t_pratinjauItem').textContent;
check('preview jumlah 2: tampil 2 × 4 × 2', t.indexOf('2 × 4 × 2') !== -1, t);
check('preview jumlah 2: luas total 16', /16\\s*(m²|MTR)/.test(t), t);

// --- 4. Barang non-MTR tidak terpengaruh ---
reg('#t_brg').value = 'BRG-PCS';
reg('#t_jml').value = '3';
reg('#t_pj').value = '4';
reg('#t_lb').value = '2';
pratinjauItem();
t = reg('#t_pratinjauItem').textContent;
check('non-MTR: ukuran diabaikan, qty 3', t.indexOf('3 PCS') !== -1 && t.indexOf('Rp 15.000') !== -1 && t.indexOf('4 × 2') === -1 && t.indexOf('m ×') === -1, t);
cart = [];
addCart();
renderCart();
let hp = reg('#cartBox').innerHTML;
check('non-MTR keranjang: jmljual tetap 3 (bukan luas)', cart[0] && cart[0].jmljual === 3, cart[0]);
check('non-MTR keranjang: kolom Jml tidak menampilkan ukuran', hp.indexOf('4 × 2') === -1, hp);

if (__fails.length) { console.log('\\\\nHASIL: ' + __fails.length + ' GAGAL'); process.exit(1); }
console.log('\\\\nHASIL: SEMUA LULUS');
`;

globalThis.document = { querySelector(){return null}, querySelectorAll(){return []}, getElementById(){return null}, createElement(){return {href:'',download:'',click(){},remove(){}}}, body:{appendChild(){}} };
globalThis.window = globalThis.window || {};
globalThis.cart = [];
eval(code + String.fromCharCode(10) + ';' + testCode);
