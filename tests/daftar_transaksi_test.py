"""Daftar transaksi Dashboard: per bulan, filter status BELUM/SELESAI, cari, halaman.

Jalankan: python3 tests/daftar_transaksi_test.py
"""
import os
import sys
import tempfile

REPO_API = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "api")
sys.path.insert(0, REPO_API)
os.environ.pop("DATABASE_URL", None)
import index as mod  # noqa: E402

TMP = tempfile.mkdtemp(prefix="daftar_trx_")
mod.BASE = TMP
mod.DB_PATH = os.path.join(TMP, "d.db")
mod._USE_PG = False

FAILS = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else " :: " + str(extra)[:300]))
    if not cond:
        FAILS.append(label)


def seed():
    """7 transaksi: 5 Des 2026 (3 BELUM, 2 SELESAI), 2 Nov 2026 (1 BELUM)."""
    db = mod.DB()
    db.execute("INSERT INTO md_pelanggan(kode,nama,aktif) VALUES('CUST001','ANDRI',1)")
    db.execute("INSERT INTO md_pelanggan(kode,nama,aktif) VALUES('CUST002','KIKY',1)")
    rows = [
        ("TRX20261201-0001", "2026-12-01", "CUST001", 10000, "SELESAI"),
        ("TRX20261205-0001", "2026-12-05", "CUST002", 20000, "BELUM"),
        ("TRX20261214-0001", "2026-12-14", "CUST001", 30000, "BELUM"),
        ("TRX20261214-0002", "2026-12-14", "CUST002", 40000, "SELESAI"),
        ("TRX20261214-0003", "2026-12-14", "CUST001", 50000, "BELUM"),
        ("TRX20261120-0001", "2026-11-20", "CUST002", 60000, "SELESAI"),
        ("TRX20261121-0001", "2026-11-21", "CUST001", 70000, "BELUM"),
    ]
    for nt, tg, kp, tot, st in rows:
        db.execute(
            "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,total,status,sumber) "
            "VALUES(?,?,?,?,?,?,?)", (nt, tg, "JUAL", kp, tot, st, "KASIR"))
    db.commit()
    db.close()


def get(qs):
    code, _ct, raw = mod.handle("GET", "/api/dashboard", qs, None)
    body = raw if isinstance(raw, dict) else __import__("json").loads(raw.decode())
    return code, body


seed()

# 1. Default (tanpa parameter) tetap kompatibel: ada 'terakhir' & KPI
code, d = get("")
check("default: 200 & ada terakhir", code == 200 and isinstance(d.get("terakhir"), list), d)
check("default: KPI tetap ada", "total_barang" in d and "omzet_hari_ini" in d, list(d))

# 2. Filter bulan: Desember 2026 -> 5 baris
code, d = get("bulan=2026-12")
rows = d.get("terakhir") or []
check("bulan=2026-12: 5 transaksi", code == 200 and d.get("trx_total") == 5 and len(rows) == 5, (d.get("trx_total"), len(rows)))
check("bulan=2026-12: semua tanggal Desember",
      all(str(r["tgltrans"]).startswith("2026-12") for r in rows), [r["tgltrans"] for r in rows])

# 3. Filter bulan November 2026 -> 2 baris
code, d = get("bulan=2026-11")
check("bulan=2026-11: 2 transaksi", d.get("trx_total") == 2, d.get("trx_total"))

# 4. Filter status
code, d = get("bulan=2026-12&status=BELUM")
check("status=BELUM: 3 transaksi", d.get("trx_total") == 3 and all(r["status"] == "BELUM" for r in d["terakhir"]),
      [r["status"] for r in d.get("terakhir") or []])
code, d = get("bulan=2026-12&status=SELESAI")
check("status=SELESAI: 2 transaksi", d.get("trx_total") == 2 and all(r["status"] == "SELESAI" for r in d["terakhir"]),
      [r["status"] for r in d.get("terakhir") or []])
code, d = get("bulan=2026-12&status=SEMUA")
check("status=SEMUA: 5 transaksi", d.get("trx_total") == 5, d.get("trx_total"))
code, d = get("bulan=2026-12&status=ngawur")
check("status ngawur: 400", code == 400, (code, d))

