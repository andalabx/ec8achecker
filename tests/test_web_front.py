"""`web/front.py`: a wrong-token body is refused before it is read, and a right one passes.

The claims, one test each:

  - a wrong token on `POST /extract` is answered 401 from the request headers, while zero
    body bytes have been sent, with the app's own status, headers and body;
  - the body a client sends afterwards is drained rather than reset, so the 401 is not
    lost when the client keeps writing;
  - the right token is forwarded and the answer is the origin's answer, unchanged;
  - routes the gate does not gate (`GET /health`, `GET /extract`) reach the origin and
    keep the origin's answer;
  - the gate refuses to start without a token, like the app does.

The origin in these tests is `web.wsgi:application` under `wsgiref`, which answers one
request at a time; the gate is `front.Gate` on an ephemeral port in a thread. That is the
same app object and the same gate, so the check is about the gate's behaviour, and the
waitress body buffering the gate exists to avoid is measured by `scripts/probe_t600.py`
against the deployed server shape, not here.
"""

import http.client
import io
import os
import socket
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from wsgiref.simple_server import WSGIRequestHandler
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TOKEN = "t600-test-token"
# The app is built at import from `EC8A_EXTRACT_TOKEN`; another test module may have set
# the variable first, and the gate must compare against the token the app actually holds,
# not against the one this file would have chosen.
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)
TOKEN = os.environ["EC8A_EXTRACT_TOKEN"]

from web import front, wsgi  # noqa: E402

BOUNDARY = "----T600boundary"
IMAGE = (ROOT / "fixtures" / "sample_sheet_stub.png").read_bytes()
DECLARED = 618_496  # over waitress's 512 KiB inbuf_overflow


class _QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):  # noqa: D401 - keep the test output readable
        pass


def body_of(payload):
    head = (
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="image"; filename="t600.png"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode()


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def wait_accepting(port, deadline=10.0):
    start = time.time()
    while time.time() - start < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.02)
    raise RuntimeError(f"nothing accepted on {port}")


def serve(send, linger_timeout=1.0):
    """Run the app on wsigref and the gate in front of it, for one `send(gate_port)`."""
    origin = make_server("127.0.0.1", 0, wsgi.application, handler_class=_QuietHandler)
    origin_thread = threading.Thread(target=origin.serve_forever, daemon=True)
    origin_thread.start()
    gate_port = free_port()
    gate = front.Gate(("127.0.0.1", gate_port), ("127.0.0.1", origin.server_port),
                      TOKEN, linger_timeout=linger_timeout)
    gate_thread = threading.Thread(target=gate.serve_forever, daemon=True)
    gate_thread.start()
    try:
        wait_accepting(gate_port)
        return send(gate_port, origin.server_port)
    finally:
        gate.shutdown()
        gate_thread.join(timeout=5)
        origin.shutdown()
        origin.server_close()
        origin_thread.join(timeout=5)


def read_head(sock, deadline=3.0):
    sock.settimeout(deadline)
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


class GateUnitTest(unittest.TestCase):
    def test_parse_head_rejects_a_request_line_that_is_not_three_parts(self):
        with self.assertRaises(front.BadHead):
            front.parse_head(b"POST /extract\r\n\r\n")
        method, path, headers = front.parse_head(
            b"POST /extract?x=1 HTTP/1.1\r\nAuthorization: Bearer t\r\n\r\n")
        self.assertEqual((method, path), ("POST", "/extract"))
        self.assertEqual(headers, [("authorization", "Bearer t")])

    def test_forwarded_head_drops_hop_by_hop_and_states_close(self):
        head = (b"POST /extract HTTP/1.1\r\nHost: h\r\nConnection: keep-alive\r\n"
                b"Content-Length: 3\r\n\r\n")
        out = front.forwarded_head(head)
        self.assertIn(b"Content-Length: 3", out)
        self.assertIn(b"Connection: close", out)
        self.assertNotIn(b"keep-alive", out)
        self.assertNotIn(b"Connection: close\r\nConnection", out)

    def test_gate_answer_gates_only_post_extract_with_the_wrong_token(self):
        headers = [("authorization", "Bearer nope")]
        self.assertIsNotNone(front.gate_answer("POST", "/extract", headers, TOKEN))
        self.assertIsNone(front.gate_answer("GET", "/extract", headers, TOKEN))
        self.assertIsNone(front.gate_answer("POST", "/health", headers, TOKEN))
        right = [("authorization", f"Bearer {TOKEN}")]
        self.assertIsNone(front.gate_answer("POST", "/extract", right, TOKEN))
        twice = [("authorization", f"Bearer {TOKEN}"),
                 ("authorization", f"Bearer {TOKEN}")]
        self.assertIsNotNone(front.gate_answer("POST", "/extract", twice, TOKEN))

    def test_gate_refuses_to_start_without_a_token(self):
        with mock.patch.dict(os.environ, {"EC8A_EXTRACT_TOKEN": ""}):
            self.assertEqual(front.main(["--listen", "127.0.0.1:0"]), 2)


