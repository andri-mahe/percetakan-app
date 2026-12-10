# Percetakan — POS Web (GitHub → Supabase → Vercel)

Clone web dari aplikasi percetakan lama (VB6 + Firebird).  
Alur deploy sesuai kesepakatan: **kode disimpan di GitHub dulu, setelah OK baru deploy ke Vercel. Database di Supabase.**

## Struktur

```
api/index.py          Backend Python (Vercel Serverless Function) — endpoint POS
public/index.html     Frontend single-page (Dashboard, Kasir, Barang, Pelanggan, Laporan, Import)
supabase/migrations/  Skema Postgres (jalankan di Supabase SQL Editor)
scripts/import_to_supabase.py  Import data_live.json ke Supabase
data_live.json        Katalog live (72 barang, 320 pelanggan) — TIDAK di-commit (lihat .gitignore)
vercel.json           Rewrite /api/* dan /cetak/* ke api/index.py
```

## Database: Supabase (Postgres)

1. Buat project gratis di https://supabase.com (pakai akun Anda).
2. SQL Editor → tempel isi `supabase/migrations/20261210000001_percetakan_schema.sql` → Run.
3. Ambil dari Project Settings:
   - `DATABASE_URL` (mode pooler, port 6543)
   - `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` (API)

Env di Vercel: **Settings → Environment Variables** — isi `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`.

> Backend memakai `DATABASE_URL` (Postgres). Key anon sengaja tidak dipakai untuk data aplikasi; RLS aktif, akses lewat service_role.

## Deploy (setelah kode OK di GitHub)

1. Push repo ini ke GitHub (akun Anda).
2. Di https://vercel.com → Add New → Project → import repo GitHub Anda.
3. Tambahkan 3 Environment Variables di atas.
4. Deploy. Buka URL Vercel → halaman POS.

Import katalog live ke Supabase (sekali jalan dari laptop/server):

```bash
pip install psycopg2-binary
DATABASE_URL="postgresql://..." python3 scripts/import_to_supabase.py data_live.json
```

Atau setelah Vercel online: menu **Import Data Live** di aplikasi (file `data_live.json` sudah ikut ter-bundle di function).

## Jalan lokal (tanpa Vercel/Supabase)

```bash
python3 run_local.py          # http://127.0.0.1:8010 (SQLite lokal otomatis)
curl -X POST http://127.0.0.1:8010/api/import -H "Content-Type: application/json" -d '{}'
```

Bila `DATABASE_URL` di-set, server lokal juga langsung bicara ke Supabase.

## Endpoint

| Method | Path | Keterangan |
|---|---|---|
| GET | `/` | Halaman POS |
| GET | `/api/health` | Status + jenis DB aktif |
| GET | `/api/dashboard` | KPI + transaksi terakhir |
| GET/POST | `/api/barang`, `/api/pelanggan` | Master data |
| GET/POST | `/api/transaksi` | Transaksi penjualan |
| GET | `/api/laporan` | Omzet per hari + barang terlaris |
| POST | `/api/import` | Import `data_live.json` |
| GET | `/cetak/<notrans>` | Faktur siap print |

## Catatan jujur

- Harga/stok numerik katalog live masih 0 (nilai biner Firebird tidak ter-ekstrak dari strings). Lengkapi lewat aplikasi setelah data masuk.
- Jangan commit `.env`, `DATABASE_URL`, atau `data_live.json` ke repo publik.
