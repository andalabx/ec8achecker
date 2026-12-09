"""One test per key of the documented 422 body: `error`, `field`, `path`, `message`.

`api_contract.md` (T358) documents the record-contract failure as a body with exactly four
keys, and one captured response for the two ways `field` is derived. Each test below drives
one distinct broken record through a real socket to the route, so the 4xx it asserts is the
one the route emitted, and it pins that key's value to the literal the contract prints:

* `error`   - fixed string `record_failed_contract`, the code for this branch.
* `field`   - `sheet_id`. The missing key has no location inside the record, so `path` is
              empty and the name comes from the schema's `required` list (the T350 case).
* `path`    - `["fields", "accredited_voters", "value"]`, a depth-3 location, so the test
              does not pass on a single-segment path.
* `message` - the schema's own text, verbatim, for a pattern violation.

Every test also checks that the record it posted is refused by an independent validator, so
a 422 from some other branch of the route cannot satisfy the assertion.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import copy
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from jsonschema import Draft202012Validator
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from web.service import make_app  # noqa: E402

SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
IMAGE_PATH = ROOT / "fixtures" / "sample_sheet_stub.png"
BOUNDARY = "----T363boundary"

# `make_app` refuses to build without a token, and every request below is a POST, so the
# gate is set here and carried on the request. The gate has its own tests in test_web_http.
TOKEN = "t588-test-token"
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)

CONTRACT_KEYS = {"error", "field", "path", "message"}


class ContractErrorKeyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = Draft202012Validator(
            json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        )
        cls.sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        cls.image = IMAGE_PATH.read_bytes()

    def post_broken(self, mutate):
        """Post a fixture record broken by `mutate`; return (status, body, record)."""
        record = copy.deepcopy(self.sample)
        mutate(record)
        # Independent of the route: this record really does break the contract, so the
        # 4xx below is the schema speaking and not another branch.
        self.assertNotEqual([], list(self.validator.iter_errors(record)))

        def extractor(image_path):
            return copy.deepcopy(record)

        body_bytes = (
            f"--{BOUNDARY}\r\n"
            f'Content-Disposition: form-data; name="image"; filename="sheet.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + self.image + f"\r\n--{BOUNDARY}--\r\n".encode("utf-8")

        server = make_server("127.0.0.1", 0, make_app(extractor=extractor))
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/extract",
                data=body_bytes,
                headers={
                    "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
                    "Authorization": f"Bearer {TOKEN}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read()), record
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read()), record
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)

    def assert_contract_body(self, status, body):
        self.assertEqual(422, status)
        # No record is returned on failure: the body is the four documented keys only.
        self.assertEqual(CONTRACT_KEYS, set(body))

    def test_error_key_is_the_fixed_code(self):
        def mutate(record):
            record["status"] = "PROBABLY_FINE"

        status, body, _ = self.post_broken(mutate)

        self.assert_contract_body(status, body)
        self.assertIn("error", body)
        self.assertEqual("record_failed_contract", body["error"])

    def test_field_key_names_the_missing_required_property(self):
        def mutate(record):
            del record["sheet_id"]

        status, body, _ = self.post_broken(mutate)

        self.assert_contract_body(status, body)
        self.assertIn("field", body)
        self.assertEqual("sheet_id", body["field"])
        # The name cannot be recovered from the path for this case, which is why T350
        # added the key at all.
        self.assertEqual([], body["path"])

    def test_path_key_locates_a_nested_violation(self):
        def mutate(record):
            record["fields"]["accredited_voters"]["value"] = -1

        status, body, _ = self.post_broken(mutate)

        self.assert_contract_body(status, body)
        self.assertIn("path", body)
        self.assertEqual(["fields", "accredited_voters", "value"], body["path"])
        self.assertEqual("value", body["field"])

    def test_message_key_passes_the_schema_message_through(self):
        def mutate(record):
            record["rows"][0]["party"] = "apc"

        status, body, _ = self.post_broken(mutate)

        self.assert_contract_body(status, body)
        self.assertIn("message", body)
        self.assertEqual(
            "'apc' does not match '^[A-Z][A-Z0-9-]{1,11}$'", body["message"]
        )


if __name__ == "__main__":
    unittest.main()
