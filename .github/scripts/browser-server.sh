#!/usr/bin/env bash
set -euo pipefail

if [[ "${DMGSS_PREBUILT_FIXTURES:-0}" == 1 ]]; then
  # CI generates the complete suite once. A stale or partial download must fail
  # before any browser tests can use it; never fall back to another revision.
  expected_commit="$(git rev-parse HEAD)"
  if [[ ! -s dist/fixture-source.txt ]] ||
     [[ "$(cat dist/fixture-source.txt)" != "$expected_commit" ]] ||
     ! git diff --quiet || ! git diff --cached --quiet; then
    echo 'Prebuilt fixtures do not match the clean checkout. Regenerate them.' >&2
    exit 1
  fi
  test -s dist/index.html
else
  python3 tools/build.py --fixtures
fi

exec python3 -m gunicorn --chdir tools --bind 127.0.0.1:8080 --workers 2 \
  --no-control-socket --timeout 180 --access-logfile - server:application
