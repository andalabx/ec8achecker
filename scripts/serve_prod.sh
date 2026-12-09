#!/usr/bin/env bash
# Serve POST /extract from web/wsgi.py on loopback: one process, no supervisor, no TLS, no
# proxy, no reload. This starts the production entry point so a real request can be made
# against it; it is not a deployment.
#
# The server is picked in order: gunicorn, waitress, wsgiref. The first two are the
# production WSGI servers this tree would be deployed behind, and the app they load is
# `web.wsgi:application`. Neither was importable on the build host when this script landed
# (see evidence/T432_WSGI_ENTRY.md for the two import failures), so the fallback serves the
# same `application` object from the same module with `python -m web.wsgi`, which is
# wsgiref.simple_server. Whatever ran is printed as the first line on stderr and again as
# the command line, so no measurement taken against this route has to guess which server
# answered.
#
# Usage: scripts/serve_prod.sh [host] [port]        defaults 127.0.0.1 8000
#        PYTHON=python3.12 scripts/serve_prod.sh
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$HERE"

PYTHON=${PYTHON:-python3.12}
HOST=${1:-${HOST:-127.0.0.1}}
PORT=${2:-${PORT:-8000}}

# The app refuses to build without this, so say which variable is missing here rather than
# letting the failed import answer with a traceback.
: "${EC8A_EXTRACT_TOKEN:?serve_prod: set EC8A_EXTRACT_TOKEN to the token POST /extract requires}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "serve_prod: no interpreter named $PYTHON on PATH" >&2
    exit 2
fi

export HOST PORT

if "$PYTHON" -c 'import gunicorn' >/dev/null 2>&1; then
    echo "server: gunicorn" >&2
    echo "command: $PYTHON -m gunicorn --bind $HOST:$PORT --access-logfile - web.wsgi:application" >&2
    exec "$PYTHON" -m gunicorn --bind "$HOST:$PORT" --access-logfile - web.wsgi:application
elif "$PYTHON" -c 'import waitress' >/dev/null 2>&1; then
    echo "server: waitress" >&2
    echo "command: $PYTHON -m waitress --listen=$HOST:$PORT web.wsgi:application" >&2
    exec "$PYTHON" -m waitress --listen="$HOST:$PORT" web.wsgi:application
else
    echo "server: wsgiref (gunicorn and waitress are not importable under $PYTHON)" >&2
    echo "command: HOST=$HOST PORT=$PORT $PYTHON -m web.wsgi" >&2
    exec "$PYTHON" -m web.wsgi
fi
