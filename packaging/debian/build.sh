#!/bin/sh
# Builds dist/puntoieshruk.deb from this repo. Only writes under this
# repo's own dist/ directory (already gitignored) — never touches system
# state. See Story 2.2's Design decisions for why pip install --target is
# used instead of vendoring a venv, and why the system python3 is used for
# both build and runtime.
set -e

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)
STAGING="$REPO_ROOT/dist/deb-staging"
OUTPUT="$REPO_ROOT/dist/puntoieshruk.deb"
PYTHON=/usr/bin/python3

rm -rf "$STAGING"
mkdir -p "$STAGING/opt/puntoieshruk/lib" "$STAGING/usr/bin" "$STAGING/DEBIAN"

cd "$REPO_ROOT"
"$PYTHON" -m pip install --target="$STAGING/opt/puntoieshruk/lib" .

cp "$SCRIPT_DIR/launcher.sh" "$STAGING/usr/bin/puntoieshruk"
chmod 755 "$STAGING/usr/bin/puntoieshruk"

mkdir -p "$STAGING/usr/share/applications"
cp "$SCRIPT_DIR/puntoieshruk.desktop" "$STAGING/usr/share/applications/puntoieshruk.desktop"

mkdir -p "$STAGING/usr/share/icons/hicolor/64x64/apps"
cp "$STAGING/opt/puntoieshruk/lib/puntoieshruk/ui/resources/icon.png" "$STAGING/usr/share/icons/hicolor/64x64/apps/puntoieshruk.png"

VERSION=$("$PYTHON" -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])")
sed "s/@VERSION@/$VERSION/" "$SCRIPT_DIR/control" > "$STAGING/DEBIAN/control"

dpkg-deb --build --root-owner-group "$STAGING" "$OUTPUT"

echo "Built $OUTPUT"
