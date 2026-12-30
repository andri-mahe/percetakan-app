"""Percetakan API — Vercel Serverless Function (Python) + Supabase Postgres.

Env wajib di Vercel (simpan di Vercel > Settings > Environment Variables):
  SUPABASE_URL            https://<project-ref>.supabase.co
  SUPABASE_SERVICE_ROLE_KEY   service_role key (RAHASIA — jangan commit)
  DATABASE_URL            postgresql://... (pooler Supabase) — dipakai backend ini

Fallback lokal: bila DATABASE_URL kosong, pakai SQLite di folder ini
(untuk pengembangan di mesin sendiri, bukan untuk produksi Vercel).
"""

import hashlib
import html as H2
import json
import os
import re
import sqlite3
from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
_USE_PG = bool(DATABASE_URL)

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS md_satuan(kode TEXT PRIMARY KEY, nama TEXT);
CREATE TABLE IF NOT EXISTS md_kategori(kode TEXT PRIMARY KEY, nama TEXT, aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS md_kelompok(kode TEXT PRIMARY KEY, nama TEXT, aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS md_barang(
  kode TEXT PRIMARY KEY, nama TEXT, kodesatuan TEXT, kodekategori TEXT, kodekelompok TEXT,
  hrg_beli REAL DEFAULT 0, hrg_jual REAL DEFAULT 0,
  stok_awal REAL DEFAULT 0, stok_masuk REAL DEFAULT 0, stok_keluar REAL DEFAULT 0,
  stok_opname REAL DEFAULT 0, stok_min REAL DEFAULT 0, stok_max REAL DEFAULT 0,
  panjang REAL DEFAULT 0, lebar REAL DEFAULT 0, aktif INTEGER DEFAULT 1,
  stok_asal TEXT DEFAULT '', jns_stok TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS md_pelanggan(
  kode TEXT PRIMARY KEY, nama TEXT, alamat TEXT, kota TEXT, provinsi TEXT,
  telp1 TEXT DEFAULT '', telp2 TEXT DEFAULT '', email TEXT DEFAULT '',
  min_beli REAL DEFAULT 0, aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS md_pemasok(
  kode TEXT PRIMARY KEY, nama TEXT, alamat TEXT, kota TEXT, provinsi TEXT,
  telp1 TEXT DEFAULT '', email TEXT DEFAULT '', aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS md_karyawan(
  kode TEXT PRIMARY KEY, nama TEXT, jabatan TEXT DEFAULT '', aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS md_user(
  id TEXT PRIMARY KEY, namauser TEXT, pswd TEXT, aktiflogin INTEGER DEFAULT 1,
  izinhrg INTEGER DEFAULT 0, updatehrg INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS md_jenis_nontunai(kode TEXT PRIMARY KEY, nama TEXT);
CREATE TABLE IF NOT EXISTS transaksi(
  notrans TEXT PRIMARY KEY, tgltrans TEXT, jns TEXT DEFAULT 'JUAL',
  kodepelanggan TEXT, kodekaryawan TEXT, kodesales TEXT DEFAULT '',
  catatan TEXT DEFAULT '', jasadesain REAL DEFAULT 0, biayalain REAL DEFAULT 0,
  diskon REAL DEFAULT 0, total REAL DEFAULT 0, bayar REAL DEFAULT 0,
  uangmuka REAL DEFAULT 0,
  kembalian REAL DEFAULT 0, status TEXT DEFAULT 'SELESAI', tglorder TEXT DEFAULT '', tglestimasi TEXT DEFAULT '',
  sumber TEXT DEFAULT '', tglbayar TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS transaksi_detil(
  id INTEGER PRIMARY KEY AUTOINCREMENT, notrans TEXT, kodebarang TEXT,
  namapesanan TEXT DEFAULT '', satuanjual TEXT, jmljual REAL DEFAULT 0,
  panjang REAL DEFAULT 0, lebar REAL DEFAULT 0,
  hrg_beli REAL DEFAULT 0, hrg_jual REAL DEFAULT 0, hrg_terjual REAL DEFAULT 0,
  subtotal REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tr_kartu_piutang(
  nopiutang TEXT PRIMARY KEY, kodepelanggan TEXT, tgl TEXT, total REAL DEFAULT 0,
  sisa REAL DEFAULT 0, status TEXT DEFAULT 'BELUM LUNAS');
CREATE TABLE IF NOT EXISTS keuangan(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tgl TEXT, nokas TEXT DEFAULT '', idkas TEXT DEFAULT '',
  keterangan TEXT, jenis TEXT, jumlah REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS app_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tgl TEXT, jam TEXT, keterangan TEXT, user_id TEXT DEFAULT '');
"""


class DB:
    """Adapter tipis SQLite/Postgres agar logika endpoint sama di dua tempat."""

    def __init__(self):
        if _USE_PG:
            import psycopg2
            import psycopg2.extras

            self._pg = psycopg2
            self._extras = psycopg2.extras
            self.conn = None
        else:
            self.path = os.path.join(BASE, "percetakan_local.db")
            self.conn = sqlite3.connect(self.path)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.executescript(SCHEMA_SQLITE)
            # Migrasi DB lama: CREATE TABLE IF NOT EXISTS tidak menambah kolom
            # ke tabel yang sudah ada, jadi pastikan kolom baru ada.
            _cols = [r[1] for r in self.conn.execute("PRAGMA table_info(transaksi)")]
            if _cols and "uangmuka" not in _cols:
                self.conn.execute(
                    "ALTER TABLE transaksi ADD COLUMN uangmuka REAL DEFAULT 0")
            if _cols and "sumber" not in _cols:
                self.conn.execute(
                    "ALTER TABLE transaksi ADD COLUMN sumber TEXT DEFAULT ''")
            if _cols and "tglbayar" not in _cols:
                self.conn.execute(
                    "ALTER TABLE transaksi ADD COLUMN tglbayar TEXT DEFAULT ''")
                # Transaksi lama yang sudah lunas: tanggal bayar diisi dengan
                # tanggal transaksinya (asumsi bayar = saat transaksi dibuat),
                # supaya omzet basis kas tidak hilang untuk data historis.
                self.conn.execute(
                    "UPDATE transaksi SET tglbayar=tgltrans "
                    "WHERE (tglbayar IS NULL OR tglbayar='') AND status='SELESAI'")
            self.conn.commit()
            self._seed_sqlite()

    # ---------- koneksi ----------
    # PERF: satu koneksi Postgres dipakai ulang untuk SEMUA query dalam satu
    # request. Sebelumnya execute() membuka koneksi pooler baru per query
    # (TLS+auth ~1,5 dtk/query -> dashboard 6 query = ~10 dtk). Koneksi
    # ditutup hanya oleh handle() di finally, bukan per query.
    _pg_conn = None

    def _pgconnect(self):
        if self._pg_conn is None or getattr(self._pg_conn, "closed", 1):
            self._pg_conn = self._pg.connect(DATABASE_URL)
        return self._pg_conn

    def close(self):
        if _USE_PG and self._pg_conn is not None and not getattr(self._pg_conn, "closed", 1):
            try:
                self._pg_conn.close()
            except Exception:
                pass
            self._pg_conn = None
        elif not _USE_PG:
            try:
                self.conn.close()
            except Exception:
                pass

    def _seed_sqlite(self):
        c = self.conn
        cur = c.execute("SELECT COUNT(*) n FROM md_satuan")
        if cur.fetchone()["n"] == 0:
            c.executemany(
                "INSERT OR IGNORE INTO md_satuan VALUES(?,?)",
                [("PCS", "Pieces"), ("MTR", "Meter"), ("LBR", "Lembar"),
                 ("RIM", "Rim"), ("BOX", "Box"), ("SET", "Set")],
            )
            c.executemany("INSERT OR IGNORE INTO md_kategori VALUES(?,?,1)",
                          [("C001", "Bahan Cetak"), ("C002", "Jasa"), ("C003", "Sparepart")])
            c.executemany("INSERT OR IGNORE INTO md_kelompok VALUES(?,?,1)",
                          [("K001", "Bahan"), ("K002", "Hasil Produksi")])
            c.execute("INSERT OR IGNORE INTO md_user VALUES('admin','Administrator',?,1,1,1)",
                      (hashlib.md5("admin123".encode()).hexdigest(),))
            c.execute("INSERT OR IGNORE INTO md_karyawan VALUES('K001','Kasir Percetakan','Kasir',1)")
            c.commit()

    # ---------- eksekusi ----------
    def execute(self, sql, args=()):
        """Jalankan SQL ?-placeholder; kembalikan list[dict]. Untuk PG, konversi %s.

        PG: pakai koneksi bersama milik request ini (jangan commit/close per
        query — commit hanya dilakukan path tulis via commit()).
        """
        if _USE_PG:
            sql_pg = sql.replace("?", "%s")
            conn = self._pgconnect()
            cur = conn.cursor(cursor_factory=self._extras.RealDictCursor)
            try:
                cur.execute(sql_pg, args)
                if cur.description:
                    return [dict(r) for r in cur.fetchall()]
                return []
            finally:
                cur.close()
        cur = self.conn.execute(sql, args)
        if cur.description:
            rows = [dict(r) for r in cur.fetchall()]
        else:
            rows = []
        self.conn.commit()
        return rows

    def commit(self):
        """Commit transaksi tulis (PG). Aman dipanggil di mode SQLite (no-op)."""
        if _USE_PG and self._pg_conn is not None and not getattr(self._pg_conn, "closed", 1):
            self._pg_conn.commit()

    def executescript_tx(self, statements):
        """Jalankan beberapa (sql,args) dalam satu transaksi terbaik-untuk-kita.

        SQLite: satu koneksi -> commit sekali di akhir.
        Postgres: satu koneksi -> commit sekali (all-or-nothing).
        """
        if _USE_PG:
            conn = self._pgconnect()
            try:
                cur = conn.cursor()
                for sql, args in statements:
                    cur.execute(sql.replace("?", "%s"), args)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                cur.close()
        else:
            try:
                for sql, args in statements:
                    self.conn.execute(sql, args)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def fetchone(self, sql, args=()):
        rows = self.execute(sql, args)
        return rows[0] if rows else None

    def fetchall(self, sql, args=()):
        return self.execute(sql, args)

    def pragma_fields(self, tbl):
        if _USE_PG:
            rows = self.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name=? ORDER BY ordinal_position", (tbl,))
            return [r["column_name"] for r in rows]
        return [f[1] for f in self.conn.execute(f"PRAGMA table_info({tbl})")]

    def upsert(self, sql, args=()):
        """INSERT OR REPLACE (SQLite) / ON CONFLICT DO UPDATE (Postgres)."""
        if _USE_PG:
            # ubah "INSERT OR REPLACE INTO t(cols) VALUES(...)" -> ON CONFLICT DO NOTHING lalu UPDATE terpisah di caller bila perlu
            # Pendekatan aman: coba insert; bila conflict, update via caller terpisah.
            raise NotImplementedError("upsert PG handled by caller")
        self.execute(sql, args)


def get_db():
    return DB()


def log_stmt(keterangan):
    now = datetime.now()
    return ("INSERT INTO app_log(tgl,jam,keterangan) VALUES(?,?,?)",
            (now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), keterangan))


def jmul(qs, key, default=""):
    v = qs.get(key, [default])
    return v[0] if v else default


# ---------------- handler (dipanggil Vercel & lokal) ----------------

def handle(method, path, query_string="", body=None):
    """Return (status, content_type, bytes)."""
    qs = parse_qs(query_string or "")
    parsed_path = urlparse(path).path
    # Vercel rewrite /cetak/:id -> /api/cetak.py?id=:id membuat PATH_INFO
    # berakhiran .py; tanpa normalisasi ini handler mengembalikan 404.
    if parsed_path.endswith(".py"):
        parsed_path = parsed_path[:-3] or "/"
    db = get_db()
    try:
        if method == "GET" and parsed_path in ("/", "/index.html", "/index"):
            p = os.path.join(BASE, "public", "index.html")
            # di Vercel, public/ disajikan sebagai static; fallback baca file bila ada
            if os.path.exists(p):
                data = open(p, "rb").read()
                return 200, "text/html; charset=utf-8", data
            return 200, "text/html; charset=utf-8", b"<h1>Percetakan</h1>"

        m = re.match(r"^/cetak/(.+)$", parsed_path)
        if m and method == "GET":
            _auto = (jmul(qs, "print", "") or "").lower() in ("1", "true", "yes")
            return cetak(db, m.group(1), auto_print=_auto)

        if method == "GET" and parsed_path in ("/api/cetak", "/cetak"):
            _cid = jmul(qs, "id", "")
            if _cid:
                _auto = (jmul(qs, "print", "") or "").lower() in ("1", "true", "yes")
                return cetak(db, _cid, auto_print=_auto)
            return _json({"error": "id kosong"}, 400)

        if parsed_path == "/api/health" and method == "GET":
            return _json({"ok": True, "app": "Percetakan",
                          "db": "supabase-postgres" if _USE_PG else "sqlite-lokal",
                          "supabase_url_set": bool(os.environ.get("SUPABASE_URL"))})

        if parsed_path == "/api/dashboard" and method == "GET":
            _res = dashboard(db, qs)
            if isinstance(_res, tuple):
                return _json(_res[0], _res[1])
            return _json(_res)

        if parsed_path == "/api/barang" and method == "GET":
            return _json(list_barang(db, qs))

        if parsed_path == "/api/pelanggan" and method == "GET":
            return _json(list_pelanggan(db, qs))

        if parsed_path == "/api/pemasok" and method == "GET":
            return _json(db.fetchall("SELECT * FROM md_pemasok LIMIT 500"))

        if parsed_path == "/api/transaksi" and method == "GET":
            _res = get_transaksi(db, qs)
            # Detail transaksi yang tidak ada harus 404 (dulu 200 + body error).
            if isinstance(_res, dict) and _res.get("error") == "not found":
                return _json({"error": "transaksi tidak ditemukan"}, 404)
            return _json(_res)

        if parsed_path == "/api/laporan" and method == "GET":
            return _json(laporan(db, qs))

        if parsed_path == "/api/transaksi/status" and method == "POST":
            return post_transaksi_status(db, body or {})

        if parsed_path == "/api/transaksi/bayar" and method == "POST":
            return post_transaksi_bayar(db, body or {})

        if parsed_path == "/api/transaksi" and method == "DELETE":
            return delete_transaksi(db, qs, body or {})

        if parsed_path == "/api/transaksi" and method == "POST":
            return post_transaksi(db, body or {})

        if parsed_path == "/api/barang" and method == "POST":
            return post_barang(db, body or {})

        if parsed_path == "/api/pelanggan" and method == "POST":
            return post_pelanggan(db, body or {})

        if parsed_path == "/api/import" and method == "POST":
            return do_import(db, body or {})

        return _json({"error": "not found"}, 404)
    except Exception as e:
        import traceback
        traceback.print_exc()
        # rollback koneksi bersama agar request berikutnya tidak mewarisi
        # transaksi aborted (PG: satu error membatalkan seluruh transaksi).
        try:
            if _USE_PG and db._pg_conn is not None and not getattr(db._pg_conn, "closed", 1):
                db._pg_conn.rollback()
        except Exception:
            pass
        return _json({"error": str(e)}, 500)
    finally:
        db.close()


def _json(obj, code=200):
    return code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False, default=str).encode()


def _today():
    return date.today().isoformat()


_BULAN_RE = re.compile(r"^(?!0000)\d{4}-(0[1-9]|1[0-2])$")
_SORT_TRX = ("baru", "lama", "status")
_STATUS_TRX = ("SEMUA", "BELUM", "SELESAI")


def _rentang_bulan(bulan):
    """'2026-12' -> ('2026-12-01', '2026-12-31'). tgltrans bertipe teks YYYY-MM-DD.

    Tahun 9999-12 tidak dihitung dari tanggal murni (tahun 10000 di luar
    jangkauan datetime.date), tapi cukup dibatasi '9999-12-31'.
    """
    y, m = int(bulan[:4]), int(bulan[5:7])
    awal = bulan + "-01"
    if y == 9999 and m == 12:
        return awal, "9999-12-31"
    if m == 12:
        _next = date(y + 1, 1, 1)
    else:
        _next = date(y, m + 1, 1)
    _akhir = date.fromordinal(_next.toordinal() - 1)
    return awal, _akhir.isoformat()


def dashboard(db, qs=None):
    """KPI + daftar transaksi (per bulan, filter status, cari, halaman).

    Query string opsional:
      bulan     : YYYY-MM (default bulan berjalan)
      status    : SEMUA (default) | BELUM | SELESAI
      q         : cari di no trans / kode & nama pelanggan / nama pesanan
      sort      : baru (default) | lama | status (BELUM dulu)
      page      : 1..N (default 1)
      per_page  : 1..200 (default 25)
      hanya_trx : '1' -> lewati query KPI (dipakai refresh daftar saja)
    """
    qs = qs or {}
    today = _today()

    def satu(sql, args=(), key="n", alt="s"):
        r = db.fetchone(sql, args) or {}
        return r.get(key, r.get(alt, 0))

    bulan = (jmul(qs, "bulan", "") or "").strip()
    if not bulan:
        bulan = today[:7]
    if not _BULAN_RE.match(bulan):
        return {"error": "bulan harus format YYYY-MM"}, 400

    status = ((jmul(qs, "status", "") or "SEMUA").strip() or "SEMUA").upper()
    if status not in _STATUS_TRX:
        return {"error": "status harus SEMUA/BELUM/SELESAI"}, 400

    sort = ((jmul(qs, "sort", "") or "baru").strip() or "baru").lower()
    if sort not in _SORT_TRX:
        return {"error": "sort harus baru/lama/status"}, 400

    # Wildcard LIKE dibuang supaya '%'/'_' tidak jadi pola pencarian liar.
    q = (jmul(qs, "q", "") or "").strip().replace("%", "").replace("_", "")
    hanya_trx = str(jmul(qs, "hanya_trx", "") or "").strip().lower() in ("1", "true", "yes")

    try:
        page = max(1, int(jmul(qs, "page", "1") or 1))
    except Exception:
        page = 1
    try:
        per_page = int(jmul(qs, "per_page", "25") or 25)
    except Exception:
        per_page = 25
    per_page = min(200, max(1, per_page))

    d1, d2 = _rentang_bulan(bulan)
    where = ["t.tgltrans >= ?", "t.tgltrans <= ?"]
    args = [d1, d2]
    if status != "SEMUA":
        where.append("UPPER(COALESCE(t.status,'')) = ?")
        args.append(status)
    if q:
        like = "%" + q.upper() + "%"
        where.append(
            "(UPPER(COALESCE(t.notrans,'')) LIKE ?"
            " OR UPPER(COALESCE(t.kodepelanggan,'')) LIKE ?"
            " OR UPPER(COALESCE(p.nama,'')) LIKE ?"
            " OR EXISTS(SELECT 1 FROM transaksi_detil d WHERE d.notrans=t.notrans"
            "           AND UPPER(COALESCE(d.namapesanan,'')) LIKE ?))")
        args.extend([like, like, like, like])
    wsql = " WHERE " + " AND ".join(where)

    total = int((db.fetchone(
        "SELECT COUNT(*) n FROM transaksi t "
        "LEFT JOIN md_pelanggan p ON p.kode=t.kodepelanggan" + wsql, tuple(args)) or {}).get("n") or 0)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page

    if sort == "lama":
        order = "t.tgltrans ASC, t.notrans ASC"
    elif sort == "status":
        order = ("CASE WHEN UPPER(COALESCE(t.status,''))='BELUM' THEN 0 ELSE 1 END, "
                 "t.tgltrans DESC, t.notrans DESC")
    else:
        order = "t.tgltrans DESC, t.notrans DESC"

    terakhir = db.fetchall(
        "SELECT t.notrans,t.tgltrans,t.total,t.status,t.kodepelanggan,p.nama AS nama_pelanggan "
        "FROM transaksi t LEFT JOIN md_pelanggan p ON p.kode=t.kodepelanggan" + wsql +
        " ORDER BY " + order + " LIMIT ? OFFSET ?",
        tuple(args) + (per_page, offset))

    hasil = {
        "terakhir": terakhir,
        "trx_total": total,
        "trx_page": page,
        "trx_per_page": per_page,
        "trx_total_pages": total_pages,
        "trx_bulan": bulan,
        "trx_status": status,
        "trx_q": q,
        "trx_sort": sort,
    }
    if hanya_trx:
        return hasil

    hasil.update({
        # Dashboard: omzet hanya penjualan (JUAL), bukan order.
        "trans_hari_ini": satu("SELECT COUNT(*) n FROM transaksi WHERE tgltrans=? AND jns='JUAL'", (today,)),
        "omzet_hari_ini": satu("SELECT COALESCE(SUM(total),0) s FROM transaksi WHERE tgltrans=? AND jns='JUAL'", (today,), alt="s"),
        "total_barang": satu("SELECT COUNT(*) n FROM md_barang"),
        "total_pelanggan": satu("SELECT COUNT(*) n FROM md_pelanggan"),
        "piutang": satu("SELECT COALESCE(SUM(sisa),0) s FROM tr_kartu_piutang WHERE status<>'LUNAS'", alt="s"),
        "piutang_count": satu("SELECT COUNT(*) n FROM tr_kartu_piutang WHERE status<>'LUNAS'"),
    })
    return hasil


def list_barang(db, qs=None):
    qs = qs or {}
    try:
        page = max(1, int(jmul(qs, "page", "1") or 1))
    except Exception:
        page = 1
    try:
        per_page = int(jmul(qs, "per_page", "25") or 25)
    except Exception:
        per_page = 25
    per_page = min(500, max(1, per_page))
    q = (jmul(qs, "q", "") or "").strip()
    where = ""
    args = []
    if q:
        like = f"%{q}%"
        where = "WHERE (kode LIKE ? OR nama LIKE ?)"
        args = [like, like]
    total = int((db.fetchone(f"SELECT COUNT(*) n FROM md_barang {where}", tuple(args)) or {}).get("n") or 0)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    # SQLite & Postgres sama-sama mendukung LIMIT/OFFSET dengan placeholder.
    rows = db.fetchall(
        "SELECT *, (COALESCE(stok_awal,0)+COALESCE(stok_masuk,0)-COALESCE(stok_keluar,0)+COALESCE(stok_opname,0)) AS stok_akhir "
        f"FROM md_barang {where} ORDER BY nama, kode LIMIT ? OFFSET ?",
        tuple(args + [per_page, offset]))
    return {"data": rows, "total": total, "page": page, "per_page": per_page,
            "total_pages": total_pages, "q": q}


def _jenis_kode_pelanggan(kode):
    """Jenis/prefix pelanggan dari kodenya: CUST / C / C.AGENT / CL / CS / ''.

    Khusus C: hanya kode C<angka murni> (deret lama C2611xxx/C2612xxx);
    CUST316, CL001, CS001, C.AGENT001 BUKAN jenis C.
    """
    k = str(kode or "").strip().upper()
    if k.startswith("C.AGENT"):
        return "C.AGENT"
    if k.startswith("CUST"):
        return "CUST"
    if k.startswith("CL") and k[2:].isdigit():
        return "CL"
    if k.startswith("CS") and k[2:].isdigit():
        return "CS"
    if re.fullmatch(r"C[0-9]+", k):
        return "C"
    return ""


def list_pelanggan(db, qs=None):
    """Daftar pelanggan. Query opsional:
      sort  : nama (default) | kode
      arah  : asc (default)  | desc
      jenis : CUST | C | C.AGENT | CL | CS (kosong/tak dikenal = semua)
      q     : cari nama/kode (LIKE)
    Bentuk hasil tetap ARRAY polos supaya Kasir & cache lama tidak rusak.
    """
    qs = qs or {}
    sort = (jmul(qs, "sort", "nama") or "nama").strip().lower()
    if sort not in ("nama", "kode"):
        sort = "nama"
    arah = (jmul(qs, "arah", "asc") or "asc").strip().lower()
    arah_sql = "DESC" if arah == "desc" else "ASC"
    jenis = (jmul(qs, "jenis", "") or "").strip().upper()
    q = (jmul(qs, "q", "") or "").strip()
    conds, args = [], []
    if q:
        like = f"%{q}%"
        conds.append("(kode LIKE ? OR nama LIKE ?)")
        args += [like, like]
    sql = "SELECT * FROM md_pelanggan" + (" WHERE " + " AND ".join(conds) if conds else "")
    rows = list(db.fetchall(sql, tuple(args)) or [])
    if jenis in _JENIS_KODE_PELANGGAN:
        rows = [r for r in rows if _jenis_kode_pelanggan((r or {}).get("kode")) == jenis]
    if sort == "kode":
        rows.sort(key=lambda r: (str((r or {}).get("kode") or "").upper()), reverse=(arah_sql == "DESC"))
    else:
        rows.sort(key=lambda r: (str((r or {}).get("nama") or "").upper(),
                                 str((r or {}).get("kode") or "").upper()),
                  reverse=(arah_sql == "DESC"))
    return rows


def get_transaksi(db, qs):
    nid = jmul(qs, "id", "")
    if nid:
        t = db.fetchone("SELECT * FROM transaksi WHERE notrans=?", (nid,))
        if not t:
            return {"error": "not found"}
        d = db.fetchall("SELECT * FROM transaksi_detil WHERE notrans=? ORDER BY id", (nid,))
        return {**t, "detil": d}
    return db.fetchall("SELECT * FROM transaksi ORDER BY tgltrans DESC, notrans DESC LIMIT 200")


def laporan(db, qs=None):
    # Hanya penjualan (jns='JUAL') yang masuk omzet/laporan keuangan.
    # Order lama (jns='ORDER', ex Sales Order) tetap tersimpan & bisa dicari,
    # tapi TIDAK dihitung: order != penjualan (di aplikasi lama penjualan TJ
    # dibuat dari SO — menghitung keduanya = dobel).
    #
    # Filter opsional (query string):
    #   dari, sampai   : rentang tanggal YYYY-MM-DD (inklusif). Kosong = semua.
    #   bulan          : YYYY-MM (satu bulan penuh), alternatif dari/sampai.
    #   kelompok       : kode kelompok barang (01=MMT, 03=XEROX, 04=JASA, 02=PENJUALAN,
    #                    05=KALENDER, ''=tanpa kelompok/LAINNYA). Kosong = semua kelompok.
    #   sort           : 'desc' (terbaru dulu, default) | 'asc' (terlama dulu)
    #                    untuk per_hari & per_bulan (& pasangan per-kelompoknya).
    #   gabungan       : '1' -> kelompok digabung jadi 1 baris total per hari/bulan.
    def _q(k):
        v = (qs or {}).get(k) or [""]
        return (v[0] if isinstance(v, list) else v or "")
    dari = (_q("dari") or "").strip()
    sampai = (_q("sampai") or "").strip()
    bulan_q = (_q("bulan") or "").strip()
    kel_q = (_q("kelompok") or "").strip()
    sort_q = (_q("sort") or "desc").strip().lower()
    gabungan = (_q("gabungan") or "").strip() in ("1", "true", "True")
    if bulan_q and re.fullmatch(r"\d{4}-\d{2}", bulan_q):
        dari = bulan_q + "-01"
        y, mo = int(bulan_q[:4]), int(bulan_q[5:7])
        import calendar as _cal
        sampai = f"{y:04d}-{mo:02d}-{_cal.monthrange(y, mo)[1]:02d}"
    # Validasi ringan: hanya terima format tanggal yang masuk akal, selain itu abaikan.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dari or ""):
        dari = ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", sampai or ""):
        sampai = ""
    if dari and sampai and sampai < dari:
        dari, sampai = sampai, dari
    # Kondisi WHERE dasar (selalu hanya JUAL).
    #
    # TANGGAL ACUAN LAPORAN = TANGGAL PEMBAYARAN (basis kas), bukan tanggal
    # order:
    #   - transaksi SUDAH DIBAYAR (status SELESAI) difilter & dikelompokkan
    #     oleh tglbayar (tanggal pelunasan). Order 15-Desember yang dibayar
    #     10-Januari masuk omzet JANUARI, bukan Desember.
    #   - Jika tglbayar kosong (data lama sebelum kolom ini ada) fallback ke
    #     tgltrans supaya omzet historis tidak hilang.
    #   - transaksi BELUM dibayar tidak punya tanggal bayar, tanggal acuan-nya
    #     = tgltrans (tanggal order); ia TIDAK masuk omzet, hanya muncul di
    #     seksi 'belum_dibayar' yang terpisah (nama produk + nominal).
    TGL_EFF = "COALESCE(NULLIF(tglbayar,''), tgltrans)"
    conds = ["jns = 'JUAL'"]
    params = []
    if dari:
        conds.append(f"{TGL_EFF} >= ?"); params.append(dari)
    if sampai:
        conds.append(f"{TGL_EFF} <= ?"); params.append(sampai)
    W = " AND ".join(conds)
    # Permintaan admin (2026-12-30): total omzet = transaksi SUDAH DIBAYAR
    # (status SELESAI) saja. Transaksi BELUM dibayar TIDAK masuk angka omzet
    # mana pun (per hari/bulan/kelompok, per barang, terlaris, ringkasan);
    # ia dilaporkan terpisah di seksi 'belum_dibayar' (nama produk + nominal).
    W_PAID = W + " AND status = 'SELESAI'"
    W_UNPAID = W + " AND (status IS NULL OR status <> 'SELESAI')"
    # Kondisi kelompok hanya untuk query detil (join md_barang).
    # Kode '0' adalah nilai lama DB lokal (kolom integer) = tanpa kelompok.
    kel_cond, kel_params = "", []
    if kel_q == "__LAINNYA__":
        kel_cond = " AND (b.kodekelompok IS NULL OR b.kodekelompok IN ('', '0'))"
    elif kel_q:
        kel_cond = " AND b.kodekelompok = ?"; kel_params = [kel_q]
    KEL_EXPR = "CASE WHEN b.kodekelompok IS NULL OR b.kodekelompok IN ('', '0') THEN '__LAINNYA__' ELSE b.kodekelompok END"
    D = "DESC" if sort_q != "asc" else "ASC"
    # --- Per hari (gabungan): omzet header + jasa/lain/diskon + barang dari detil ---
    per = db.fetchall(
        f"SELECT {TGL_EFF} AS tgl, COUNT(*) jml, "
        "COALESCE(SUM(total),0) omzet, "
        "COALESCE(SUM(jasadesain),0) jasa, "
        "COALESCE(SUM(biayalain),0) biaya_lain, "
        "COALESCE(SUM(diskon),0) diskon "
        f"FROM transaksi WHERE {W_PAID} GROUP BY tgl ORDER BY tgl {D} LIMIT 366",
        tuple(params))
    detil_hari = {}
    for r in db.fetchall(
            f"SELECT {TGL_EFF} AS tgl, COALESCE(SUM(d.subtotal),0) AS barang, "
            "COALESCE(SUM(t.jasadesain),0) AS jasa_h, COALESCE(SUM(t.biayalain),0) AS lain_h, "
            "COALESCE(SUM(t.diskon),0) AS disk_h "
            "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
            "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
            f"WHERE {W_PAID}{kel_cond} "
            "GROUP BY tgl",
            tuple(params + kel_params)):
        detil_hari[r["tgl"]] = {
            "barang": float(r["barang"] or 0),
            "jasa": float(r["jasa_h"] or 0),
            "lain": float(r["lain_h"] or 0),
            "disk": float(r["disk_h"] or 0),
        }
    for r in per:
        dh = detil_hari.get(r["tgl"], {})
        # Bila filter kelompok aktif, penjualan_barang/jasa/lain/diskon per hari
        # dihitung hanya dari detil kelompok itu (jasa/lain/diskon header
        # dibagi proporsional thd subtotal detil kelompok tsb).
        if kel_q:
            r["penjualan_barang"] = dh.get("barang", 0.0)
            r["jasa"] = dh.get("jasa", 0.0)
            r["biaya_lain"] = dh.get("lain", 0.0)
            r["diskon"] = dh.get("disk", 0.0)
            r["omzet"] = (r["penjualan_barang"] + r["jasa"] + r["biaya_lain"] - r["diskon"])
        else:
            r["penjualan_barang"] = dh.get("barang", 0.0)
        r["_hitung"] = r["penjualan_barang"] + float(r["jasa"] or 0) + float(r["biaya_lain"] or 0) - float(r["diskon"] or 0)
        r["selisih"] = float(r["omzet"] or 0) - r["_hitung"]
        del r["_hitung"]
    # Rincian BULANAN yang bisa diaudit (ini yang dulu tidak ada -> terlihat selisih).
    bulan_rows = db.fetchall(
        f"SELECT substr({TGL_EFF},1,7) AS bulan, COUNT(*) jml, "
        "COALESCE(SUM(total),0) total, "
        "COALESCE(SUM(jasadesain),0) jasa, "
        "COALESCE(SUM(biayalain),0) biaya_lain, "
        "COALESCE(SUM(diskon),0) diskon "
        f"FROM transaksi WHERE {W_PAID} GROUP BY bulan ORDER BY bulan {D} LIMIT 24",
        tuple(params))
    detil_bulan = {}
    for r in db.fetchall(
            f"SELECT substr({TGL_EFF},1,7) AS bulan, COALESCE(SUM(d.subtotal),0) AS barang, "
            "COALESCE(SUM(t.jasadesain),0) AS jasa_h, COALESCE(SUM(t.biayalain),0) AS lain_h, "
            "COALESCE(SUM(t.diskon),0) AS disk_h "
            "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
            "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
            f"WHERE {W_PAID}{kel_cond} "
            "GROUP BY bulan",
            tuple(params + kel_params)):
        detil_bulan[r["bulan"]] = {
            "barang": float(r["barang"] or 0),
            "jasa": float(r["jasa_h"] or 0),
            "lain": float(r["lain_h"] or 0),
            "disk": float(r["disk_h"] or 0),
        }
    per_bulan = []
    for r in bulan_rows:
        b = r["bulan"]
        db_ = detil_bulan.get(b, {})
        barang = db_.get("barang", 0.0)
        if kel_q:
            jasa = db_.get("jasa", 0.0); lain = db_.get("lain", 0.0); disk = db_.get("disk", 0.0)
            total = (barang + jasa + lain - disk)
        else:
            total = float(r["total"] or 0)
            jasa = float(r["jasa"] or 0); lain = float(r["biaya_lain"] or 0); disk = float(r["diskon"] or 0)
        per_bulan.append({
            "bulan": b, "jml": r["jml"],
            "penjualan_barang": barang, "jasa": jasa, "biaya_lain": lain, "diskon": disk,
            "total": total, "selisih": total - (barang + jasa + lain - disk),
        })
    # Bila filter kelompok aktif, buang baris yang tidak punya detil kelompok
    # itu sama sekali (semua angka 0) supaya tabel tidak penuh baris kosong.
    if kel_q:
        per = [r for r in per if (r.get("penjualan_barang") or 0) != 0 or (r.get("omzet") or 0) != 0]
        per_bulan = [r for r in per_bulan if (r.get("penjualan_barang") or 0) != 0 or (r.get("total") or 0) != 0]
    # --- Per kelompok (MMT / XEROX / JASA / ...) per hari & per bulan ---
    # Satu baris = satu kelompok pada satu tanggal/bulan, berisi:
    #   barang (subtotal detil kelompok itu), jasa/lain/diskon header transaksi
    #   yang ada detil kelompok itu (dijumlah apa adanya per transaksi; bila
    #   sebuah transaksi punya detil 2 kelompok, jasa/lain/diskon ikut di
    #   kedua kelompok — kolom 'total' kelompok = barang+jasa+lain-diskon
    #   tetap balance per baris; grand total gabungan tetap dari per_hari).
    #   produk[] = rincian per barang di dalam kelompok itu (AC, AP, sticker...).
    def _kel_rows(group_expr, date_alias):
        rows = db.fetchall(
            f"SELECT {group_expr} AS {date_alias}, "
            f"{KEL_EXPR} AS kodekelompok, "
            "COALESCE(MAX(k.nama),'LAINNYA') AS namakelompok, "
            f"COUNT(DISTINCT d.notrans) AS jmltrx, COUNT(*) AS jmlbaris, "
            "COALESCE(SUM(d.subtotal),0) AS barang, "
            "COALESCE(SUM(d.jmljual),0) AS qty "
            "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
            "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
            "LEFT JOIN md_kelompok k ON k.kode=b.kodekelompok "
            f"WHERE {W_PAID}{kel_cond} "
            f"GROUP BY {group_expr}, {KEL_EXPR} "
            f"ORDER BY {date_alias} {D}, barang DESC",
            tuple(params + kel_params))
        # jasa/lain/diskon header per (tanggal, kelompok) — dari transaksi2
        # yang punya detil di kelompok itu. Transaksi multi-kelompok: header
        # ikut ke tiap kelompoknya (tidak didobel di grand total gabungan).
        hdr = {}
        for r in db.fetchall(
                f"SELECT {group_expr} AS {date_alias}, "
                f"{KEL_EXPR} AS kodekelompok, "
                "SUM(t.jasadesain) AS jasa, SUM(t.biayalain) AS lain, SUM(t.diskon) AS disk "
                "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
                "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
                f"WHERE {W_PAID}{kel_cond} "
                f"GROUP BY {group_expr}, {KEL_EXPR}",
                tuple(params + kel_params)):
            hdr[(r[date_alias], r["kodekelompok"])] = (
                float(r["jasa"] or 0), float(r["lain"] or 0), float(r["disk"] or 0))
        # rincian produk per (tanggal, kelompok)
        prod = {}
        for r in db.fetchall(
                f"SELECT {group_expr} AS {date_alias}, "
                f"{KEL_EXPR} AS kodekelompok, "
                "d.kodebarang, COALESCE(MAX(b.nama), MAX(d.namapesanan), d.kodebarang) AS namabarang, "
                "COALESCE(SUM(d.jmljual),0) AS qty, COALESCE(SUM(d.subtotal),0) AS subtotal, COUNT(*) AS jml "
                "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
                "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
                f"WHERE {W_PAID}{kel_cond} "
                f"GROUP BY {group_expr}, {KEL_EXPR}, d.kodebarang "
                f"ORDER BY subtotal DESC",
                tuple(params + kel_params)):
            prod.setdefault((r[date_alias], r["kodekelompok"]), []).append({
                "kodebarang": r["kodebarang"], "namabarang": r["namabarang"],
                "qty": float(r["qty"] or 0), "subtotal": float(r["subtotal"] or 0),
                "jml": r["jml"],
            })
        out = []
        for r in rows:
            key = (r[date_alias], r["kodekelompok"])
            jasa, lain, disk = hdr.get(key, (0.0, 0.0, 0.0))
            barang = float(r["barang"] or 0)
            out.append({
                date_alias: r[date_alias],
                "kodekelompok": r["kodekelompok"], "namakelompok": r["namakelompok"],
                "jmltrx": r["jmltrx"], "jmlbaris": r["jmlbaris"],
                "penjualan_barang": barang, "jasa": jasa, "biaya_lain": lain, "diskon": disk,
                "total": barang + jasa + lain - disk,
                "qty": float(r["qty"] or 0),
                "produk": prod.get(key, []),
            })
        return out
    if gabungan:
        per_kel_harian, per_kel_bulanan = [], []
    else:
        per_kel_harian = _kel_rows(TGL_EFF, "tgl")
        per_kel_bulanan = _kel_rows("substr(" + TGL_EFF + ",1,7)", "bulan")
    # --- Daftar kelompok untuk dropdown filter frontend ---
    daftar_kelompok = db.fetchall(
        "SELECT k.kode, k.nama FROM md_kelompok k ORDER BY k.kode")
    daftar_kelompok.append({"kode": "__LAINNYA__", "nama": "LAINNYA"})
    ter = db.fetchall(
        "SELECT d.kodebarang, b.nama AS namabarang, COALESCE(SUM(d.jmljual),0) qty, COALESCE(SUM(d.subtotal),0) nilai "
        "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans LEFT JOIN md_barang b ON b.kode=d.kodebarang "
        f"WHERE {W_PAID}{kel_cond} "
        "GROUP BY d.kodebarang, b.nama ORDER BY qty DESC LIMIT 20",
        tuple(params + kel_params))
    # Pendapatan per barang (penjualan saja, dikelompokkan per kode barang).
    per_barang = db.fetchall(
        "SELECT d.kodebarang, COALESCE(MAX(b.nama), MAX(d.namapesanan), d.kodebarang) AS namabarang, "
        "COUNT(*) AS jml_transaksi, COALESCE(SUM(d.jmljual),0) AS qty, "
        "COALESCE(SUM(d.subtotal),0) AS pendapatan_barang "
        "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans LEFT JOIN md_barang b ON b.kode=d.kodebarang "
        f"WHERE {W_PAID}{kel_cond} "
        "GROUP BY d.kodebarang ORDER BY pendapatan_barang DESC",
        tuple(params + kel_params))
    total_jasa = float(db.fetchone(
        f"SELECT COALESCE(SUM(jasadesain),0) s FROM transaksi WHERE {W_PAID}"
        if not kel_q else
        "SELECT COALESCE(SUM(t.jasadesain),0) s FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
        "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
        f"WHERE {W_PAID}{kel_cond}",
        tuple(params + kel_params))["s"] or 0)
    # Rekap bayar berdasarkan kolom status (SELESAI=sudah bayar/diambil,
    # selain itu termasuk BELUM). Hanya dihitung bila filter kelompok
    # kosong supaya tidak dobel: transaksi multi-kelompok ikut ke tiap
    # kelompoknya di tabel per-kelompok, tapi di sini satu transaksi =
    # satu hitungan terhadap grand total laporan yang sama.
    # Basis kas: yang SELESAI dihitung menurut tanggal pembayaran,
    # yang BELUM menurut tanggal order (tgltrans).
    _bayar = {"selesai_jml": 0, "selesai_nominal": 0.0, "belum_jml": 0, "belum_nominal": 0.0}
    _bayar_per_bulan = []
    if not kel_q:
        r = db.fetchone(f"SELECT COUNT(*) jml, COALESCE(SUM(total),0) nom FROM transaksi WHERE {W_PAID}",
                        tuple(params)) or {}
        _bayar["selesai_jml"] = int(r.get("jml") or 0)
        _bayar["selesai_nominal"] = float(r.get("nom") or 0)
        rb = db.fetchone(f"SELECT COUNT(*) jml, COALESCE(SUM(total),0) nom FROM transaksi WHERE {W_UNPAID}",
                         tuple(params)) or {}
        _bayar["belum_jml"] = int(rb.get("jml") or 0)
        _bayar["belum_nominal"] = float(rb.get("nom") or 0)
        _bb = {}
        for r in db.fetchall(
                f"SELECT substr({TGL_EFF},1,7) bulan, "
                f"SUM(CASE WHEN status='SELESAI' THEN 1 ELSE 0 END) selesai_jml, "
                f"SUM(CASE WHEN status='SELESAI' THEN total ELSE 0 END) selesai_nominal, "
                f"SUM(CASE WHEN status IS NULL OR status<>'SELESAI' THEN 1 ELSE 0 END) belum_jml, "
                f"SUM(CASE WHEN status IS NULL OR status<>'SELESAI' THEN total ELSE 0 END) belum_nominal "
                f"FROM transaksi WHERE {W} GROUP BY substr({TGL_EFF},1,7)",
                tuple(params)):
            _bulan = r["bulan"] or ""
            _bb[_bulan] = {
                "bulan": _bulan,
                "selesai_jml": int(r["selesai_jml"] or 0),
                "selesai_nominal": float(r["selesai_nominal"] or 0),
                "belum_jml": int(r["belum_jml"] or 0),
                "belum_nominal": float(r["belum_nominal"] or 0),
            }
        _bayar_per_bulan = [_bb[b] for b in sorted(_bb, reverse=(D == "DESC"))]
    total_barang_all = float(db.fetchone(
        "SELECT COALESCE(SUM(d.subtotal),0) s FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
        "LEFT JOIN md_barang b ON b.kode=d.kodebarang "
        f"WHERE {W_PAID}{kel_cond}",
        tuple(params + kel_params))["s"] or 0)
    # Belum dibayar: daftar produk (detil transaksi belum lunas) beserta nama
    # produk dan nominal, untuk ditampilkan TERPISAH dari omzet (belum masuk
    # omzet) tetapi tetap ada dalam laporan & export Excel.
    belum_dibayar = []
    if not kel_q:
        for r in db.fetchall(
                "SELECT d.kodebarang, COALESCE(MAX(b.nama), MAX(d.namapesanan), d.kodebarang) AS namabarang, "
                "COALESCE(SUM(d.subtotal),0) AS nominal, COUNT(*) AS jml_transaksi, "
                "COALESCE(SUM(d.jmljual),0) AS qty "
                "FROM transaksi_detil d JOIN transaksi t ON t.notrans=d.notrans "
                f"LEFT JOIN md_barang b ON b.kode=d.kodebarang "
                f"WHERE {W_UNPAID}{kel_cond} "
                "GROUP BY d.kodebarang ORDER BY nominal DESC",
                tuple(params + kel_params)):
            belum_dibayar.append({
                "kodebarang": r["kodebarang"], "namabarang": r["namabarang"],
                "nominal": float(r["nominal"] or 0), "jml_transaksi": int(r["jml_transaksi"] or 0),
                "qty": float(r["qty"] or 0),
            })
    ringkasan = {
        "pendapatan_barang": total_barang_all,
        "jasa_desain": total_jasa,
        "jumlah_barang_terjual": len(per_barang),
        "dari": dari, "sampai": sampai, "kelompok": kel_q,
        "sort": sort_q, "gabungan": gabungan,
        "bayar_selesai_jml": _bayar["selesai_jml"],
        "bayar_selesai_nominal": _bayar["selesai_nominal"],
        "bayar_belum_jml": _bayar["belum_jml"],
        "bayar_belum_nominal": _bayar["belum_nominal"],
    }
    return {"per_hari": per, "per_bulan": per_bulan, "terlaris": ter,
            "per_barang": per_barang, "ringkasan": ringkasan, "bayar": _bayar,
            "bayar_per_bulan": _bayar_per_bulan,
            "per_kel_harian": per_kel_harian, "per_kel_bulanan": per_kel_bulanan,
            "belum_dibayar": belum_dibayar,
            "kelompok": daftar_kelompok}


def cetak(db, notrans, auto_print=False):
    """Nota thermal 80mm seperti struk lama (semua jalur print memakai ini).

    Logo hitam-putih (public/logo-thermal.png, mode '1') di atas, lalu
    header toko, #notrans, tanggal DD/MM/YYYY jam, pelanggan, item, ringkasan
    (Total Jenis/Subtotal/Uang Muka/Bayar/Kekurangan), info transfer, penutup.
    Uang Muka = kolom uangmuka, Bayar = kolom bayar (input Kasir);
    Kembalian tampil bila >0; Kekurangan = total - uangmuka - bayar.
    Baris lama (uangmuka 0, bayar terisi) ditampilkan sebagai uang muka.
    auto_print hanya menambah script window.print.
    """
    t = db.fetchone("SELECT * FROM transaksi WHERE notrans=?", (notrans,))
    if not t:
        return 404, "text/html; charset=utf-8", b"<h1>Transaksi tidak ditemukan</h1>"
    p = db.fetchone("SELECT * FROM md_pelanggan WHERE kode=?", (t.get("kodepelanggan") or "",)) or {}
    d = db.fetchall("SELECT * FROM transaksi_detil WHERE notrans=? ORDER BY id", (notrans,))

    def _num(v):
        try:
            return float(v or 0)
        except Exception:
            return 0.0

    def _rp(v):
        # Format ribuan Indonesia: 34250 -> "34.250"
        return f"{_num(v):,.0f}".replace(",", ".")

    def _qty(v):
        # Format angka tanpa notasi eksponen (5e-05) dan tanpa nol berlebih.
        try:
            f = float(v or 0)
        except Exception:
            return str(v or 0)
        s = ("%.4f" % f).rstrip("0").rstrip(".")
        return "0" if s in ("", "-0", "-") else s

    def _tgl(v):
        s = str(v or "")
        # DB menyimpan YYYY-MM-DD; struk lama memakai DD/MM/YYYY (+ jam bila ada)
        if len(s) >= 10 and s[4] == "-" and s[7] == "-":
            return f"{s[8:10]}/{s[5:7]}/{s[0:4]}" + ((" " + s[11:19]) if len(s) > 10 else "")
        return s

    esc = lambda s: H2.escape(str(s or ""))
    sep = "-" * 42
    lines = []
    for x in d:
        nama = esc(x.get("namapesanan") or "") or "-"
        jml = esc(_qty(x.get("jmljual")))
        sub = _rp(x.get("subtotal"))
        pj = _num(x.get("panjang"))
        lb = _num(x.get("lebar"))
        jmlv = _num(x.get("jmljual"))
        _sat = str(x.get("satuanjual") or "").strip().upper()
        # Baris MTR berukuran (panjang & lebar terisi) ditulis apa adanya:
        # "4 x 2 (MTR) : 136.000" — bukan luasnya sebagai jumlah ("8 x 4").
        # Hanya untuk satuan MTR: item PCS/LBR yang kebetulan menyimpan panjang/
        # lebar tetap memakai format lama (jangan cetak qty pecahan).
        if _sat == "MTR" and pj > 0 and lb > 0:
            _base = round(jmlv / (pj * lb), 4) if pj * lb > 0 else jmlv
            _dim = "%s x %s" % (_qty(pj), _qty(lb))
            if abs(_base - 1) < 0.00005:
                _jml_txt = _dim
            else:
                _jml_txt = "%s x %s" % (_qty(_base), _dim)
            rinc = "%s (%s) : %s" % (_jml_txt, esc(x.get("satuanjual") or ""), sub)
        else:
            # Format lama (persis seperti sebelumnya): "1 x 1(PCS) : 32.000"
            rinc = "%s x %s(%s) : %s" % (jml, esc(_qty(pj) if pj else "1"),
                                        esc(x.get("satuanjual") or ""), sub)
        lines.append(
            '<div class="item"><div>%s</div><div>%s</div></div>' % (nama, rinc))
    jasa = _num(t.get("jasadesain"))
    lain = _num(t.get("biayalain"))
    disk = _num(t.get("diskon"))
    if jasa > 0:
        lines.append('<div class="item"><div>Jasa Desain -</div><div>1 x 1(PCS) : %s</div></div>' % _rp(jasa))
    if lain > 0:
        lines.append('<div class="item"><div>Biaya Lain -</div><div>1 x 1(PCS) : %s</div></div>' % _rp(lain))
    total_jenis = len(d) + (1 if jasa > 0 else 0) + (1 if lain > 0 else 0)
    subtotal = sum(_num(x.get("subtotal")) for x in d) + jasa + lain - disk
    total = _num(t.get("total")) or subtotal
    # Uang Muka = kolom uangmuka; Bayar = kolom bayar. Baris lama hasil impor
    # (sumber kosong, uangmuka 0 tetapi bayar terisi) ditampilkan sebagai uang
    # muka supaya konsisten dengan nota lama. Transaksi Kasir (sumber KASIR)
    # tidak memakai heuristik ini karena nilainya eksplisit.
    _um = _num(t.get("uangmuka"))
    _by = _num(t.get("bayar"))
    _legacy = str(t.get("sumber") or "").strip().upper() != "KASIR"
    if _um == 0 and _by > 0 and _legacy:
        uang_muka, bayar = _by, 0.0
    else:
        uang_muka, bayar = _um, _by
    kekurangan = total - uang_muka - bayar
    # Kembalian tampilan dihitung dari angka yang ditampilkan (konsisten
    # untuk baris lama yang kolom kembalian-nya belum terisi server).
    kembalian = max(0.0, uang_muka + bayar - total)
    cust = esc(p.get("nama") or t.get("kodepelanggan") or "-")
    _auto_script = "<script>window.addEventListener('load',function(){setTimeout(function(){window.print()},150)})</script>" if auto_print else ""
    html = f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><title>Faktur {esc(notrans)}</title>
<style>
@page {{ size: 80mm auto; margin: 0; }}
* {{ box-sizing: border-box; }}
/* Lebar body dipaku 80mm (bukan cuma @page) supaya preview Chrome pun
   tampil sempit seperti struk, tidak melebar ke A4. Chrome sering
   mengabaikan @page size untuk Save as PDF / printer biasa. */
body {{ font-family: "Courier New", monospace; margin: 0 auto; width: 80mm; max-width: 80mm; padding: 6mm 4mm; color: #000; background:#fff; }}
.logo {{ text-align:center; margin:0 0 2mm; }}
.logo img {{ width: 62mm; height:auto; image-rendering: pixelated; }}
.hdr {{ text-align:center; font-size: 3.4mm; line-height:1.35; }}
.hdr .toko {{ font-weight:bold; font-size: 4.2mm; }}
.sep {{ font-size: 3mm; letter-spacing: 1px; margin: 2mm 0; text-align:center; }}
.row {{ font-size: 3.4mm; line-height:1.4; }}
.item {{ font-size: 3.4mm; line-height:1.4; margin-bottom:1mm; }}
.item div:first-child {{ white-space: nowrap; overflow:hidden; text-overflow: ellipsis; }}
.sum {{ font-size: 3.4mm; line-height:1.5; }}
.sum td:first-child {{ padding-right: 2mm; white-space: nowrap; }}
.pay {{ font-size: 3.2mm; line-height:1.4; text-align:center; }}
.btn {{ display:block; margin:4mm auto 0; font-size:4mm; padding:2mm 6mm; }}
@media print {{ .btn {{ display:none; }} body {{ padding: 2mm 3mm; }} }}
</style></head><body>
<div class="logo"><img src="/logo-thermal.png" alt="Selomukti Digital Printing"></div>
<div class="hdr"><div class="toko">Selomukti Digital Printing</div>
<div>Ngangkruk, Selokaton, Kec. Gondangrejo, Kabupaten Karanganyar, Jawa Tengah 57188</div>
<div>Email : selomukti1@gmail.com</div></div>
<div class="sep">{sep}</div>
<div class="row"><div>#{esc(notrans)}</div>
<div>Tgl. Order :{esc(_tgl(t.get('tgltrans')))}</div>
<div>Cust : {cust}</div></div>
<div class="sep">{sep}</div>
{''.join(lines)}
<div class="sep">{sep}</div>
<table class="sum"><tr><td>Total Jenis :</td><td>{total_jenis}</td></tr>
<tr><td>Subtotal :</td><td>{_rp(subtotal)}</td></tr></table>
<div class="sep">{sep}</div>
<table class="sum"><tr><td>Uang Muka :</td><td>{_rp(uang_muka)}</td></tr>
<tr><td>Bayar :</td><td>{_rp(bayar)}</td></tr>
{'<tr><td>Kembalian :</td><td>' + _rp(kembalian) + '</td></tr>' if kembalian > 0 else '<tr><td>Kekurangan :</td><td>' + _rp(max(0, kekurangan)) + '</td></tr>'}</table>
<div class="sep">{sep}</div>
<div class="pay">Pembayaran transfer melalui No Rek BSI 7002133185 / an : MUSTOFA<br>---Terima Kasih---</div>
<div class="sep">{sep}</div>
<button class="btn" onclick="window.print()">Cetak</button>{_auto_script}</body></html>"""
    return 200, "text/html; charset=utf-8", html.encode()


def post_transaksi_status(db, body):
    """Ubah status pembayaran/pengambilan satu transaksi: BELUM | SELESAI.

    Dipakai halaman detail transaksi dari tombol Ubah status di dashboard.
    Nilai dinormalisasi strip+upper lalu divalidasi whitelist, jadi string
    berisi SQL tidak pernah sampai ke UPDATE (semua tetap terparameterisasi).
    """
    notrans = str(body.get("notrans") or "").strip()
    status = str(body.get("status") or "").strip().upper()
    if not notrans:
        return _json({"error": "notrans kosong"}, 400)
    if status not in ("BELUM", "SELESAI"):
        return _json({"error": "status harus BELUM atau SELESAI"}, 400)
    row = db.fetchone("SELECT status FROM transaksi WHERE notrans=?", (notrans,))
    if not row:
        return _json({"error": "transaksi tidak ditemukan"}, 404)
    old_status = row.get("status")
    # Tanggal bayar (basis kas):
    #   - transisi ke SELESAI -> tglbayar = hari ini (pelunasan terjadi sekarang)
    #   - transisi ke BELUM -> tglbayar = '' (tidak lagi lunas)
    #   - lainnya (SELESAI->SELESAI) -> pertahankan tglbayar yang ada
    db.execute(
        "UPDATE transaksi SET status=?, "
        "tglbayar = CASE "
        "  WHEN ?='SELESAI' AND ?<>'SELESAI' THEN ? "
        "  WHEN ?='BELUM' AND ?='SELESAI' THEN '' "
        "  ELSE tglbayar END "
        "WHERE notrans=?",
        (status, status, old_status, _today(), status, old_status, notrans))
    db.execute(*log_stmt(f"Ubah status {notrans}: {old_status} -> {status}"))
    db.commit()
    return _json({"ok": True, "notrans": notrans, "status": status})


def _ur_num(v):
    """Cast aman ke float untuk kolom uang transaksi (teks korup -> 0)."""
    try:
        return float(v or 0)
    except Exception:
        return 0.0


def post_transaksi(db, body):
    detil = body.get("detil") or []
    if not detil:
        return _json({"error": "detil kosong"}, 400)
    today = _today()
    # Nomor transaksi: MAX(nomor urut hari ini)+1, BUKAN COUNT(*)+1 — COUNT
    # bisa bentrok (UNIQUE) kalau ada transaksi yang dihapus di tengah.
    _pref = "TRX" + today.replace("-", "") + "-"
    _rows = db.fetchall("SELECT notrans FROM transaksi WHERE notrans LIKE ?", (_pref + "%",))
    _mx = 0
    for _r in _rows:
        _tail = str(_r.get("notrans") or "").rsplit("-", 1)[-1]
        # Hanya digit ASCII 1..9 karakter: isdigit() juga True untuk '²'
        # (int() menolaknya) dan int() bisa ValueError untuk string panjang,
        # sehingga entri notrans aneh tidak boleh membuat POST 500.
        if 0 < len(_tail) <= 9 and _tail.isascii() and _tail.isdigit():
            try:
                _mx = max(_mx, int(_tail))
            except ValueError:
                pass
    notrans = body.get("notrans") or f"{_pref}{_mx + 1:04d}"
    jasa = round(float(body.get("jasadesain") or 0), 2)
    lain = round(float(body.get("biayalain") or 0), 2)
    disk = round(float(body.get("diskon") or 0), 2)
    # Bulatkan dulu tiap rincian, lalu jumlahkan nilai yang SAMA dengan yang
    # di-INSERT supaya total == sum(subtotal) + jasa + lain - disk persis.
    # (Juga membuang derau float: 0.1*0.2 = 0.020000000000000004 -> 0.02.)
    _det = []
    for x in detil:
        _det.append((
            x.get("kodebarang", ""), x.get("namapesanan", ""), x.get("satuanjual", "PCS"),
            round(float(x.get("jmljual") or 0), 4),
            round(float(x.get("panjang") or 0), 4),
            round(float(x.get("lebar") or 0), 4),
            round(float(x.get("hrg_beli") or 0), 2),
            round(float(x.get("hrg_jual") or 0), 2),
            round(float(x.get("hrg_terjual") or 0), 2),
            round(float(x.get("subtotal") or 0), 2),
        ))
    total = round(sum(r[9] for r in _det) + jasa + lain - disk, 2)
    _um = _ur_num(body.get("uangmuka"))
    _by = _ur_num(body.get("bayar"))
    # Kembalian dihitung server (jangan percaya nilai client).
    _kembali = max(0.0, _um + _by - total)
    # Status hanya boleh BELUM/SELESAI (dipakai dashboard & rekap laporan).
    _status = str(body.get("status") or "SELESAI").strip().upper()
    if _status not in ("BELUM", "SELESAI"):
        return _json({"error": "status harus BELUM atau SELESAI"}, 400)

    # Tanggal pembayaran (basis kas): status SELESAI pada saat dibuat
    # berarti pelunasan terjadi sekarang -> isi tglbayar. BELUM -> kosong.
    _tglbayar = today if _status == "SELESAI" else ""

    stmts: list[tuple[str, tuple]] = [(
        "INSERT INTO transaksi(notrans,tgltrans,jns,kodepelanggan,kodekaryawan,kodesales,catatan,jasadesain,biayalain,diskon,total,bayar,uangmuka,kembalian,status,tglorder,tglestimasi,sumber,tglbayar) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (notrans, body.get("tgltrans") or today, body.get("jns", "JUAL"),
         body.get("kodepelanggan", ""), body.get("kodekaryawan", "K001"),
         body.get("kodesales", ""), body.get("catatan", ""), jasa, lain, disk, total,
         _by, _um, _kembali, _status,
         body.get("tglorder", ""), body.get("tglestimasi", ""), "KASIR", _tglbayar),
    )]
    for (_kb, _np, _sj, _jml, _pj, _lb, _hb, _hj, _ht, _sub) in _det:
        stmts.append((
            "INSERT INTO transaksi_detil(notrans,kodebarang,namapesanan,satuanjual,jmljual,panjang,lebar,hrg_beli,hrg_jual,hrg_terjual,subtotal) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (notrans, _kb, _np, _sj, _jml, _pj, _lb, _hb, _hj, _ht, _sub),
        ))
        stmts.append((
            "UPDATE md_barang SET stok_keluar=COALESCE(stok_keluar,0)+? WHERE kode=?",
            (_jml, _kb),
        ))
    stmts.append(log_stmt(f"Transaksi {notrans} total {total}"))
    db.executescript_tx(stmts)
    return _json({"ok": True, "notrans": notrans, "total": total}, 201)


def _uang_arg(v):
    """Parse nominal uang dari client: None/'' -> 0.0; negatif/bukan angka -> ValueError."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return 0.0
    if isinstance(v, bool):
        raise ValueError("bukan angka")
    if isinstance(v, (int, float)):
        try:
            x = float(v)
        except (OverflowError, ValueError):
            raise ValueError("angka terlalu besar")
    elif isinstance(v, str):
        s = v.strip()
        if not re.fullmatch(r"[0-9]+([.,][0-9]+)?", s):
            raise ValueError("bukan angka")
        if re.fullmatch(r"[0-9]+[.,][0-9]{3}", s):
            # "5.000" ambigu: bisa 5000 (ribuan) atau 5 (desimal). Tolak supaya
            # tidak diam-diam jadi 1000x lebih kecil.
            raise ValueError("pakai angka polos tanpa titik ribuan, mis. 34250")
        x = float(s.replace(",", "."))
    else:
        raise ValueError("bukan angka")
    if x != x or x in (float("inf"), float("-inf")) or x < 0:
        raise ValueError("harus angka >= 0")
    return round(x, 2)


def post_transaksi_bayar(db, body):
    """Simpan Uang Muka & Bayar untuk transaksi yang sudah ada.

    Dipakai halaman Detail Transaksi (dashboard) supaya pembayaran bisa diisi /
    diubah setelah transaksi dibuat. Kembalian selalu dihitung server:
    max(0, uangmuka+bayar-total); nilai kembalian dari client diabaikan.

    Basis kas (tanggal pembayaran):
    - Jika uangmuka+bayar >= total dan status belum SELESAI -> transaksi lunas
      sekarang: status -> SELESAI dan tglbayar = hari ini (tanggal pelunasan).
    - Jika sudah SELESAI tapi tglbayar masih kosong -> isi tglbayar = hari ini
      (fallback data lama / pelunasan tanpa catatan status).
    - Jika pembayaran masih kurang -> status & tglbayar tidak diubah.
    Total & status transaksi tidak diubah selain transisi ke SELESAi di atas.
    """
    notrans = str(body.get("notrans") or "").strip()
    if not notrans:
        return _json({"error": "notrans kosong"}, 400)
    try:
        um = _uang_arg(body.get("uangmuka"))
        by = _uang_arg(body.get("bayar"))
    except ValueError as e:
        return _json({"error": f"uangmuka/bayar harus angka >= 0 ({e})"}, 400)
    row = db.fetchone(
        "SELECT notrans,total,status,tglbayar FROM transaksi WHERE notrans=?",
        (notrans,))
    if not row:
        return _json({"error": "transaksi tidak ditemukan"}, 404)
    total = float(row.get("total") or 0)
    kemb = max(0.0, um + by - total)
    kurang = max(0.0, total - um - by)
    today = _today()
    old_status = str(row.get("status") or "").strip().upper()
    old_tglbayar = str(row.get("tglbayar") or "").strip()
    lunas = (um + by) >= total
    set_status = old_status
    set_tglbayar = old_tglbayar
    if lunas and old_status != "SELESAI":
        set_status = "SELESAI"
        set_tglbayar = today
    elif old_status == "SELESAI" and not old_tglbayar:
        set_tglbayar = today
    db.execute(
        "UPDATE transaksi SET uangmuka=?,bayar=?,kembalian=?,status=?,tglbayar=? WHERE notrans=?",
        (um, by, kemb, set_status, set_tglbayar, notrans))
    db.execute(*log_stmt(f"Bayar {notrans}: UM {um} + Bayar {by} (total {total}, kembalian {kemb}, status {old_status} -> {set_status}, tglbayar {set_tglbayar})"))
    db.commit()
    return _json({"ok": True, "notrans": notrans, "total": total, "uangmuka": um,
                  "bayar": by, "kembalian": kemb, "kekurangan": kurang,
                  "status": set_status, "tglbayar": set_tglbayar})


def delete_transaksi(db, qs, body):
    """Hapus transaksi + rinciannya. DELETE /api/transaksi?id=<notrans>.

    Pengaman:
    - body.konfirmasi harus sama persis dengan notrans (cegah hapus tak sengaja
      / request "nyasar" dari skrip).
    - Stok hanya dikoreksi untuk transaksi bersumber KASIR; transaksi lama/impor
      (sumber kosong) dibiarkan karena stok barang hasil impor berupa snapshot,
      bukan hasil increment aplikasi.
    """
    notrans = (jmul(qs, "id", "") or "").strip()
    if not notrans:
        return _json({"error": "id (notrans) kosong"}, 400)
    konf = str((body or {}).get("konfirmasi") or "").strip()
    if konf != notrans:
        return _json({"error": "konfirmasi tidak cocok dengan notrans"}, 400)
    row = db.fetchone("SELECT notrans,sumber FROM transaksi WHERE notrans=?", (notrans,))
    if not row:
        return _json({"error": "transaksi tidak ditemukan"}, 404)
    detil = db.fetchall(
        "SELECT kodebarang,jmljual FROM transaksi_detil WHERE notrans=?", (notrans,))
    _sumber = str(row.get("sumber") or "").strip().upper()
    stmts: list[tuple[str, tuple]] = [("DELETE FROM transaksi_detil WHERE notrans=?", (notrans,))]
    if _sumber == "KASIR":
        for d in detil:
            q = float(d.get("jmljual") or 0)
            if q != 0:
                # Koreksi balik stok keluar persis sebesar yang ditambahkan saat
                # simpan (termasuk qty negatif); jangan sampai negatif.
                # EXISTS: kalau request lain sudah lebih dulu menghapus header,
                # koreksi ini tidak dijalankan lagi (cegah koreksi dobel).
                stmts.append((
                    "UPDATE md_barang SET stok_keluar="
                    "CASE WHEN COALESCE(stok_keluar,0)-? < 0 THEN 0 "
                    "ELSE COALESCE(stok_keluar,0)-? END "
                    "WHERE kode=? AND EXISTS(SELECT 1 FROM transaksi WHERE notrans=?)",
                    (q, q, d.get("kodebarang", ""), notrans),
                ))
    stmts.append(("DELETE FROM transaksi WHERE notrans=?", (notrans,)))
    stmts.append(log_stmt(
        f"Hapus transaksi {notrans} ({len(detil)} rincian, stok dikoreksi: {'ya' if _sumber == 'KASIR' else 'tidak'})"))
    db.executescript_tx(stmts)
    return _json({"ok": True, "notrans": notrans, "detil_dihapus": len(detil),
                  "stok_dikoreksi": _sumber == "KASIR"})


def _upsert_row(db, tbl, cols, vals, pk="kode"):
    """Upsert generik: SQLite INSERT OR REPLACE; Postgres INSERT ... ON CONFLICT."""
    ph = ",".join("?" * len(cols))
    collist = ",".join(cols)
    if _USE_PG:
        updates = ",".join(f"{c}=EXCLUDED.{c}" for c in cols if c != pk)
        sql = (f"INSERT INTO {tbl}({collist}) VALUES({ph}) "
               f"ON CONFLICT ({pk}) DO UPDATE SET {updates}" if updates else
               f"INSERT INTO {tbl}({collist}) VALUES({ph}) ON CONFLICT ({pk}) DO NOTHING")
        db.execute(sql, vals)
    else:
        db.execute(f"INSERT OR REPLACE INTO {tbl}({collist}) VALUES({ph})", vals)


def _generate_kode_barang(db):
    """Kode otomatis BRG### dari nomor terbesar yang sudah ada (sistem yang membuat).

    Pakai parameter LIKE ? (bukan literal 'BRG%') agar aman di adapter PG:
    psycopg2 menganggap % sebagai placeholder, literal % menghancurkan
    jumlah parameter ("tuple index out of range").
    """
    row = db.fetchone(
        "SELECT MAX(CAST(SUBSTR(kode,4) AS INTEGER)) n FROM md_barang WHERE kode LIKE ?", ("BRG%",)) or {}
    try:
        n = int(row.get("n") or 0)
    except Exception:
        n = 0
    while True:
        n += 1
        kode = f"BRG{n:03d}"
        if not db.fetchone("SELECT kode FROM md_barang WHERE kode=?", (kode,)):
            return kode


def post_barang(db, body):
    nama = str(body.get("nama") or "").strip()
    if not nama:
        return _json({"error": "nama barang wajib diisi"}, 400)
    # Kode otomatis dari sistem bila form dikosongkan / tidak dikirim.
    kode = str(body.get("kode") or "").strip().upper() or _generate_kode_barang(db)
    existing = db.fetchone("SELECT * FROM md_barang WHERE kode=?", (kode,))
    cols = ["kode", "nama", "kodesatuan", "kodekategori", "kodekelompok", "hrg_beli", "hrg_jual",
            "stok_awal", "stok_masuk", "stok_keluar", "stok_opname", "stok_min", "stok_max",
            "panjang", "lebar", "aktif"]
    # Mode edit lewat form web: hanya field form boleh menimpa stock ledger lama.
    def _num(key, default=0.0):
        if key in body and body.get(key) not in (None, ""):
            return float(body.get(key) or 0)
        return float(default)

    vals = (kode, nama, str(body.get("kodesatuan") or "PCS"),
            str(body.get("kodekategori") or ((existing or {}).get("kodekategori") or "")),
            str(body.get("kodekelompok") or ((existing or {}).get("kodekelompok") or "")),
            _num("hrg_beli", (existing or {}).get("hrg_beli") or 0),
            _num("hrg_jual", (existing or {}).get("hrg_jual") or 0),
            _num("stok_awal", (existing or {}).get("stok_awal") or 0),
            _num("stok_masuk", (existing or {}).get("stok_masuk") or 0),
            _num("stok_keluar", (existing or {}).get("stok_keluar") or 0),
            _num("stok_opname", (existing or {}).get("stok_opname") or 0),
            _num("stok_min", (existing or {}).get("stok_min") or 0),
            _num("stok_max", (existing or {}).get("stok_max") or 0),
            _num("panjang", (existing or {}).get("panjang") or 0),
            _num("lebar", (existing or {}).get("lebar") or 0), 1)
    _upsert_row(db, "md_barang", cols, vals)
    db.execute(*log_stmt(f"Barang {kode}"))
    db.commit()  # PG: execute() tidak commit per query lagi (lihat DB.execute)
    return _json({"ok": True, "kode": kode, "hrg_jual": float(vals[6])}, 201)


# Jenis kode pelanggan yang bisa dipilih admin di Kasir.
# Keterangan resmi admin:
#   CUST    = pelanggan lama (katalog awal web CUST001..CUST316)
#   C       = pelanggan baru — TETAP ikut deret lama C2611xxx/C2612xxx
#             (saat ini tertinggi C2612001, jadi berikutnya C2612002)
#   C.AGENT = pelanggan broker/diskon (C.AGENT001..)
#   CL      = pelanggan baru yang ditawari/dichat langsung oleh admin (CL001..)
#   CS      = pelanggan lama BUMDes/Anton (CS001..)
_JENIS_KODE_PELANGGAN = {
    "CUST": ("CUST", 4),        # (prefix, start_index substr 1-based)
    "C": ("C", 1),
    "C.AGENT": ("C.AGENT", 7),
    "CL": ("CL", 2),
    "CS": ("CS", 2),
}


def _kode_pelanggan_num(k, prefix):
    """Angka urut dari kode pelanggan untuk prefix tertentu, atau None.

    Khusus prefix "C": SEMUA kode C<angka> dihitung (termasuk deret lama
    Firebird C2611001/C26112001 yang 7 digit), karena pelanggan baru jenis
    C memang diminta Lanjut deret lama itu. Kode CUST/CL/CS/C.AGENT tidak
    ikut (suffix-nya bukan angka murni untuk pola C).
    """
    k = str(k or "").upper()
    if prefix == "C":
        m = re.fullmatch(r"C([0-9]+)", k)
        return int(m.group(1)) if m else None
    if prefix == "C.AGENT":
        m = re.fullmatch(r"C\.AGENT([0-9]+)", k)
        return int(m.group(1)) if m else None
    if not k.startswith(prefix):
        return None
    suf = k[len(prefix):]
    return int(suf) if suf.isdigit() else None


def _generate_kode_pelanggan(db, jenis="CUST"):
    """Generate kode otomatis berikutnya untuk satu jenis/prefix.

      - CUST###   -> dari MAX angka CUST yang ada (saat ini 316 -> CUST317)
      - C#######  -> LANJUT deret lama: MAX angka dari semua C<angka>
                     (tertinggi sekarang C2612001 -> berikutnya C2612002),
                     lebar minimum 7 digit supaya formatnya sama persis.
      - C.AGENT###-> dari kode C.AGENT<angka>
      - CL###/CS###-> dari kode CL<angka> / CS<angka>
    """
    prefix, _start = _JENIS_KODE_PELANGGAN.get((jenis or "CUST").strip().upper(), ("CUST", 4))
    # Ambil semua kode dengan prefix ini, lalu hitung angka terbesar di Python
    # (aman di SQLite & Postgres, tidak tergantung CAST/substr dialect).
    rows = db.fetchall("SELECT kode FROM md_pelanggan WHERE kode LIKE ?", (prefix + "%",))
    best = 0
    for r in rows or []:
        n = _kode_pelanggan_num((r or {}).get("kode"), prefix)
        if n is not None and n > best:
            best = n
    n = best
    while True:
        n += 1
        if prefix == "C":
            kode = f"C{n:07d}"  # deret lama: C2611339, C2612001, C2612002, ...
        else:
            kode = f"{prefix}{n:03d}"
        if not db.fetchone("SELECT kode FROM md_pelanggan WHERE kode=?", (kode,)):
            return kode


def post_pelanggan(db, body):
    nama = str(body.get("nama") or "").strip()
    if not nama:
        return _json({"error": "nama pelanggan wajib diisi"}, 400)
    # Kode otomatis bila dikosongkan (mis. tambah pelanggan baru dari Kasir).
    # Admin bisa pilih jenisnya lewat field "jeniskode":
    #   CUST / C / C.AGENT / CL / CS  (lihat _JENIS_KODE_PELANGGAN)
    # Bila kode diisi manual, jeniskode diabaikan (kode manual menang).
    kode_manual = str(body.get("kode") or "").strip().upper()
    if kode_manual:
        kode = kode_manual
    else:
        jenis = str(body.get("jeniskode") or body.get("jenis_kode") or "CUST").strip().upper()
        kode = _generate_kode_pelanggan(db, jenis)
    existing = db.fetchone("SELECT * FROM md_pelanggan WHERE kode=?", (kode,)) or {}
    cols = ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "telp2", "email", "min_beli", "aktif"]

    def _txt(key):
        return str(body.get(key) or ((existing.get(key) if key in body else (existing.get(key) or "")) or ""))

    vals = (kode, nama, _txt("alamat"), _txt("kota"), _txt("provinsi"),
            _txt("telp1"), _txt("telp2"), _txt("email"),
            float(body["min_beli"]) if body.get("min_beli") not in (None, "") else float(existing.get("min_beli") or 0), 1)
    _upsert_row(db, "md_pelanggan", cols, vals)
    db.execute(*log_stmt(f"Pelanggan {kode}"))
    db.commit()  # PG: execute() tidak commit per query lagi (lihat DB.execute)
    return _json({"ok": True, "kode": kode}, 201)


def do_import(db, body):
    """Import data_live.json (di folder BASE) ke DB aktif."""
    p = os.path.join(BASE, "data_live.json")
    if not os.path.exists(p):
        return _json({"error": "data_live.json belum ada di server. Taruh file hasil ekspor Firebird di folder aplikasi.",
                      "path": p}, 404)
    data = json.load(open(p, encoding="utf-8"))
    mapping = {
        "md_barang": ["kode", "nama", "kodesatuan", "kodekategori", "kodekelompok", "hrg_beli", "hrg_jual",
                      "stok_awal", "stok_masuk", "stok_keluar", "stok_opname", "stok_min", "stok_max",
                      "panjang", "lebar"],
        "md_pelanggan": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "telp2", "email", "min_beli"],
        "md_pemasok": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "email"],
        "md_karyawan": ["kode", "nama", "jabatan"],
    }
    norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())
    counts = {}
    for tbl, cols in mapping.items():
        rows = data.get(tbl) or data.get(tbl.upper()) or []
        if not rows:
            continue
        fields = db.pragma_fields(tbl)
        use = [c for c in cols if c in fields]
        if not use or "kode" not in use:
            continue
        n = 0
        for r in rows:
            rmap = {norm(k): v for k, v in r.items()}
            vals = []
            for col in use:
                v = rmap.get(norm(col), "" if col == "nama" else 0)
                vals.append(v)
            _upsert_row(db, tbl, use, tuple(vals))
            n += 1
        counts[tbl] = n
    db.execute(*log_stmt(f"Import data_live.json {counts}"))
    db.commit()  # PG: execute() tidak commit per query lagi (lihat DB.execute)
    return _json({"ok": True, "imported": counts})


# ---------------- entrypoints ----------------
# Vercel Python runtime saat ini mewajibkan variabel top-level:
#   app        -> objek WSGI callable (paling stabil), atau
#   handler    -> callable(instance) BaseHTTPRequestHandler subclass.
# Implementasi di bawah menyediakan KEDUANYA; logika bisnis tetap handle().
# JANGAN menimpa `handler` dengan fungsi event dict seperti versi lama —
# itu membuat detector Vercel gagal membedakan pola runtime-nya.

class _WSGIApp:
    """Adaptor WSGI tipis: environ -> handle() -> response."""

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET")
        path = environ.get("PATH_INFO") or "/"
        query_string = environ.get("QUERY_STRING", "")
        body = None
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except (TypeError, ValueError):
            length = 0
        if length > 0:
            raw = environ["wsgi.input"].read(length) if environ.get("wsgi.input") else b""
            try:
                body = json.loads(raw.decode("utf-8", "ignore"))
            except Exception:
                body = {}
        status, ctype, data = handle(method, path, query_string, body)
        start_response(
            f"{status} {_reason(status)}",
            [("Content-Type", ctype), ("Content-Length", str(len(data)))],
        )
        return [data]


def _reason(status):
    return {
        200: "OK", 201: "Created", 400: "Bad Request",
        404: "Not Found", 500: "Internal Server Error",
    }.get(status, "OK")


def application(environ, start_response):
    """Entry point kompatibel Vercel bila runtime memanggilnya langsung."""
    return _WSGIApp()(environ, start_response)


from http.server import BaseHTTPRequestHandler


class percetakan_api(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        try:
            length = int(self.headers.get("Content-Length", 0) or 0)
        except (TypeError, ValueError):
            length = 0
        raw = self.rfile.read(length) if length else b""
        body = None
        if raw:
            try:
                body = json.loads(raw.decode("utf-8", "ignore"))
            except Exception:
                body = {}
        status, ctype, data = handle(method, parsed.path, parsed.query, body)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_DELETE(self):
        self._dispatch("DELETE")


# Ekspor yang dideteksi Vercel Python runtime (WAJIB salah satu):
app = _WSGIApp()
handler = percetakan_api
