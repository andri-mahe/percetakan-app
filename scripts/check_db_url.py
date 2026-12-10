#!/usr/bin/env python3
"""Cek Database URL Supabase tanpa membocorkan password: coba login via CLI pooler.
Kita tidak punya password DB user (project dibuat via dashboard).
Jalur yang benar: pakai service_role key lewat REST, atau minta user ambil
DATABASE_URL dari Dashboard (Project Settings > Database).
Script ini hanya memeriksa format pooler-url dari link CLI dan melaporkan
apakah password tersedia di environment.
"""
import os, json
ref = open(os.path.expanduser('~/clone_percetakan/percetakan-app/supabase/.temp/project-ref')).read().strip()
pooler = open(os.path.expanduser('~/clone_percetakan/percetakan-app/supabase/.temp/pooler-url')).read().strip()
print('ref:', ref)
print('pooler (tanpa password):', pooler)
print('DATABASE_URL env set:', bool(os.environ.get('DATABASE_URL')))
print('SUPABASE_URL env set:', bool(os.environ.get('SUPABASE_URL')))
print('SERVICE_ROLE env set:', bool(os.environ.get('SUPABASE_SERVICE_ROLE_KEY')))
