# Convenience targets mirroring parsers/pascal/Makefile.  Nothing is
# compiled: `test` runs the suite in place, `compare` runs the differential
# verification against the Pascal reference (which it builds itself).

# Plain '=' on purpose: '?=' would let an inherited PYTHON environment
# variable (often a Python 2) hijack the suite; a command-line
# `make PYTHON=...` still overrides.
PYTHON = python3

.PHONY: test compare clean

test:
	$(PYTHON) -m unittest discover -s tests -t .

compare:
	tools/compare-with-pascal.sh

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete
