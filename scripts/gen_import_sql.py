#!/usr/bin/env python3
"""Generate SQL import dari data_live.json (aman, ter-parameterisasi via literal escaped).

Cara pakai (pilih salah satu):
  A) Supabase CLI (disarankan, tanpa password DB):
       python3 scripts/gen_import_sql.py data_live.json /tmp/import_percetakan.sql
       supabase db query --remote --yes -f /tmp/import_percetakan.sql --workdir ~/clone_percetakan/percetakan-app
  B) psycopg2 langsung (butuh DATABASE_URL):
       DATABASE_URL=... python3 scripts/import_to_supabase.py data_live.json
"""
import json
import os
import re
import sys

src = sys.argv[1] if len(sys.argv) > 1 else "data_live.json"
dst = sys.argv[2] if len(sys.argv) > 2 else "/tmp/import_percetakan.sql"

data = json.load(open(src, encoding="utf-8"))

def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    s = str(v).replace("'", "''")
    return f"'{s}'"

tables = {
    "md_barang": ["kode", "nama", "kodesatuan", "kodekategori", "kodekelompok",
                  "hrg_beli", "hrg_jual", "stok_awal", "stok_masuk", "stok_keluar",
                  "stok_opname", "stok_min", "stok_max", "panjang", "lebar"],
    "md_pelanggan": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "telp2", "email", "min_beli"],
    "md_pemasok": ["kode", "nama", "alamat", "kota", "provinsi", "telp1", "email"],
    "md_karyawan": ["kode", "nama", "jabatan"],
}
norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())

out = ["-- Import katalog live Percetakan (hasil gen_import_sql.py)\n"]
for tbl, cols in tables.items():
    rows = data.get(tbl) or []
    if not rows:
        continue
    collist = ",".join(cols)
    updates = ",".join(f"{c}=EXCLUDED.{c}" for c in cols if c != "kode")
    out.append(f"-- {tbl}: {len(rows)} baris")
    for r in rows:
        rmap = {norm(k): v for k, v in (r or {}).items()}
        vals = [rmap.get(norm(c), "" if c == "nama" else 0) for c in cols]
        out.append(
            f"INSERT INTO {tbl}({collist}) VALUES({','.join(lit(v) for v in vals)}) "
            f"ON CONFLICT (kode) DO UPDATE SET {updates};"
        )
    out.append("\n")

open(dst, "w", encoding="utf-8").write("\n".join(out))
print(f"Wrote {dst}: {sum(len(data.get(t) or []) for t in tables)} rows")
