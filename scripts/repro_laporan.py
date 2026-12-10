#!/usr/bin/env python3
"""Repro selisih laporan bulanan (RED_CAPABLE).

Skenario: 1 transaksi Desember 2026
  barang (detil.subtotal) = 135.000
  jasa desain             =  15.000
  biaya lain              =   5.000
  diskon                  =  10.000
  total tersimpan         = 145.000  (135+15+5-10)

Laporan lama hanya punya:
  per_hari.omzet = SUM(total) = 145.000
  terlaris.nilai = SUM(detil.subtotal) = 135.000
Tidak ada rincian jasa/biaya lain/diskon, jadi pengguna yang menjumlahkan
"penjualan barang + jasa" akan melihat selisih 20.000 terhadap total —
persis gejala yang dilaporkan ("hasil keuangan jasa, penjualan barang dan
total keseluruhan dibulanan itu beda").

Test ini GAGAL pada kode lama (laporan tidak punya kunci per_bulan / rincian)
dan harus LOLOS setelah perbaikan ditambahkan.
"""
import json, os, sqlite3, sys, tempfile, shutil

APP = os.path.expanduser("~/clone_percetakan/percetakan-app")
sys.path.insert(0, os.path.join(APP, "api"))

# Pakai SQLite lokal terisolasi (bukan Supabase) agar test cepat & tidak mengubah data live Vercel.
tmp = tempfile.mkdtemp(prefix="percetakan-repro-")
os.environ["DATABASE_URL"] = ""  # paksa SQLite
# api/index.py membaca BASE dari lokasinya sendiri; DB SQLite-nya di api/percetakan_local.db
# Kita isolasi dengan mengarahkan BASE ke salinan tmp lewat import + monkeypatch path.
import index  # noqa: E402
index.BASE = tmp
index._USE_PG = False
# Inisialisasi DB SQLite di tmp
orig_init = index.DB.__init__
# DB() akan membuat file di index.BASE — pastikan BASE sudah tmp sebelum instansiasi pertama.
db = index.get_db()

body_ok = {
    "tgltrans": "2026-12-10", "kodepelanggan": "CUST002",
    "jasadesain": 15000, "biayalain": 5000, "diskon": 10000,
    "detil": [{"kodebarang": "BRG001", "namapesanan": "Mmt 280Gr", "satuanjual": "MTR",
               "jmljual": 3, "panjang": 3, "lebar": 1,
               "hrg_beli": 0, "hrg_jual": 45000, "hrg_terjual": 135000, "subtotal": 135000}],
}
code, ctype, raw = index.handle("POST", "/api/transaksi", "", body_ok)
print("POST /api/transaksi:", code, raw.decode()[:200])
assert code == 201, f"transaksi gagal: {code} {raw.decode()[:300]}"

code, ctype, raw = index.handle("GET", "/api/laporan", "", None)
lap = json.loads(raw.decode())
print("LAPORAN keys:", sorted(lap.keys()))
print(json.dumps(lap, indent=1)[:1200])

errors = []
# Syarat perbaikan: laporan harus punya rincian bulanan yang bisa diaudit.
if "per_bulan" not in lap:
    errors.append("laporan TIDAK punya 'per_bulan' (rincian bulanan jasa/barang/total) — ini akar selisih yang dilihat user")
else:
    rows = lap["per_bulan"]
    dec = [r for r in rows if str(r.get("bulan", "")).startswith("2026-12")]
    if not dec:
        errors.append(f"per_bulan tidak ada baris 2026-12: {rows}")
    else:
        r = dec[0]
        def g(k): return float(r.get(k) or 0)
        # kunci yang diharapkan setelah perbaikan
        for k in ("penjualan_barang", "jasa", "biaya_lain", "diskon", "total"):
            if k not in r:
                errors.append(f"per_bulan 2026-12 tidak punya kunci '{k}': {sorted(r.keys())}")
        if g("penjualan_barang") != 135000: errors.append(f"penjualan_barang={g('penjualan_barang')} != 135000")
        if g("jasa") != 15000: errors.append(f"jasa={g('jasa')} != 15000")
        if g("biaya_lain") != 5000: errors.append(f"biaya_lain={g('biaya_lain')} != 5000")
        if g("diskon") != 10000: errors.append(f"diskon={g('diskon')} != 10000")
        if g("total") != 145000: errors.append(f"total={g('total')} != 145000")
        hitung = g("penjualan_barang") + g("jasa") + g("biaya_lain") - g("diskon")
        if hitung != g("total"):
            errors.append(f"SELISIH: barang+jasa+lain-diskon={hitung} != total={g('total')} (selisih {g('total')-hitung})")

# per_hari juga harus konsisten: omzet = total (sudah benar), tapi sertakan rincian agar tidak menyesatkan
if "per_hari" in lap and lap["per_hari"]:
    h = lap["per_hari"][0]
    print("per_hari[0]:", h)

shutil.rmtree(tmp, ignore_errors=True)
if errors:
    print("\n=== REPRO GAGAL (bug terkonfirmasi) ===")
    for e in errors: print(" -", e)
    sys.exit(1)
print("\n=== REPRO LOLOS: barang+jasa+lain-diskon = total ===")
