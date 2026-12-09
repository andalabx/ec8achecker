# T517 review: cp314 rpds-py hash, section 9 re-proved on 3.14 and 3.12

Branch `t517-cp314-hash`. Two commits, no remote, nothing pushed, nothing deployed.

- `88a1932` deps: pin the cp314 rpds-py wheel hash so 3.14 installs (T517)
- this commit — reports: record the cp314 hash and both smoke runs (T517)

## Problem

`requirements-prod.txt` installs with `--require-hashes --only-binary=:all:`, and rpds-py
2026.9.1 is a compiled extension. Only the cp312 manylinux x86_64 wheel hash was pinned, so a
CPython 3.14 install downloads the cp314 wheel and pip refuses it: exit 1, "THESE PACKAGES DO
NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE", expected `addeda5...`, got `eac2f5d...`.

## Fix

One hash line added to the existing `rpds-py==2026.9.1` stanza, plus two comment corrections
(platform paragraph; typing-extensions now describes 3.12 and 3.14). No version moves.

```
 rpds-py==2026.9.1 \
     --hash=sha256:addeda51556dac7c1a2f14cda62db8b621cd12afba3091d03a96c72932387eab \
+    --hash=sha256:eac2f5dbafd585dfe31f86a23ebf0d3ba480a9d49ebc87947267b5608d4ea0cd
```

The hash was read twice on the same file: `pip download --python-version 3.14 --abi cp314
--platform manylinux_2_17_x86_64` then `sha256sum`, and pip's own "Got" figure in the red run.

## Verification

- `pip install --require-hashes -r requirements-prod.txt` — 3.14.9 exit 0, 3.12.3 exit 0,
  `pip check` clean in both. Installed `.so` tags differ (`cpython-314` vs `cpython-312`), so
  both hashes are exercised.
- `make check-smoke SMOKE_ARGS="--python <venv>/bin/python"` at `88a1932` — 3.14.9 exit 0,
  3.12.3 exit 0, both 200 / Server: ec8achecker / 1122 bytes / sha256 `f23881b5...5363f1`.
- `make check` at `88a1932` — Ran 42 tests, OK.
- `git diff --check` — clean.

Transcripts: `reports/cp314_hash_smoke.txt`. Ticket artifact:
`/home/liskov/work/artifacts/T517/`.

## Not done

No push, no deploy, no host install. `.venv` and the service unit were not touched; the proof
used throwaway venvs at `/home/liskov/work/venvs/t517py314` and `t517py312`.

`scripts/verify_change.py` still hardcodes `author_ok`/`email_ok` for Anda Usman, so it exits 1
on every correctly authored commit — stale decision `liskov-002`, unchanged by this ticket.
