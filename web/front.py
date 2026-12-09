"""A header-time gate that stands in front of the waitress origin.

Why this exists: `web/service.py` checks the bearer token before it reads a body byte, and
that is the right place for the check to live, but it is not the first thing that happens
to a request. Under waitress a request body is read off the socket and, once it passes
`inbuf_overflow` (512 KiB by default), spooled to a temp file before the WSGI app is
called. So a wrong-token POST of 600 KiB has already cost a temp file and a disk write by
the time the app answers 401. `probe_t596.py` measured that: 618,496 bytes written per
rejected request, and the 401 only after the body was on the wire.

This process answers that request from the headers. It reads the request line and header
block and nothing else; if the method and path are `/extract` and the token is missing or
wrong, it writes the app's own 401 and closes, without reading a body byte. A request that
carries the right token is forwarded unchanged, body and all, to the origin, which then
answers exactly as it did before.

The token is `EC8A_EXTRACT_TOKEN`, the variable the app reads, and the comparison is
`web/auth.bearer_ok`, the function the app calls. One token, one comparison, so the gate
cannot admit a request the app would refuse.

One request per client connection
---------------------------------
A forwarded request carries `Connection: close`, so the origin answers one request per
connection and closes it. That is what keeps the gate honest: if it handed back a
keep-alive connection, the second request on that connection would reach the origin
without passing the gate. The cost is that clients do not reuse connections through the
gate; the answer (status, headers, body) is relayed byte for byte.

Refusing without reading
------------------------
A 401 is written, the write side is shut, and then the incoming bytes are read and thrown
away for at most `--linger-timeout` seconds and `--linger-max-bytes` bytes. That drain is
not politeness: closing a socket with unread data in its receive queue makes the kernel
send RST, and a client that is still sending its body can lose the 401 that way. Nothing
read during the drain is written anywhere.

Usage:
  python -m web.front --listen 127.0.0.1:18000 --upstream 127.0.0.1:8000
  (EC8A_EXTRACT_TOKEN set, as for the origin)
"""

from __future__ import annotations

import argparse
import json
import signal
import socket
import sys
import threading
import time

from web import auth

ROUTE = "/extract"

# The app's own refusal, byte for byte: `web/service.py` answers an unauthorized request
# with `json.dumps({"error": "unauthorized", "message": "a bearer token is required"},
# sort_keys=True)` and the same three headers. A client that cannot tell the gate's 401
# from the app's 401 is the point; there is one answer for one fact.
UNAUTHORIZED_BODY = json.dumps(
    {"error": "unauthorized", "message": "a bearer token is required"}, sort_keys=True
).encode("utf-8")

# Hop-by-hop headers are the connection's, not the request's. Replacing `Connection` is the
# only rewrite this gate does; everything else in the head is forwarded as it arrived.
HOP_BY_HOP = (b"connection", b"proxy-connection", b"keep-alive")

READ_CHUNK_BYTES = 64 * 1024


class HeadTooLarge(Exception):
    """The header block passed the byte cap before its blank line."""

    def __init__(self, received):
        super().__init__(f"header block over {received} bytes")
        self.received = received


class HeadEOF(Exception):
    """The connection ended inside the header block."""


class BadHead(Exception):
    """The bytes are not a request line plus header fields."""


def _split_hostport(value, default_host="127.0.0.1"):
    host, _, port = value.rpartition(":")
    if not host:
        return default_host, int(port)
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    return host, int(port)


def read_head(conn, limit):
    """Read one request's head and whatever body bytes arrived with it.

    Returns `(head, rest)` where `head` ends with the blank line and `rest` is any bytes
    of the body that came in the same recv. Nothing past the blank line is awaited here:
    that is the whole point, because the caller decides whether those bytes are worth
    reading at all.
    """
    buf = bytearray()
    while True:
        index = buf.find(b"\r\n\r\n")
        if index != -1:
            end = index + 4
            return bytes(buf[:end]), bytes(buf[end:])
        if len(buf) >= limit:
            raise HeadTooLarge(len(buf))
        chunk = conn.recv(min(READ_CHUNK_BYTES, limit - len(buf)))
        if not chunk:
            raise HeadEOF()
        buf.extend(chunk)


