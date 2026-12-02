#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -m)" == arm64 ]] || { echo "Serve un Mac Apple Silicon."; exit 1; }
xcrun --find swiftc >/dev/null
build_python="${PHOTOMIND_BUILD_PYTHON:-python3.13}"
"$build_python" -c 'import sys; assert sys.version_info[:2]==(3,13),"Serve Python 3.13 per la build"'
mkdir -p .build-cache
if [[ ! -x .build-cache/env/bin/python ]]; then "$build_python" -m venv .build-cache/env; fi
.build-cache/env/bin/python -m pip install --disable-pip-version-check --cache-dir .build-cache/pip -r ../requirements.lock
.build-cache/env/bin/python build.py --environment .build-cache/env
.build-cache/env/bin/python tests/audit.py "PhotoMind Studio.app"
