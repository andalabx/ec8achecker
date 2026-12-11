"""T617 probe: is the 401 on the public path written by the T600 gate or by waitress on 8140?

Two tests, both a wrong token, both over the public HTTPS host:

  full   request line + headers + a declared Content-Length body of N bytes, sent whole
  head   request line + headers only, declaring 8 MiB and sending none

A gate answers `head` in milliseconds with zero body bytes sent and a 401. Waitress cannot:
it buffers the body before it calls the app, so `head` hangs until the client gives up, and
`full` costs the origin a temp-file spool (write_bytes in /proc/<pid>/io).

Usage: probe_path.py <host> <full|head> [declared_len] [path]
"""
import json
import socket
import ssl
import sys
import time

BOUNDARY = b"----t617"


def multipart(total):
    """A multipart body of exactly `total` bytes, with a valid trailing boundary."""
    head = (
        b"--" + BOUNDARY + b"\r\n"
        b'Content-Disposition: form-data; name="image"; filename="t617.bin"\r\n'
        b"Content-Type: application/octet-stream\r\n\r\n"
    )
    tail = b"\r\n--" + BOUNDARY + b"--\r\n"
    pad = total - len(head) - len(tail)
    assert pad > 0
    return head + (b"\0" * pad) + tail


def connect(host, port=443, plain=False):
    raw = socket.create_connection((host, port), timeout=20)
    if plain:
        return raw
    ctx = ssl.create_default_context()
    return ctx.wrap_socket(raw, server_hostname=host)


def build_head(host, length, port=443, token="Bearer t617-wrong-token", chunked=False):
    host_hdr = host.encode() if port == 443 else f"{host}:{port}".encode()
    body_hdr = (b"Transfer-Encoding: chunked\r\n" if chunked
                else b"Content-Length: " + str(length).encode() + b"\r\n")
    return (
        b"POST /extract HTTP/1.1\r\n"
        b"Host: " + host_hdr + b"\r\n"
        b"Authorization: " + token.encode() + b"\r\n"
        b"Content-Type: multipart/form-data; boundary=" + BOUNDARY + b"\r\n"
        + body_hdr +
        b"Connection: close\r\n\r\n"
    )


def read_all(sock, deadline):
    chunks = []
    while True:
        if time.time() > deadline:
            break
        try:
            block = sock.recv(65536)
        except (socket.timeout, TimeoutError):
            break
        except ssl.SSLError:
            break
        if not block:
            break
        chunks.append(block)
    return b"".join(chunks)


def split(resp):
    head, _, body = resp.partition(b"\r\n\r\n")
    return head.decode("latin-1"), body


def main():
    args = sys.argv[1:]
    plain = "--plain" in args
    if plain:
        args.remove("--plain")
    chunked = "--chunked" in args
    if chunked:
        args.remove("--chunked")
    port = 443
    if "--port" in args:
        index = args.index("--port")
        port = int(args[index + 1])
        del args[index:index + 2]
    host, mode = args[0], args[1]
    length = int(args[2]) if len(args) > 2 else 8 * 1024 * 1024
    wait = float(args[3]) if len(args) > 3 else 10.0

    payload = multipart(length) if mode == "full" else b""
    head = build_head(host, length, port, chunked=chunked)
    started = time.time()
    sock = connect(host, port, plain)
    if chunked:
        # one 1 KiB chunk, then nothing: the body is declared unfinished on purpose
        sock.sendall(head + b"400\r\n" + payload[:1024] + b"\r\n")
    elif payload:
        sock.sendall(head + payload)
    else:
        sock.sendall(head)
    resp = read_all(sock, time.time() + wait)
    elapsed = time.time() - started
    sock.close()

    rhead, body = split(resp)
    print(f"mode={mode} declared_content_length={length} body_bytes_sent={len(payload)}")
    print(f"elapsed={elapsed:.3f}s response_bytes={len(resp)}")
    if not resp:
        print("STATUS none (no response inside the client's wait)")
    else:
        print(rhead)
        print(f"BODY {len(body)} bytes {body[:200].decode('latin-1')!r}")
    print(json.dumps({"mode": mode, "elapsed": round(elapsed, 3),
                      "response_bytes": len(resp), "body_bytes_sent": len(payload)}))


if __name__ == "__main__":
    main()
