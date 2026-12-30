-- Percetakan — skema Supabase (Postgres)
-- Konversi dari skema SQLite Percetakan Web lokal.
-- Jalankan di Supabase SQL Editor, atau via: supabase db push

create extension if not exists pgcrypto;

create table if not exists md_satuan (
  kode text primary key,
  nama text
);

create table if not exists md_kategori (
  kode text primary key,
  nama text,
  aktif integer not null default 1
);

create table if not exists md_kelompok (
  kode text primary key,
  nama text,
  aktif integer not null default 1
);

create table if not exists md_barang (
  kode text primary key,
  nama text,
  kodesatuan text,
  kodekategori text,
  kodekelompok text,
  hrg_beli double precision not null default 0,
  hrg_jual double precision not null default 0,
  stok_awal double precision not null default 0,
  stok_masuk double precision not null default 0,
  stok_keluar double precision not null default 0,
  stok_opname double precision not null default 0,
  stok_min double precision not null default 0,
  stok_max double precision not null default 0,
  panjang double precision not null default 0,
  lebar double precision not null default 0,
  aktif integer not null default 1,
  stok_asal text not null default '',
  jns_stok text not null default ''
);

create table if not exists md_pelanggan (
  kode text primary key,
  nama text,
  alamat text,
  kota text,
  provinsi text,
  telp1 text not null default '',
  telp2 text not null default '',
  email text not null default '',
  min_beli double precision not null default 0,
  aktif integer not null default 1
);

create table if not exists md_pemasok (
  kode text primary key,
  nama text,
  alamat text,
  kota text,
  provinsi text,
  telp1 text not null default '',
  email text not null default '',
  aktif integer not null default 1
);

create table if not exists md_karyawan (
  kode text primary key,
  nama text,
  jabatan text not null default '',
  aktif integer not null default 1
);

create table if not exists md_user (
  id text primary key,
  namauser text,
  pswd text,
  aktiflogin integer not null default 1,
  izinhrg integer not null default 0,
  updatehrg integer not null default 0
);

create table if not exists md_jenis_nontunai (
  kode text primary key,
  nama text
);

create table if not exists transaksi (
  notrans text primary key,
  tgltrans text,
  jns text not null default 'JUAL',
  kodepelanggan text,
  kodekaryawan text,
  kodesales text not null default '',
  catatan text not null default '',
  jasadesain double precision not null default 0,
  biayalain double precision not null default 0,
  diskon double precision not null default 0,
  total double precision not null default 0,
  bayar double precision not null default 0,
  uangmuka double precision not null default 0,
  kembalian double precision not null default 0,
  status text not null default 'SELESAI',
  tglorder text not null default '',
  tglestimasi text not null default '',
  sumber text not null default '',
  tglbayar text not null default ''
);
-- DB yang sudah terbuat sebelum kolom ini ada (CREATE IF NOT EXISTS tidak
-- menambah kolom ke tabel lama) — pastikan uangmuka selalu ada.
alter table transaksi add column if not exists uangmuka double precision not null default 0;
-- sumber: 'KASIR' utk transaksi dari aplikasi (stok dikoreksi saat dihapus),
-- '' utk data lama/impor (stok berupa snapshot, tidak dikoreksi).
alter table transaksi add column if not exists sumber text not null default '';

create table if not exists transaksi_detil (
  id bigint generated always as identity primary key,
  notrans text not null references transaksi(notrans) on delete cascade,
  kodebarang text,
  namapesanan text not null default '',
  satuanjual text,
  jmljual double precision not null default 0,
  panjang double precision not null default 0,
  lebar double precision not null default 0,
  hrg_beli double precision not null default 0,
  hrg_jual double precision not null default 0,
  hrg_terjual double precision not null default 0,
  subtotal double precision not null default 0
);

create table if not exists tr_kartu_piutang (
  nopiutang text primary key,
  kodepelanggan text,
  tgl text,
  total double precision not null default 0,
  sisa double precision not null default 0,
  status text not null default 'BELUM LUNAS'
);

create table if not exists keuangan (
  id bigint generated always as identity primary key,
  tgl text,
  nokas text not null default '',
  idkas text not null default '',
  keterangan text,
  jenis text,
  jumlah double precision not null default 0
);

create table if not exists app_log (
  id bigint generated always as identity primary key,
  tgl text,
  jam text,
  keterangan text,
  user_id text not null default ''
);

create index if not exists idx_transaksi_tgltrans on transaksi(tgltrans);
create index if not exists idx_transaksi_kodepelanggan on transaksi(kodepelanggan);
create index if not exists idx_transaksi_detil_notrans on transaksi_detil(notrans);
create index if not exists idx_md_barang_nama on md_barang(nama);
create index if not exists idx_md_pelanggan_nama on md_pelanggan(nama);
create index if not exists idx_tr_kartu_piutang_status on tr_kartu_piutang(status);

-- RLS: aktifkan, akses hanya lewat service_role (backend Vercel).
-- Backend tidak memakai anon key untuk tulis data aplikasi.
alter table md_satuan enable row level security;
alter table md_kategori enable row level security;
alter table md_kelompok enable row level security;
alter table md_barang enable row level security;
alter table md_pelanggan enable row level security;
alter table md_pemasok enable row level security;
alter table md_karyawan enable row level security;
alter table md_user enable row level security;
alter table md_jenis_nontunai enable row level security;
alter table transaksi enable row level security;
alter table transaksi_detil enable row level security;
alter table tr_kartu_piutang enable row level security;
alter table keuangan enable row level security;
alter table app_log enable row level security;
