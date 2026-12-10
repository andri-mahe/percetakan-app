#!/usr/bin/env python3
"""Server lokal untuk pengembangan (tanpa Vercel).

  python3 api/index.py          -> http://127.0.0.1:8010
  PORT=8020 python3 api/index.py

Di Vercel, file ini dijalankan otomatis sebagai Serverless Function;
di lokal kita bungkus dengan http.server biasa.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "api"))
from index import percetakan_api  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8010"))
    print(f"Percetakan (lokal) -> http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), percetakan_api).serve_forever()
