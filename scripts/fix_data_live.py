#!/usr/bin/env python3
"""Perbaiki data_live.json sebelum import: kodekategori/kodekelompok teks (bukan angka 0)
agar tidak bentrok dengan kolom text di Postgres. Idempoten."""
import json, sys
p = sys.argv[1] if len(sys.argv)>1 else 'data_live.json'
d = json.load(open(p,encoding='utf-8'))
for tbl in ('md_barang',):
    for r in d.get(tbl) or []:
        for c in ('kodekategori','kodekelompok'):
            v=r.get(c)
            if v in (0,'0',None): r[c]=''
            else: r[c]=str(v)
json.dump(d, open(p,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('fixed', p)
