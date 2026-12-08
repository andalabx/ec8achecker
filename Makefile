# NaijaOCR - one entry point for the test suite.
#
# `make check` runs the five contract test files that pin the record schema, the reader
# entry point, the header-only pixel budget, the HTTP route and the 422 error-key contract,
# under the standard library runner only (no pytest dependency), and exits non-zero if any
# test fails.

PYTHON ?= python3

TEST_FILES = \
	tests/test_record_schema.py \
	tests/test_reader_extract.py \
	tests/test_image_budget.py \
	tests/test_web_http.py \
	tests/test_web_error_keys.py

.PHONY: check
check:
	$(PYTHON) -m unittest $(TEST_FILES)
