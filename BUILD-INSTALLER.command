#!/bin/sh
# macOS convenience wrapper: double-click this file in Finder.
exec "$(dirname "$0")/scripts/build-installer.sh" "$@"
