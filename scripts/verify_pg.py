#!/usr/bin/env python3
"""Verifikasi koneksi Postgres Supabase via pooler (tanpa mencetak password)."""
import os, sys, urllib.parse
pw = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SB_PW", "")
if not pw:
    print("ERROR: password tidak diberikan"); sys.exit(1)
ref = "axqexcmrpuqspobienna"
host = "aws-1-ap-northeast-1.pooler.supabase.com"
user = f"postgres.{ref}"
db = "postgres"
url = f"postgresql://{urllib.parse.quote(user, safe='')}:{urllib.parse.quote(pw, safe='')}@{host}:5432/{db}"
# tulis index env lokal (mode 600) untuk dipakai script lain, TANPA mencetak isinya
env_path = os.path.expanduser("~/clone_percetakan/percetakan-app/.env.local")
with open(env_path, "a", encoding="utf-8") as f:
    f.write(f"\nDATABASE_URL={url}\n")
os.chmod(env_path, 0o600)
print("DATABASE_URL written to .env.local (hashed hidden)")

try:
    import psycopg2
except ImportError:
    print("psycopg2 tidak tersedia di python ini — coba python3.11")
    sys.exit(2)

conn = psycopg2.connect(url, connect_timeout=20)
cur = conn.cursor()
cur.execute("SELECT (SELECT count(*) FROM md_barang) AS b, (SELECT count(*) FROM md_pelanggan) AS p, (SELECT count(*) FROM transaksi) AS t")
print("COUNTS barang/pelanggan/transaksi:", cur.fetchone())
cur.execute("SELECT version()")
print("VERSION:", cur.fetchone()[0][:80])
conn.close()
print("PG_OK")
