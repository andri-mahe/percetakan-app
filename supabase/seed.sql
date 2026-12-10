-- Seed minimal agar aplikasi Percetakan tidak kosong saat pertama dibuka.
-- Data katalog live (72 barang, 320 pelanggan) di-import terpisah, tidak lewat seed ini.
insert into md_satuan(kode,nama) values
  ('PCS','Pieces'),('MTR','Meter'),('LBR','Lembar'),('RIM','Rim'),('BOX','Box'),('SET','Set')
on conflict (kode) do nothing;

insert into md_kategori(kode,nama) values
  ('C001','Bahan Cetak'),('C002','Jasa'),('C003','Sparepart')
on conflict (kode) do nothing;

insert into md_kelompok(kode,nama) values
  ('K001','Bahan'),('K002','Hasil Produksi')
on conflict (kode) do nothing;

insert into md_karyawan(kode,nama,jabatan) values
  ('K001','Kasir Percetakan','Kasir')
on conflict (kode) do nothing;
