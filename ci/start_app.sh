#!/usr/bin/env bash
# Linux version of start_app.ps1, for GitHub Actions. Downloads the official Vikunja v2.8.0 build,
# checks its SHA-256 (the value GitHub shows for the release file), and starts it on 127.0.0.1:3456
# with an empty database. --real-limits keeps the default login limit (10 per minute).
set -euo pipefail

VERSION=v2.8.0
ZIP="vikunja-${VERSION}-linux-amd64-full.zip"
SHA256=0b6ba2934bd432eefaa4209b0f96d20b7f7cd7f7be0269dd79071979c4363423
APP=.app-ci
mkdir -p "$APP/data/files"

if [ ! -f "$APP/vikunja" ]; then
  curl -sSL -o "$APP/$ZIP" "https://github.com/go-vikunja/vikunja/releases/download/${VERSION}/${ZIP}"
  echo "${SHA256}  $APP/$ZIP" | sha256sum --check --status || { echo "SHA-256 does not match: stop"; exit 1; }
  unzip -q -o "$APP/$ZIP" "vikunja-${VERSION}-linux-amd64" -d "$APP"
  mv "$APP/vikunja-${VERSION}-linux-amd64" "$APP/vikunja"
  chmod +x "$APP/vikunja"
fi

export VIKUNJA_SERVICE_INTERFACE=127.0.0.1:3456
export VIKUNJA_SERVICE_PUBLICURL=http://127.0.0.1:3456/
export VIKUNJA_SERVICE_ROOTPATH="$PWD/$APP/data"
export VIKUNJA_DATABASE_PATH="$PWD/$APP/data/vikunja.db"
export VIKUNJA_FILES_BASEPATH="$PWD/$APP/data/files"
export VIKUNJA_SERVICE_SECRET="$(openssl rand -hex 32)"
if [ "${1:-}" != "--real-limits" ]; then
  export VIKUNJA_RATELIMIT_NOAUTHLIMIT=10000  # default is 10 per minute, which blocks the test suite
fi

(cd "$APP/data" && nohup ../vikunja > out.log 2> err.log &)
for _ in $(seq 1 60); do
  if curl -sf http://127.0.0.1:3456/api/v1/info > /dev/null; then
    echo "Vikunja $(curl -s http://127.0.0.1:3456/api/v1/info | python3 -c 'import json,sys; print(json.load(sys.stdin)["version"])') is running"
    exit 0
  fi
  sleep 0.5
done
echo "Vikunja did not start:"; cat "$APP/data/err.log" "$APP/data/out.log" | tail -30; exit 1
