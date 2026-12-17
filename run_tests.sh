#!/bin/sh
# Run the test suite with the src layout on the import path.
set -eu
cd "$(dirname "$0")"
PYTHONPATH=src exec python3 -m unittest discover -s tests -v
