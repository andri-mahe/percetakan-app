import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from index import _WSGIApp, handle as _handle  # noqa: E402

_PATH = "/api/pelanggan"

class _App(_WSGIApp):
    def __call__(self, environ, start_response):
        environ = dict(environ)
        environ["PATH_INFO"] = _PATH
        # query string dari environ Vercel mungkin kosong; baca dari REQUEST_URI bila ada
        if not environ.get("QUERY_STRING"):
            _u = environ.get("REQUEST_URI") or environ.get("HTTP_X_ORIGINAL_URL") or ""
            if "?" in _u:
                environ["QUERY_STRING"] = _u.split("?", 1)[1]
        return super().__call__(environ, start_response)

app = _App()