def parse_head(head):
    """Return `(method, path, headers)`; raise `BadHead` if the bytes do not frame.

    `headers` is a list of `(lowercase name, value)` in the order they arrived, because a
    caller has to be able to see that a header arrived twice.
    """
    text = head.decode("latin-1")
    lines = text.split("\r\n")
    parts = lines[0].split(" ")
    if len(parts) != 3 or not parts[2].startswith("HTTP/"):
        raise BadHead(lines[0])
    method, target, _version = parts
    headers = []
    for line in lines[1:]:
        if not line:
            continue
        name, sep, value = line.partition(":")
        if not sep or not name.strip():
            raise BadHead(line)
        headers.append((name.strip().lower(), value.strip()))
    return method, target.split("?", 1)[0], headers


def _header_values(headers, name):
    return [value for key, value in headers if key == name]


def gate_answer(method, path, headers, token):
    """The bytes to answer with when the request must not reach the origin, else None.

    Only `POST /extract` is gated, and only the exact method and path string the app
    compares against, so the gate cannot refuse a request the app would have answered and
    cannot pass one the app would have refused. Two `Authorization` headers are not one
    credential and are treated as a wrong one.
    """
    if method != "POST" or path != ROUTE:
        return None
    values = _header_values(headers, "authorization")
    presented = values[0] if len(values) == 1 else None
    if auth.bearer_ok(presented, token):
        return None
    return unauthorized_response()


def unauthorized_response():
    head = (
        "HTTP/1.1 401 Unauthorized\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(UNAUTHORIZED_BODY)}\r\n"
        f'WWW-Authenticate: {auth.AUTH_SCHEME} realm="{ROUTE}"\r\n'
        "Connection: close\r\n"
        "\r\n"
    ).encode("latin-1")
    return head + UNAUTHORIZED_BODY


def bad_request_response(status, reason, message):
    body = json.dumps({"error": message}, sort_keys=True).encode("utf-8")
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).encode("latin-1")
    return head + body


def forwarded_head(head):
    """`head` with hop-by-hop headers dropped and `Connection: close` stated."""
    lines = head.split(b"\r\n")
    kept = [lines[0]]
    for line in lines[1:]:
        if not line:
            continue
        name = line.split(b":", 1)[0].strip().lower()
        if name in HOP_BY_HOP:
            continue
        kept.append(line)
    kept.append(b"Connection: close")
    return b"\r\n".join(kept) + b"\r\n\r\n"


def pump(src, dst):
    """Copy `src` to `dst` until one end closes, then half-close `dst`."""
    try:
        while True:
            data = src.recv(READ_CHUNK_BYTES)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def linger_drain(conn, timeout, max_bytes):
    """Read and discard the rest of a refused request's body, then close.

    Bounded in both directions so a client that keeps sending cannot hold the connection
    or the thread open. The bytes go nowhere.
    """
    try:
        conn.shutdown(socket.SHUT_WR)
    except OSError:
        pass
    deadline = time.monotonic() + timeout
    drained = 0
    try:
        while drained < max_bytes:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            conn.settimeout(min(0.5, left))
            try:
                chunk = conn.recv(min(READ_CHUNK_BYTES, max_bytes - drained))
            except socket.timeout:
                # A client that pauses mid-body is still a client mid-body. The deadline,
                # not the pause, is what ends the drain.
                continue
            except OSError:
                break
            if not chunk:
                break
            drained += len(chunk)
    finally:
        try:
            conn.close()
        except OSError:
            pass
    return drained


