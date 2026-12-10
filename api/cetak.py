import os as _os, sys as _sys, re as _re, json as _json
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from index import _WSGIApp  # noqa: E402

class _CetakApp(_WSGIApp):
    def __call__(self, environ, start_response):
        environ = dict(environ)
        from urllib.parse import parse_qs as _pq, unquote as _uq
        _id = ""
        _qs = environ.get("QUERY_STRING") or ""
        if not _qs:
            for _k in ("REQUEST_URI", "HTTP_X_ORIGINAL_URL", "HTTP_X_VERCEL_ORIGINAL_URL"):
                _u = environ.get(_k) or ""
                if "?" in _u:
                    _qs = _u.split("?", 1)[1]
                    break
        if _qs:
            _id = (_pq(_qs).get("id", [""])[0] or "")
        if not _id:
            _src = environ.get("REQUEST_URI") or environ.get("HTTP_X_ORIGINAL_URL") or environ.get("PATH_INFO") or ""
            _m = _re.search(r"/cetak/([^/?#]+)", _src)
            _id = _uq(_m.group(1)) if _m else ""
        if _id:
            environ["PATH_INFO"] = "/cetak/" + _id
        return super().__call__(environ, start_response)

app = _CetakApp()