# 5. Sort status: BELUM dulu
code, d = get("bulan=2026-12&sort=status")
st = [r["status"] for r in d["terakhir"]]
check("sort=status: BELUM dulu lalu SELESAI", st == sorted(st, key=lambda s: 0 if s == "BELUM" else 1) and st[0] == "BELUM", st)
code, d = get("bulan=2026-12&sort=lama")
tg = [r["tgltrans"] for r in d["terakhir"]]
check("sort=lama: tanggal naik", tg == sorted(tg), tg)
code, d = get("bulan=2026-12")
tg = [r["tgltrans"] for r in d["terakhir"]]
check("sort default: tanggal turun", tg == sorted(tg, reverse=True), tg)
code, d = get("bulan=2026-12&sort=ngawur")
check("sort ngawur: 400", code == 400, (code, d))

# 6. Cari: nomor transaksi, nama pelanggan, kode pelanggan
code, d = get("q=20261214-0002")
check("cari notrans: 1 hasil", d.get("trx_total") == 1 and d["terakhir"][0]["notrans"] == "TRX20261214-0002", d.get("trx_total"))
code, d = get("q=kiky")
check("cari nama pelanggan (huruf kecil): 2 hasil di bulan ini", d.get("trx_total") == 2, d.get("trx_total"))
code, d = get("q=KIKY&bulan=2026-12")
check("cari + bulan: 2 hasil Desember", d.get("trx_total") == 2, d.get("trx_total"))
code, d = get("q=tidakada")
check("cari tanpa hasil: 0", d.get("trx_total") == 0 and d["terakhir"] == [], d.get("trx_total"))

# 7. Halaman
code, d = get("bulan=2026-12&per_page=2&page=1")
check("halaman 1/3: 2 baris, total_pages=3", len(d["terakhir"]) == 2 and d.get("trx_total_pages") == 3, (len(d["terakhir"]), d.get("trx_total_pages")))
_hal1 = [r["notrans"] for r in d["terakhir"]]
code, d = get("bulan=2026-12&per_page=2&page=2")
_hal2 = [r["notrans"] for r in d["terakhir"]]
check("halaman 2 beda dari halaman 1", _hal2 and not set(_hal1) & set(_hal2), (_hal1, _hal2))
code, d = get("bulan=2026-12&per_page=2&page=99")
check("page terlalu besar: diklem ke halaman terakhir", d.get("trx_page") == 3 and len(d["terakhir"]) == 1, (d.get("trx_page"), len(d.get("terakhir") or [])))
code, d = get("bulan=2026-12&per_page=9999")
check("per_page terlalu besar: diklem <=200", d.get("trx_per_page") == 200, d.get("trx_per_page"))
code, d = get("bulan=2026-12&per_page=abc&page=xyz")
check("page/per_page ngawur: fallback aman", code == 200 and d.get("trx_page") == 1, (code, d.get("trx_page")))

# 8. hanya_trx=1: tanpa query KPI (dipakai auto-refresh daftar)
code, d = get("hanya_trx=1&bulan=2026-12&page=1")
check("hanya_trx: ada terakhir & meta", d.get("trx_total") == 5 and "total_barang" not in d, list(d))

# 9. bulan ngawur -> 400
code, d = get("bulan=2026-13")
check("bulan tak valid: 400", code == 400, (code, d))
code, d = get("bulan=0000-12")
check("bulan tahun 0000: 400 (bukan 500)", code == 400, (code, d))
code, d = get("bulan=9999-12")
check("bulan 9999-12: tidak 500", code == 200, (code, d))

# 10. Injection di q aman
code, d = get("q=%27%20OR%201%3D1--")
check("injection q: tidak membocorkan semua baris", code == 200 and d.get("trx_total") == 0, d.get("trx_total"))

# 11. Status baris memakai nilai tervalidasi (bukan dari client) & TIDAK ada ubah data
db = mod.DB()
_n = db.fetchone("SELECT COUNT(*) n FROM transaksi")
db.close()
check("baca daftar tidak mengubah data", int(_n["n"]) == 7, _n)

print("\nHASIL:", "SEMUA LULUS" if not FAILS else "%d GAGAL: %s" % (len(FAILS), FAILS))
sys.exit(0 if not FAILS else 1)
