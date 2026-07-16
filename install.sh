#!/bin/sh
# Install this package to the universal Agent Skills location.
set -eu
NAME="pdf-size-compressor-skill"
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DEST="${HOME}/.agents/skills/${NAME}"
mkdir -p "${HOME}/.agents/skills"
rm -rf "$DEST"
cp -R "$ROOT" "$DEST"
printf 'Installed %s at %s\n' "$NAME" "$DEST"
