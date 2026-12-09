"""Command line entry points for the provenance layer.

    python3 -m naijaocr_prov ingest IMAGE --log LOG [--sheet-id ID]
    python3 -m naijaocr_prov verify LOG [--expect-head INDEX:HASH]
    python3 -m naijaocr_prov bundle LOG IMAGE OUT.pdf [--sheet-id ID]
    python3 -m naijaocr_prov match LOG IMAGE [--sheet-id ID]
"""

from __future__ import annotations

import argparse
import json
import sys

from .bundle import build_bundle, verify_bundle_pdf
from .provenance import FirstSeenLog, match, sha256_bytes


def _log(args) -> FirstSeenLog:
    return FirstSeenLog(args.log)


def cmd_ingest(args) -> int:
    log = _log(args)
    with open(args.image, "rb") as fh:
        data = fh.read()
    record, first_seen = log.append(data, filename=args.image.rsplit("/", 1)[-1],
                                    sheet_id=args.sheet_id)
    print(json.dumps({"first_seen": first_seen, "record": record.body(), "entry_hash": record.entry_hash},
                     indent=2, sort_keys=True))
    return 0


def cmd_verify(args) -> int:
    log = _log(args)
    expected = None
    if args.expect_head:
        index, digest = args.expect_head.split(":", 1)
        expected = (int(index), digest)
    report = log.verify(expected)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def cmd_bundle(args) -> int:
    log = _log(args)
    digest = sha256_bytes(open(args.image, "rb").read())
    record = log.find(digest)
    if record is None:
        print(json.dumps({"error": "image is not in the log; ingest it first", "sha256": digest}), file=sys.stderr)
        return 2
    build_bundle(args.out, args.image, record, log, sheet_id=args.sheet_id)
    print(json.dumps(verify_bundle_pdf(args.out), indent=2))
    return 0


def cmd_match(args) -> int:
    log = _log(args)
    result = match(log, open(args.image, "rb").read(), sheet_id=args.sheet_id)
    result.pop("record", None)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="naijaocr_prov")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest")
    p.add_argument("image")
    p.add_argument("--log", required=True)
    p.add_argument("--sheet-id")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("verify")
    p.add_argument("log")
    p.add_argument("--expect-head")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("bundle")
    p.add_argument("log")
    p.add_argument("image")
    p.add_argument("out")
    p.add_argument("--sheet-id")
    p.set_defaults(func=cmd_bundle)

    p = sub.add_parser("match")
    p.add_argument("log")
    p.add_argument("image")
    p.add_argument("--sheet-id")
    p.set_defaults(func=cmd_match)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
