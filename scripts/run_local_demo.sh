#!/bin/bash
# Small helper to run the minimal demo main in a virtualenv
set -e
if [ -f ".venv/bin/activate" ]; then
  source .venv/bin/activate
fi
python -m src.main
