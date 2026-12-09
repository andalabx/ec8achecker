"""The production entry point: one module-level WSGI callable named `application`.

A WSGI server is given a module and an attribute, and gunicorn's default attribute name is
`application`: `gunicorn web.wsgi:application`, `waitress --listen=... web.wsgi:application`.
So this module is that name and nothing else. It imports `make_app` from `web/service.py`
and binds the app the call returns. It builds no server, reads no host, port or worker
count, and starts nothing at import, because those belong to the command that starts a
worker and not to the module the worker imports.

The app is built once per worker process, at import, so every request a worker serves goes
to the same route object. `make_app` has one keyword-only argument, `extractor`, which is
the reader's own seam: the tests that inject a record that fails the contract pass it, and
production does not. Nothing here reads that seam from the environment, so the extractor a
worker runs is `reader.extract`'s default.

`python -m web.wsgi [host] [port]` serves the same `application` object under
`wsgiref.simple_server`, on `127.0.0.1:8000` by default. That is the fallback
`scripts/serve_prod.sh` takes when neither gunicorn nor waitress can be imported on the
host, and it is enough to answer a real request against this entry point. wsgiref is one
process and one request at a time; it is not what this module exists for and a deployment
should not use it.
"""

from __future__ import annotations

import os
import sys

from web.service import ROUTE, make_app

# The name gunicorn looks for when it is given no callable. Don't rename it.
application = make_app()


def main(argv=None):
    """Serve `application` with wsgiref: the fallback, not the deployment.

    `argv[0]` and `argv[1]`, when given, are the host and port; otherwise `HOST` and
    `PORT` from the environment, then loopback and 8000. This exists so the entry point
    can be exercised on a host with no production server installed, and so that the
    script that starts it does not grow a second copy of the app.
    """
    from wsgiref.simple_server import make_server

    args = list(sys.argv[1:] if argv is None else argv)
    host = args[0] if len(args) > 0 else os.environ.get("HOST", "127.0.0.1")
    port = int(args[1] if len(args) > 1 else os.environ.get("PORT", "8000"))

    with make_server(host, port, application) as server:
        print(f"wsgiref {host}:{server.server_port} POST {ROUTE}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
