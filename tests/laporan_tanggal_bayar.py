"""Laporan Keuangan — basis tanggal pembayaran (kas).

Skenario kunci: order Desember yang dibayar Januari harus masuk omzet
Januari (berdasarkan tglbayar), dan status BELUM tetap terpisah di
seksi "Belum Dibayar" tanpa masuk omzet.

Jalankan: python3 tests/laporan_tanggal_bayar.py
"""
import os
import sys
import tempfile
import datetime as _dt

REPO_API = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "api")
sys.path.insert(0, REPO_API)
os.environ.pop("DATABASE_URL", None)
import index as mod  # noqa: E402

TMP = tempfile.mkdtemp(prefix="lap_tglbayar_")
mod.BASE = TMP
mod.DB_PATH = os.path.join(TMP, "d.db")
mod._USE_PG = False

FAILS = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else " :: " + str(extra)[:300]))
    if not cond:
        FAILS.append(label)


def seed():
    db = mod.DB()
    db.execute("INSERT INTO md_pelanggan(kode,nama,aktif) VALUES('CUST001','ANDRI',1)")
    # transaksi SELESAI langsung (bayar Desember)
    db.execute(
        "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,total,status,sumber,tglbayar) "
        "VALUES(?,?,?,?,?,?,?,?)",
        ("TRX20261220-0001", "2026-12-20", "JUAL", "CUST001", 20000, "SELESAI", "KASIR", "2026-12-20"),
    )
    db.execute(
        "INSERT INTO transaksi_detil(notrans,kodebarang,namapesanan,jmljual,subtotal) "
        "VALUES(?,?,?,?,?)", ("TRX20261220-0001", "BRG001", "Barang A", 1, 20000))
    # transaksi BELUM (order Desember, akan dibayar Januari)
    db.execute(
        "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,total,status,sumber,tglbayar) "
        "VALUES(?,?,?,?,?,?,?,?)",
        ("TRX20261215-0001", "2026-12-15", "JUAL", "CUST001", 100000, "BELUM", "KASIR", ""),
    )
    db.execute(
        "INSERT INTO transaksi_detil(notrans,kodebarang,namapesanan,jmljual,subtotal) "
        "VALUES(?,?,?,?,?)", ("TRX20261215-0001", "BRG002", "Barang B", 2, 100000))
    db.commit()
    db.close()


def get_laporan(dari="", sampai="", kelompok=""):
    qs = ""
    if dari: qs += (("&" if qs else "") + "dari=" + dari)
    if sampai: qs += (("&" if qs else "") + "sampai=" + sampai)
    if kelompok: qs += (("&" if qs else "") + "kelompok=" + kelompok)
    code, _ct, raw = mod.handle("GET", "/api/laporan", qs, None)
    body = raw if isinstance(raw, dict) else __import__("json").loads(raw.decode())
    return code, body


seed()

# 1. Sebelum dibayar: order Des 15 BELUM muncul di "Belum Dibayar" Desember,
#    tidak masuk omzet Desember.
code, d = get_laporan(dari="2026-12-01", sampai="2026-12-31")
check("GET laporan Desember 200", code == 200, d)
# omzet Desember = hanya transaksi 20 Des 20 (100.000 belum dibayar tidak masuk)
total_des = (d.get("ringkasan") or {}).get("pendapatan_barang", 0)
check("omzet Desember = 20000 (order 15 Des tidak masuk)", total_des == 20000, total_des)
# belum dibayar Desember: 1 produk, 100000
bd_des = d.get("belum_dibayar") or []
check("belum_dibayar Desember berisi 1 produk", len(bd_des) == 1, bd_des)
if bd_des:
    check("belum dibayar nominal 100000", bd_des[0].get("nominal") == 100000, bd_des[0])

# 2. Bayar order Des 15 pada 2027-01-10 (monkeypatch hari ini).
class _FakeDate(_dt.date):
    @classmethod
    def today(cls):
        return cls(2027, 1, 10)
mod.date = _FakeDate

code, _ct, raw = mod.handle(
    "POST", "/api/transaksi/bayar",
    "", {"notrans": "TRX20261215-0001", "uangmuka": 100000, "bayar": 0})
body = raw if isinstance(raw, dict) else __import__("json").loads(raw.decode())
check("bayar lunas -> ok", body.get("ok") is True, body)
check("status jadi SELESAI", body.get("status") == "SELESAI", body)
check("tglbayar = 2027-01-10", body.get("tglbayar") == "2027-01-10", body)

