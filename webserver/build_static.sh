#!/usr/bin/env bash
# BUILD THE WEBSITE'S STATIC FILES FROM SOURCE.
#
#   1. npm ci        INSTALL THE NODE PACKAGES PINNED IN package-lock.json
#   2. gulp build    COMPILE webserver/staticfiles/src INTO webserver/staticfiles/build
#   3. collectstatic COPY build/ AND THE DJANGO APPS' FILES INTO webserver/static
#
# webserver/static IS GENERATED AND GITIGNORED, SO RUNNING THIS NEVER DIRTIES
# THE GIT WORKING TREE. IT DOES NOT TOUCH GIT.
#
# Usage:
#   webserver/build_static.sh                    from any directory
#   PYTHON=/path/to/python webserver/build_static.sh
#
# NO collectstatic --clear: webserver/static HOLDS SYMLINKS INTO
# /mnt/cephfs/lasair (fits, mma, streams, ...) AND --clear WOULD FOLLOW THEM
# AND DELETE THE LIVE DATA.

set -euo pipefail

PYTHON_VENV="/opt/lasair_venv"
WEBSERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$WEBSERVER_DIR")"
PYTHON="${PYTHON:-$PYTHON_VENV/bin/python3}"

die() {
    echo "build_static: $*" >&2
    exit 1
}

for tool in node npm "$PYTHON"; do
    command -v "$tool" >/dev/null 2>&1 || die "'$tool' not found; install it first (see webserver/staticfiles/README.md)"
done

echo "build_static: installing node packages (npm ci)"
cd "$WEBSERVER_DIR/staticfiles"
# --ignore-scripts: NO PACKAGE INSTALL SCRIPT RUNS ON THE SERVER. THE BUILD
# NEEDS NONE OF THEM (THE ONES IN THE LOCK FILE ONLY PRINT BANNERS).
npm ci --ignore-scripts --no-audit --no-fund

echo "build_static: compiling assets (gulp build)"
npx --no-install gulp build

echo "build_static: adding default.jpg"
mkdir -p "$WEBSERVER_DIR/static/img/"
cp "$WEBSERVER_DIR/staticfiles/img/default.jpg" "$WEBSERVER_DIR/static/img/default.jpg"

echo "build_static: collecting static files (collectstatic)"
cd "$WEBSERVER_DIR"
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$REPO_DIR/common"
"$PYTHON" manage.py collectstatic --noinput --settings lasair.settings

echo "build_static: done"
