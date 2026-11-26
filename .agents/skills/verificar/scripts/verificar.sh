#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../../.."
echo "== testes";  python -m unittest discover -s tests -v
echo "== segredos"; python scripts/check_secrets.py
echo "== demo";     python -m agent demo >/dev/null
echo "OK: tudo verde"