# 3. Setelah dibayar: order Des 15 masuk omzet Januari 2027 (tglbayar).
code, d_jan = get_laporan(dari="2027-01-01", sampai="2027-01-31")
check("GET laporan Januari 200", code == 200, d_jan)
total_jan = (d_jan.get("ringkasan") or {}).get("pendapatan_barang", 0)
check("omzet Januari = 100000 (order Dec dibayar Jan)", total_jan == 100000, total_jan)
# belum dibayar Januari: kosong
bd_jan = d_jan.get("belum_dibayar") or []
check("belum_dibayar Januari kosong", len(bd_jan) == 0, bd_jan)

# 4. Desember laporan sekarang: order 15 Des tidak lagi di "Belum Dibayar"
#    (karena sudah SELESAI), omzet Desember tetap 20000.
code, d_des2 = get_laporan(dari="2026-12-01", sampai="2026-12-31")
total_des2 = (d_des2.get("ringkasan") or {}).get("pendapatan_barang", 0)
check("omzet Desember tetap 20000 setelah pelunasan", total_des2 == 20000, total_des2)
bd_des2 = d_des2.get("belum_dibayar") or []
check("belum_dibayar Desember sekarang kosong", len(bd_des2) == 0, bd_des2)

# 5. per_hari/per_bulan konsisten: Januari 2027 ada baris 100000.
per_bulan_jan = d_jan.get("per_bulan") or []
bulan_hit = [x for x in per_bulan_jan if x.get("bulan") == "2027-01"]
check("per_bulan Januari 2027 ada", len(bulan_hit) == 1, per_bulan_jan)
if bulan_hit:
    check("per_bulan Januari omzet 100000", bulan_hit[0].get("penjualan_barang") == 100000, bulan_hit[0])
per_hari_jan = d_jan.get("per_hari") or []
hari_hit = [x for x in per_hari_jan if x.get("tgl") == "2027-01-10"]
check("per_hari 2027-01-10 ada", len(hari_hit) == 1, per_hari_jan)
if hari_hit:
    check("per_hari 2027-01-10 omzet 100000", hari_hit[0].get("omzet") == 100000, hari_hit[0])

# 6. Status BELUM -> SELESAI via post_transaksi_status juga mengisi tglbayar.
# (buat transaksi baru BELUM, lalu ubah status)
db = mod.DB()
db.execute(
    "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,total,status,sumber,tglbayar) "
    "VALUES(?,?,?,?,?,?,?,?)",
    ("TRX20261216-0001", "2026-12-16", "JUAL", "CUST001", 50000, "BELUM", "KASIR", ""),
)
db.execute(
    "INSERT INTO transaksi_detil(notrans,kodebarang,namapesanan,jmljual,subtotal) "
    "VALUES(?,?,?,?,?)", ("TRX20261216-0001", "BRG003", "Barang C", 1, 50000))
db.commit()
db.close()
code, _ct, raw = mod.handle("POST", "/api/transaksi/status", "", {"notrans": "TRX20261216-0001", "status": "SELESAI"})
body = raw if isinstance(raw, dict) else __import__("json").loads(raw.decode())
check("status endpoint ok", body.get("ok") is True, body)
row = mod.DB().fetchone("SELECT status,tglbayar FROM transaksi WHERE notrans='TRX20261216-0001'")
check("status endpoint -> SELESAI", row.get("status") == "SELESAI", row)
check("status endpoint isi tglbayar=2027-01-10", row.get("tglbayar") == "2027-01-10", row)

# 7. Transaksi BELUM murni (tanpa bayar) tetap di "Belum Dibayar".
db = mod.DB()
db.execute(
    "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,total,status,sumber,tglbayar) "
    "VALUES(?,?,?,?,?,?,?,?)",
    ("TRX20261217-0001", "2026-12-17", "JUAL", "CUST001", 70000, "BELUM", "KASIR", ""),
)
db.execute(
    "INSERT INTO transaksi_detil(notrans,kodebarang,namapesanan,jmljual,subtotal) "
    "VALUES(?,?,?,?,?)", ("TRX20261217-0001", "BRG004", "Barang D", 1, 70000))
db.commit()
db.close()
code, d = get_laporan(dari="2026-12-01", sampai="2026-12-31")
bd = d.get("belum_dibayar") or []
check("transaksi BELUM murni tetap di Belum Dibayar", len(bd) == 1, bd)
if bd:
    check("nominal 70000", bd[0].get("nominal") == 70000, bd[0])

if FAILS:
    print("\n" + str(len(FAILS)) + " tes GAGAL:")
    for f in FAILS:
        print("  - " + f)
    sys.exit(1)
print("\nSEMUA TES LAPORAN TANGGAL BAYAR LULUS")