class Gate:
    def __init__(self, listen, upstream, token, max_header_bytes=64 * 1024,
                 linger_timeout=5.0, linger_max_bytes=8 * 1024 * 1024,
                 connect_timeout=10.0, idle_timeout=60.0, max_connections=64, backlog=64):
        self.listen = listen
        self.upstream = upstream
        self.token = token
        self.max_header_bytes = max_header_bytes
        self.linger_timeout = linger_timeout
        self.linger_max_bytes = linger_max_bytes
        self.connect_timeout = connect_timeout
        self.idle_timeout = idle_timeout
        self.backlog = backlog
        self._slots = threading.Semaphore(max_connections)
        self._stopping = threading.Event()
        self._listener = None

    def serve_forever(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(self.listen)
        listener.listen(self.backlog)
        # A timeout on accept is how `shutdown()` reaches a loop that is waiting for a
        # connection: closing a listener another thread is blocked in accept() on does not
        # wake it on Linux.
        listener.settimeout(0.5)
        self._listener = listener
        # Signals can only be installed from the main thread; a caller that runs the gate
        # in a thread (the tests) stops it with `shutdown()` instead.
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, self._on_signal)
        print(f"gate {self.listen[0]}:{self.listen[1]} -> "
              f"{self.upstream[0]}:{self.upstream[1]} POST {ROUTE}", flush=True)
        while not self._stopping.is_set():
            self._slots.acquire()
            try:
                conn, _peer = listener.accept()
            except socket.timeout:
                self._slots.release()
                continue
            except OSError:
                self._slots.release()
                if self._stopping.is_set():
                    break
                raise
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()
        try:
            listener.close()
        except OSError:
            pass

    def shutdown(self):
        """Stop accepting and let `serve_forever` return."""
        self._stopping.set()

    def _on_signal(self, _signum, _frame):
        self.shutdown()

    def _serve(self, conn):
        try:
            self.handle(conn)
        finally:
            self._slots.release()
            try:
                conn.close()
            except OSError:
                pass

    def handle(self, conn):
        conn.settimeout(self.idle_timeout)
        try:
            head, rest = read_head(conn, self.max_header_bytes)
        except HeadTooLarge:
            conn.sendall(bad_request_response(
                431, "Request Header Fields Too Large", "header block too large"))
            linger_drain(conn, self.linger_timeout, self.linger_max_bytes)
            return
        except HeadEOF:
            return
        try:
            method, path, headers = parse_head(head)
        except BadHead:
            conn.sendall(bad_request_response(400, "Bad Request", "malformed request"))
            linger_drain(conn, self.linger_timeout, self.linger_max_bytes)
            return

        answer = gate_answer(method, path, headers, self.token)
        if answer is not None:
            conn.sendall(answer)
            linger_drain(conn, self.linger_timeout, self.linger_max_bytes)
            return

        try:
            upstream = socket.create_connection(self.upstream, timeout=self.connect_timeout)
        except OSError:
            conn.sendall(bad_request_response(502, "Bad Gateway", "upstream unavailable"))
            linger_drain(conn, self.linger_timeout, self.linger_max_bytes)
            return

        try:
            upstream.settimeout(self.idle_timeout)
            upstream.sendall(forwarded_head(head))
            if rest:
                upstream.sendall(rest)
            # The origin answers and closes (it was told `Connection: close`); the response
            # is relayed by this thread, the request body by a second one.
            body_pump = threading.Thread(target=pump, args=(conn, upstream), daemon=True)
            body_pump.start()
            pump(upstream, conn)
            body_pump.join(timeout=self.linger_timeout)
        except OSError:
            pass
        finally:
            try:
                upstream.close()
            except OSError:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m web.front",
        description="Refuse a wrong-token POST /extract from the headers, before the "
                    "body reaches waitress's temp file, and forward the rest.")
    parser.add_argument("--listen", default="127.0.0.1:18000",
                        help="host:port to accept on (default 127.0.0.1:18000)")
    parser.add_argument("--upstream", default="127.0.0.1:8000",
                        help="host:port of the waitress origin (default 127.0.0.1:8000)")
    parser.add_argument("--max-header-bytes", type=int, default=64 * 1024,
                        help="refuse a header block past this many bytes (default 65536)")
    parser.add_argument("--linger-timeout", type=float, default=5.0,
                        help="seconds to drain a refused body before closing (default 5)")
    parser.add_argument("--linger-max-bytes", type=int, default=8 * 1024 * 1024,
                        help="bytes of a refused body to drain at most (default 8 MiB)")
    parser.add_argument("--idle-timeout", type=float, default=60.0,
                        help="seconds a forwarded connection may sit idle (default 60)")
    parser.add_argument("--max-connections", type=int, default=64,
                        help="open client connections (default 64)")
    parser.add_argument("--backlog", type=int, default=64,
                        help="listen backlog (default 64)")
    args = parser.parse_args(argv)

    try:
        token = auth.required_token()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2
    gate = Gate(_split_hostport(args.listen), _split_hostport(args.upstream), token,
                max_header_bytes=args.max_header_bytes,
                linger_timeout=args.linger_timeout,
                linger_max_bytes=args.linger_max_bytes,
                idle_timeout=args.idle_timeout,
                max_connections=args.max_connections,
                backlog=args.backlog)
    gate.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
