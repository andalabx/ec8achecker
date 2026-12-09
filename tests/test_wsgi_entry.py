"""One test: `web/wsgi.py` imports cleanly and exposes the route under `application`.

The claim is one claim, so it is one test. The import runs in a fresh interpreter
(`sys.executable -c "import web.wsgi"`), because an in-process import can pass on a module
another test already loaded; the subprocess also proves the module imports with nothing but
its own imports, and `jsonschema` is the tree's only runtime dependency. The second half
runs the imported `application` as WSGI against a `GET /extract` environ and requires the
route's own 405, so what the module exposes is the app `web/service.py` builds rather than
a placeholder that returns 200 or raises: a WSGI app called with the two arguments and a
`start_response` is what gunicorn and waitress do, and this test does the same thing.
`GET` is used instead of `POST` because it exercises the route and reads no body, so the
test needs no fixture and asserts nothing about the reader.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# `web/wsgi.py` builds its app at import, and the app refuses to build without a token, so
# the interpreter this test imports the module in needs one. A test value, not a secret.
TOKEN = "t588-test-token"
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)

PROBE = "import web.wsgi; print(callable(web.wsgi.application))"


class WsgiEntryPointTest(unittest.TestCase):
    def test_imports_cleanly_and_exposes_the_route(self):
        # Fresh interpreter: the import has to stand on its own.
        probe = subprocess.run(
            [sys.executable, "-c", PROBE],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={**os.environ, "EC8A_EXTRACT_TOKEN": TOKEN},
        )
        self.assertEqual(probe.returncode, 0, probe.stderr)
        self.assertEqual(probe.stdout.strip(), "True", probe.stderr)

        from web import wsgi

        self.assertTrue(callable(wsgi.application))

        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/extract",
            "SERVER_NAME": "127.0.0.1",
            "SERVER_PORT": "8000",
            "SERVER_PROTOCOL": "HTTP/1.1",
            "wsgi.version": (1, 0),
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(b""),
            "wsgi.errors": io.StringIO(),
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
        }
        seen = {}

        def start_response(status, headers, exc_info=None):
            seen["status"] = status
            seen["headers"] = headers

        body = b"".join(wsgi.application(environ, start_response))

        self.assertEqual(seen["status"], "405 Method Not Allowed")
        self.assertIn(("Allow", "POST"), seen["headers"])
        self.assertEqual(json.loads(body)["error"], "method_not_allowed")


if __name__ == "__main__":
    unittest.main()
