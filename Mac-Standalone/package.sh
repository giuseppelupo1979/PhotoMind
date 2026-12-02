#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bundle="PhotoMind Studio.app"
release="PhotoMind-Studio-0.4.0-arm64.dmg"
[[ -d "$bundle" ]] || { echo "Esegui prima build.sh"; exit 1; }
stage="$(mktemp -d "$PWD/.build-dmg-XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/image"
ditto "$bundle" "$stage/image/$bundle"
ln -s /Applications "$stage/image/Applicazioni"
hdiutil create -fs HFS+ -volname "PhotoMind Studio" -srcfolder "$stage/image" -format UDZO "$stage/disco.dmg"
hdiutil verify "$stage/disco.dmg"
mv "$stage/disco.dmg" "$release"
