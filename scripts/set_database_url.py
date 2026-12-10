#!/usr/bin/env python3
"""Pasang DATABASE_URL ke Vercel dari password DB (argumen), tanpa mencetak password/URL."""
import os, sys, subprocess, urllib.parse
pw = sys.argv[1]
ref = "axqexcmrpuqspobienna"
host = "aws-1-ap-northeast-1.pooler.supabase.com"
user = f"postgres.{ref}"
url = f"postgresql://{urllib.parse.quote(user, safe='')}:{urllib.parse.quote(pw, safe='')}@{host}:5432/postgres"
vercel = os.path.expanduser("~/.local/bin/vercel")
r = subprocess.run([vercel, "env", "add", "DATABASE_URL", "--environment", "production,preview,development", "--yes", "--force", "--value", url, "--project", "percetakan-app"], capture_output=True, text=True)
print("exit:", r.returncode)
print((r.stdout+r.stderr).strip().splitlines()[-1][:200] if (r.stdout+r.stderr).strip() else "(no output)")
