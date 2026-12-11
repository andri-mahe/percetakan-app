// Tes header: logo BUMDes Selokaton terpasang & terbaca, judul tetap ada.
// Tes statis terhadap public/index.html + file logo yang disertakan.

const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'public', 'index.html'), 'utf8');
const failures = [];
function check(name, cond, detail) {
  if (cond) console.log('PASS  ' + name);
  else { console.log('FAIL  ' + name + (detail ? '  -> ' + detail : '')); failures.push(name); }
}

const headerMatch = html.match(/<header>([\s\S]*?)<\/header>/);
check('header ditemukan', !!headerMatch);
const header = headerMatch ? headerMatch[1] : '';
check('header memuat <img> logo', /<img[^>]*\bid="logoHeader"/.test(header), 'img#logoHeader tidak ada');
check('logo menunjuk ke file yang disertakan', header.includes('src="/logo-bumdes.jpg"'), 'src logo tidak sesuai');
check('logo punya alt teks', /alt="[^"]+"/.test(header));
check('judul Percetakan tetap ada', header.includes('Percetakan'));
check('subtitle tetap ada', header.includes('Aplikasi Kasir'));

const logoPath = path.join(root, 'public', 'logo-bumdes.jpg');
check('file public/logo-bumdes.jpg ada', fs.existsSync(logoPath));
if (fs.existsSync(logoPath)) {
  const buf = fs.readFileSync(logoPath);
  check('logo adalah JPEG (magic FF D8)', buf[0] === 0xff && buf[1] === 0xd8);
  check('ukuran logo wajar (< 150 KB)', buf.length > 1000 && buf.length < 150000, buf.length + ' bytes');
}

if (failures.length) { console.log('\n' + failures.length + ' tes GAGAL'); process.exit(1); }
console.log('\nSEMUA TES HEADER LOGO LULUS');
