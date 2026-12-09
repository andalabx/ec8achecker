"""T621 probe: one POST /extract straight at the gate on 127.0.0.1:18000, loopback.

The request is a multipart body of a fixed size (default 618,496 bytes, the size T596 and T617
used) and the token is whatever `--token` says. It prints the status line, the response bytes and
the elapsed time, so the caller can compare /proc/<pid>/io on the gate and on the origin around
the request.

  --wrong   send `Bearer t621-wrong-token` (the default)
  --right   read EC8A_EXTRACT_TOKEN from the environment and send it

Exit status: 0 when the answer is the 401 in UNAUTHORIZED (wrong token) or any answer at all
(right token), 1 when the socket or the framing failed, 2 when the wrong-token answer is not 401.
"""

import json
import os
import socket
import sys
import time

BOUNDARY = b"----t621"
UNAUTHORIZED_BODY = b'{"error": "unauthorized", "message": "a bearer token is required"}'
WRONG_TOKEN = "t621-wrong-token"


def multipart(total):
    head = (
        b"--" + BOUNDARY + b"\r\n"
        b'Content-Disposition: form-data; name="image"; filename="t621.bin"\r\n'
        b"Content-Type: application/octet-stream\r\n\r\n"
    )
    tail = b"\r\n--" + BOUNDARY + b"--\r\n"
    pad = total - len(head) - len(tail)
    assert pad > 0
    return head + (b"\0" * pad) + tail


def main():
    args = sys.argv[1:]
    port = 18000
    length = 618496
    if "--port" in args:
        index = args.index("--port")
        port = int(args[index + 1])
        del args[index:index + 2]
    if "--length" in args:
        index = args.index("--length")
        length = int(args[index + 1])
        del args[index:index + 2]
    if "--right" in args:
        token = os.environ.get("EC8A_EXTRACT_TOKEN", "")
        if not token:
            sys.exit("--right needs EC8A_EXTRACT_TOKEN in the environment")
        label = "right"
    else:
        token = WRONG_TOKEN
        label = "wrong"

    body = multipart(length)
    head = (
        b"POST /extract HTTP/1.1\r\n"
        b"Host: 127.0.0.1:%d\r\n" % port
        + b"Authorization: Bearer " + token.encode() + b"\r\n"
        b"Content-Type: multipart/form-data; boundary=" + BOUNDARY + b"\r\n"
        b"Content-Length: " + str(length).encode() + b"\r\n"
        b"Connection: close\r\n\r\n"
    )

    started = time.time()
    try:
        sock = socket.create_connection(("127.0.0.1", port), timeout=30)
        sock.sendall(head + body)
        chunks = []
        while True:
            block = sock.recv(65536)
            if not block:
                break
            chunks.append(block)
        sock.close()
    except OSError as exc:
        print(f"token={label} port={port} body_bytes={len(body)} error={exc}")
        sys.exit(1)
    elapsed = time.time() - started
    response = b"".join(chunks)
    rhead, _, rbody = response.partition(b"\r\n\r\n")

    print(f"token={label} port={port} body_bytes={len(body)}")
    print(f"elapsed={elapsed:.3f}s response_bytes={len(response)}")
    print(rhead.decode("latin-1").strip())
    print(f"BODY {len(rbody)} bytes {rbody[:200]!r}")
    print(json.dumps({"token": label, "port": port, "elapsed": round(elapsed, 3),
                      "body_bytes": len(body), "response_bytes": len(response)}))

    if label == "wrong":
        status = rhead.split(b"\r\n", 1)[0]
        if b" 401 " not in status + b" ":
            sys.exit(2)
        if rbody.strip() != UNAUTHORIZED_BODY:
            print("note: 401 body differs from web.service's answer")
            sys.exit(2)


if __name__ == "__main__":
    main()