class GateOverTheWireTest(unittest.TestCase):
    def test_wrong_token_is_refused_before_the_body_is_sent(self):
        def send(gate_port, _origin_port):
            sock = socket.create_connection(("127.0.0.1", gate_port), timeout=10)
            try:
                start = time.time()
                sock.sendall(
                    ("POST /extract HTTP/1.1\r\n"
                     f"Host: 127.0.0.1:{gate_port}\r\n"
                     "Authorization: Bearer t600-wrong\r\n"
                     f"Content-Type: multipart/form-data; boundary={BOUNDARY}\r\n"
                     f"Content-Length: {DECLARED}\r\n\r\n").encode())
                head = read_head(sock)
                elapsed = time.time() - start
                # The body follows the answer, and the connection still closes cleanly
                # instead of resetting while the client is writing.
                sock.sendall(b"Z" * DECLARED)
                sock.shutdown(socket.SHUT_WR)
                sock.settimeout(5)
                while sock.recv(65536):
                    pass
                return head, elapsed
            finally:
                sock.close()

        head, elapsed = serve(send)
        lines = head.decode("latin-1").split("\r\n")
        self.assertEqual(lines[0], "HTTP/1.1 401 Unauthorized")
        self.assertLess(elapsed, 2.0)
        self.assertIn('WWW-Authenticate: Bearer realm="/extract"', lines)
        self.assertIn("Connection: close", lines)
        self.assertTrue(head.endswith(
            b'{"error": "unauthorized", "message": "a bearer token is required"}'))

    def test_right_token_is_forwarded_and_the_answer_is_unchanged(self):
        body = body_of(IMAGE)

        def post(port, authorization):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            try:
                conn.putrequest("POST", "/extract")
                conn.putheader("Authorization", f"Bearer {authorization}")
                conn.putheader("Content-Type", f"multipart/form-data; boundary={BOUNDARY}")
                conn.putheader("Content-Length", str(len(body)))
                conn.endheaders()
                conn.send(body)
                response = conn.getresponse()
                return response.status, response.getheader("Content-Type"), response.read()
            finally:
                conn.close()

        through_gate = serve(lambda gate_port, origin_port: (
            post(gate_port, TOKEN), post(origin_port, TOKEN)))

        self.assertEqual(through_gate[0][0], 200)
        self.assertEqual(through_gate[0][0], through_gate[1][0])
        self.assertEqual(through_gate[0][1], through_gate[1][1])
        self.assertEqual(through_gate[0][2], through_gate[1][2])

    def test_ungated_routes_keep_the_origin_answer(self):
        def get(port, path):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                conn.request("GET", path)
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()

        g_health, d_health, g_extract, d_extract = serve(lambda gate_port, origin_port: (
            get(gate_port, "/health"), get(origin_port, "/health"),
            get(gate_port, "/extract"), get(origin_port, "/extract")))

        self.assertEqual(g_health, d_health)
        self.assertEqual(g_extract, d_extract)
        self.assertEqual(g_health[0], 200)
        self.assertEqual(g_extract[0], 405)


if __name__ == "__main__":
    unittest.main()
