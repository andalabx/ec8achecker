# NaijaOCR - one entry point for the test suite.
#
# `make check` runs the seven contract test files that pin the record schema, the reader
# entry point, the header-only pixel budget, the HTTP route, the 422 error-key contract,
# the three T377 hostile fixtures against that budget and the production WSGI entry point,
# under the standard library runner only (no pytest dependency), and exits non-zero if any
# test fails.

PYTHON ?= python3

TEST_FILES = \
	tests/test_record_schema.py \
	tests/test_reader_extract.py \
	tests/test_image_budget.py \
	tests/test_hostile_fixtures.py \
	tests/test_web_http.py \
	tests/test_web_error_keys.py \
	tests/test_wsgi_entry.py

.PHONY: check
check:
	$(PYTHON) -m unittest $(TEST_FILES)

# `make check-matrix` runs the suite under both interpreters, because the pixel budget's
# result once depended on the Pillow release. The script prints each interpreter and
# Pillow version and exits non-zero if either run is red; see scripts/check_pillow_matrix.sh.
.PHONY: check-matrix
check-matrix:
	scripts/check_pillow_matrix.sh
