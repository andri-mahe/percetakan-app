#!/usr/bin/env python3
"""Import data_live.json ke Supabase Postgres (sekali jalan, dari mesin lokal).

Pakai:  DATABASE_URL=postgresql://... python3 scripts/import_to_supabase.py [path data_live.json]
Path default: ../Percetakan_Web/data_live.json bila ada, selain itu ./data_live.json.
"""
import json
import os
import re
import sys

DB_URL = os.environ.get("DATABASE_URL", "").strip()
if not DB_URL:
    print("ERROR: DATABASE_URL belum di-set. Ambil dari Supabase > Project Settings > Database.")
    sys.exit(1)

path = sys.argv[1] if len(sys.argv) > 1 else None
if not path:
    for cand in ["data_live.json",
                 os.path.expanduser("~/clone_percetakan/Percetakan_Web/data_live.json"),
                 os.path.expanduser("~/clone_percetakan/data_live.json")]:
        if os.path.exists(cand):
            path = cand
            break
if not path or not os.path.exists(path):
    print("ERROR: data_live.json tidak ditemukan. Beri path sebagai argumen.")
    sys.exit(1)

print(f"Import dari: {path}")
data = json.load(open(path, encoding="utf-8"))

import psycopg2  # noqa: E402
import psycopg2.extras  # noqa: E402

conn = psycopg2.connect(DB_URL)
cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

mapping = {
    "md_barang": ["kode", "nama", "kodesatuan", "kodekategori", "kodekelompok", "hrg_beli", "hrg_jual",
                  "stok_awal", "stok_masuk", "stok_keluar", "stok_opname", "stok_min", "stok_max",
                  "panjang", "lebar"],
    "md_pelanggan": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "telp2", "email", "min_beli"],
    "md_pemasok": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "email"],
    "md_karyawan": ["kode", "nama", "jabatan"],
}
norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())

for tbl, cols in mapping.items():
    rows = data.get(tbl) or data.get(tbl.upper()) or []
    if not rows:
        continue
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name=%s ORDER BY ordinal_position", (tbl,))
    fields = [r["column_name"] for r in cur.fetchall()]
    use = [c for c in cols if c in fields]
    if "kode" not in use:
        print(f"skip {tbl}: kolom tidak cocok {use}")
        continue
    ph = ",".join("%s" for _ in use)
    collist = ",".join(use)
    updates = ",".join(f"{c}=EXCLUDED.{c}" for c in use if c != "kode")
    sql = (f"INSERT INTO {tbl}({collist}) VALUES({ph}) ON CONFLICT (kode) DO UPDATE SET {updates}"
           if updates else f"INSERT INTO {tbl}({collist}) VALUES({ph}) ON CONFLICT (kode) DO NOTHING")
    n = 0
    for r in rows:
        rmap = {norm(k): v for k, v in r.items()}
        vals = [rmap.get(norm(c), "" if c == "nama" else 0) for c in use]
        cur.execute(sql, vals)
        n += 1
    conn.commit()
    print(f"{tbl}: {n} baris")

conn.close()
print("SELESAI")
