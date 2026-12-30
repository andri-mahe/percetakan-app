-- Percetakan — tambah kolom tglbayar (basis kas: omzet ikut tanggal pembayaran)
-- Kolom baru: tglbayar = tanggal transaksi dinyatakan lunas/dibayar.
-- Urutan penting:
--   1) ADD COLUMN (tanpa NOT NULL dulu) supaya tabel tidak dikunci panjang.
--   2) Backfill SEMUA baris NULL:
--      - SELESAI  -> tgltrans (fallback tanggal order untuk data lama)
--      - selainnya (BELUM) -> '' (belum punya tanggal bayar)
--   3) Baru SET NOT NULL + DEFAULT ''.
alter table transaksi add column if not exists tglbayar text;

update transaksi
set tglbayar = case
  when status = 'SELESAI' then coalesce(tglbayar, tgltrans)
  else coalesce(tglbayar, '')
end
where coalesce(tglbayar, '') = '';

alter table transaksi alter column tglbayar set not null;
alter table transaksi alter column tglbayar set default '';
