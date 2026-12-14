"""Regresi nota thermal: ukuran MTR ditulis apa adanya, bukan luas sebagai jumlah.

Jalankan: python3 tests/cetak_ukuran_test.py  (stdlib saja, SQLite di /tmp)

Bug yang dijaga:
- Kasir menyimpan jmljual = jumlah x panjang x lebar (m²) dan nota lama mencetak
  "jmljual x panjang" sehingga input 4 x 2 tercetak "8 x 4".
- Ukuran desimal (0.1 x 0.2) menyisakan derau float 0.020000000000000004.
- Item non-MTR (PCS) yang kebetulan menyimpan panjang/lebar tidak boleh ikut
  dicetak sebagai ukuran.
"""
import os
import sys
import tempfile

REPO_API = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "api")
sys.path.insert(0, REPO_API)
os.environ.pop("DATABASE_URL", None)
import index as mod  # noqa: E402

TMP = tempfile.mkdtemp(prefix="cetak_ukuran_")
mod.BASE = TMP
mod.DB_PATH = os.path.join(TMP, "u.db")
mod._USE_PG = False

_db = mod.DB()
_db.execute("INSERT INTO md_pelanggan(kode,nama,aktif) VALUES('CUST900','UJI UKURAN',1)")
_db.execute("INSERT INTO md_barang(kode,nama,kodesatuan,hrg_jual,hrg_beli) VALUES('BRG-MTR','Mmt 280Gr','MTR',17000,10000)")
_db.execute("INSERT INTO md_barang(kode,nama,kodesatuan,hrg_jual,hrg_beli) VALUES('BRG-PCS','Jilid','PCS',5000,1000)")
_db.commit()
_db.close()

FAILS = []


def check(label, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + label + ("" if cond else " :: " + str(extra)[:400]))
    if not cond:
        FAILS.append(label)


def buat(notrans, detil):
    code, _ct, raw = mod.handle("POST", "/api/transaksi", "", {
        "notrans": notrans, "kodepelanggan": "CUST900", "detil": detil})
    assert code == 201, (code, raw)
    code, _ct, html = mod.handle("GET", "/api/cetak", "id=" + notrans, None)
    assert code == 200, code
    return html.decode("utf-8", "replace")


# 1. Input 4 x 2, jumlah 1 -> "4 x 2 (MTR)", bukan "8 x 4"
h = buat("TRX-UJI-0001", [{"kodebarang": "BRG-MTR", "namapesanan": "Banner", "satuanjual": "MTR",
                           "jmljual": 8, "panjang": 4, "lebar": 2, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 136000, "subtotal": 136000}])
check("4x2: '4 x 2 (MTR) : 136.000'", "4 x 2 (MTR) : 136.000" in h, h[-1200:])
check("4x2: tidak ada '8 x 4'", "8 x 4" not in h, h[-1200:])

# 2. Jumlah 2 -> pengali di depan
h = buat("TRX-UJI-0002", [{"kodebarang": "BRG-MTR", "namapesanan": "Banner 2", "satuanjual": "MTR",
                           "jmljual": 16, "panjang": 4, "lebar": 2, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 272000, "subtotal": 272000}])
check("jumlah2: '2 x 4 x 2 (MTR) : 272.000'", "2 x 4 x 2 (MTR) : 272.000" in h, h[-1200:])

# 3. Desimal 0.5 x 0.5
h = buat("TRX-UJI-0003", [{"kodebarang": "BRG-MTR", "namapesanan": "Stiker", "satuanjual": "MTR",
                           "jmljual": 0.25, "panjang": 0.5, "lebar": 0.5, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 4250, "subtotal": 4250}])
check("desimal: '0.5 x 0.5 (MTR) : 4.250'", "0.5 x 0.5 (MTR) : 4.250" in h, h[-1200:])

# 4. Derau float dari client dibulatkan (DB & nota)
h = buat("TRX-UJI-0004", [{"kodebarang": "BRG-MTR", "namapesanan": "Derau", "satuanjual": "MTR",
                           "jmljual": 0.020000000000000004, "panjang": 0.1, "lebar": 0.2,
                           "hrg_beli": 10000, "hrg_jual": 17000,
                           "hrg_terjual": 340.00000000000006, "subtotal": 340.00000000000006}])
check("derau: tidak muncul di nota", "0000000000" not in h, h[-1200:])
check("derau: '0.1 x 0.2 (MTR) : 340'", "0.1 x 0.2 (MTR) : 340" in h, h[-1200:])
_db = mod.DB()
_row = _db.fetchone("SELECT jmljual,panjang,lebar,subtotal FROM transaksi_detil WHERE notrans='TRX-UJI-0004'")
_hdr = _db.fetchone("SELECT total FROM transaksi WHERE notrans='TRX-UJI-0004'")
_db.close()
check("derau: DB rapi (0.02 / 340)", float(_row["jmljual"]) == 0.02 and float(_row["subtotal"]) == 340.0, dict(_row))
check("derau: total == subtotal", float(_hdr["total"]) == 340.0, dict(_hdr))

# 5. Legacy: lebar 0 / NULL tetap format lama tanpa spasi
h = buat("TRX-UJI-0005", [{"kodebarang": "BRG-MTR", "namapesanan": "Legacy", "satuanjual": "MTR",
                           "jmljual": 8, "panjang": 4, "lebar": 0, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 136000, "subtotal": 136000}])
check("legacy lebar=0: '8 x 4(MTR) : 136.000'", "8 x 4(MTR) : 136.000" in h, h[-1200:])

h = buat("TRX-UJI-0006", [{"kodebarang": "BRG-MTR", "namapesanan": "Legacy NULL", "satuanjual": "MTR",
                           "jmljual": 8, "panjang": 4, "lebar": None, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 136000, "subtotal": 136000}])
check("legacy lebar=None: '8 x 4(MTR) : 136.000'", "8 x 4(MTR) : 136.000" in h, h[-1200:])

# 6. Non-MTR dengan panjang/lebar: JANGAN jadi ukuran (jangan qty pecahan)
h = buat("TRX-UJI-0007", [{"kodebarang": "BRG-PCS", "namapesanan": "Jilid", "satuanjual": "PCS",
                           "jmljual": 3, "panjang": 4, "lebar": 2, "hrg_beli": 1000,
                           "hrg_jual": 5000, "hrg_terjual": 15000, "subtotal": 15000}])
check("PCS + dims: tetap '3 x 4(PCS) : 15.000'", "3 x 4(PCS) : 15.000" in h, h[-1200:])
check("PCS + dims: bukan qty pecahan", "0.375" not in h, h[-1200:])

# 7. Satuan huruf kecil 'mtr' tetap dianggap MTR
h = buat("TRX-UJI-0008", [{"kodebarang": "BRG-MTR", "namapesanan": "Lower", "satuanjual": "mtr",
                           "jmljual": 8, "panjang": 4, "lebar": 2, "hrg_beli": 10000,
                           "hrg_jual": 17000, "hrg_terjual": 136000, "subtotal": 136000}])
check("satuan 'mtr' kecil: '4 x 2 (mtr) : 136.000'", "4 x 2 (mtr) : 136.000" in h, h[-1200:])

print("\nHASIL:", "SEMUA LULUS" if not FAILS else "%d GAGAL: %s" % (len(FAILS), FAILS))
sys.exit(0 if not FAILS else 1)
