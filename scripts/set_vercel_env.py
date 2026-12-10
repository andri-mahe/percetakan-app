#!/usr/bin/env python3
"""Set env Vercel dari /tmp/sb_keys.json tanpa mencetak secret ke terminal."""
import json, subprocess, os, sys
keys = json.load(open('/tmp/sb_keys.json'))
byid = {k['id']: k['api_key'] for k in keys['keys']}
ref = 'axqexcmrpuqspobienna'
vals = {
    'SUPABASE_URL': f'https://{ref}.supabase.co',
    'SUPABASE_SERVICE_ROLE_KEY': byid.get('service_role',''),
    'SUPABASE_ANON_KEY': byid.get('anon',''),
}
envbin = os.path.expanduser('~/.local/bin/vercel')
for name, value in vals.items():
    if not value:
        print(name, 'MISSING')
        continue
    cmd = [envbin, 'env', 'add', name, '--environment', 'production,preview,development', '--yes', '--value', value, '--project', 'percetakan-app']
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(name, 'exit', r.returncode, (out[-1][:160] if out else ''))
