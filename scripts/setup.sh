#!/bin/bash
# Reproducible local installation. Never installs/downloads AI weights before volume validation.
set -euo pipefail
cd "$(dirname "$0")/.."
PHOTOMIND_VOLUME=""
PHOTOMIND_DOWNLOAD=0
PHOTOMIND_BUILD_APP=1
PHOTOMIND_TESTS=1
PHOTOMIND_VOICE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --volume) PHOTOMIND_VOLUME="$2"; shift 2 ;;
    --download-model) PHOTOMIND_DOWNLOAD=1; shift ;;
    --with-voice) PHOTOMIND_VOICE=1; shift ;;
    --no-app) PHOTOMIND_BUILD_APP=0; shift ;;
    --skip-tests) PHOTOMIND_TESTS=0; shift ;;
    --help) printf '%s\n' 'Uso: bash scripts/setup.sh --volume "/Volumes/NOME REALE" [--download-model] [--with-voice] [--no-app] [--skip-tests]'; exit 0 ;;
    *) printf 'Opzione sconosciuta: %s\n' "$1" >&2; exit 1 ;;
  esac
done
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { printf '%s\n' 'Richiesto macOS su Apple Silicon, esecuzione nativa arm64.' >&2; exit 1; }
if [[ -z "$PHOTOMIND_VOLUME" && ! -f config.local.json ]]; then
  printf '%s\n' 'Indica --volume con il punto di montaggio effettivo del disco esterno. Nessun percorso predefinito.' >&2
  exit 1
fi
PHOTOMIND_PY=""
for candidate in /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13; do
  if [[ -x "$candidate" ]]; then PHOTOMIND_PY="$candidate"; break; fi
done
if [[ -z "$PHOTOMIND_PY" ]] && command -v python3.13 >/dev/null 2>&1; then PHOTOMIND_PY="$(command -v python3.13)"; fi
if [[ -z "$PHOTOMIND_PY" ]]; then
  if command -v brew >/dev/null 2>&1; then
    printf '%s\n' 'Installazione di Python 3.13 tramite Homebrew…'
    brew install python@3.13
    PHOTOMIND_PY="$(brew --prefix python@3.13)/bin/python3.13"
  else
    printf '%s\n' 'Installa prima Homebrew (https://brew.sh) oppure Python 3.13 arm64 da python.org, poi riesegui questo script.' >&2
    exit 1
  fi
fi
"$PHOTOMIND_PY" -c 'import sys,platform; assert sys.version_info[:2]==(3,13) and platform.machine()=="arm64", "Richiesto Python 3.13 arm64"'
# This stdlib-only preflight occurs before creating the virtual environment or invoking pip.
if [[ -f config.local.json ]]; then
  "$PHOTOMIND_PY" - "$PHOTOMIND_VOLUME" <<'PY'
import sys
from pathlib import Path
from photomind.storage import Storage, disk_info
s=Storage()
if sys.argv[1] and disk_info(Path(sys.argv[1]).resolve())['VolumeUUID'] != s.uuid:
    raise SystemExit('Il disco fornito non coincide con la configurazione esistente.')
s.activate()
print('Storage verificato:',s.root)
PY
else
  "$PHOTOMIND_PY" -m photomind configure --volume "$PHOTOMIND_VOLUME"
fi
PHOTOMIND_ROOT="$("$PHOTOMIND_PY" -c 'from photomind.storage import Storage; print(Storage().root)')"
export TMPDIR="$PHOTOMIND_ROOT/tmp" TMP="$PHOTOMIND_ROOT/tmp" TEMP="$PHOTOMIND_ROOT/tmp"
export PIP_CACHE_DIR="$PHOTOMIND_ROOT/cache/pip"
export HF_HOME="$PHOTOMIND_ROOT/cache/huggingface" HF_HUB_CACHE="$PHOTOMIND_ROOT/cache/huggingface/hub"
export HF_XET_CACHE="$PHOTOMIND_ROOT/cache/huggingface/xet" TORCH_HOME="$PHOTOMIND_ROOT/cache/torch"
export XDG_CACHE_HOME="$PHOTOMIND_ROOT/cache/xdg" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1
if [[ "$PHOTOMIND_VOICE" == 1 ]] && ! command -v ffmpeg >/dev/null 2>&1; then
  command -v brew >/dev/null 2>&1 || { printf '%s\n' 'Per le note vocali installa Homebrew e ripeti --with-voice.' >&2; exit 1; }
  brew install ffmpeg
fi
if [[ ! -x .venv/bin/python ]]; then "$PHOTOMIND_PY" -m venv .venv; fi
.venv/bin/python -c 'import sys,platform; assert sys.version_info[:2]==(3,13) and platform.machine()=="arm64"'
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python -m pip check
.venv/bin/python -m photomind doctor
if [[ "$PHOTOMIND_DOWNLOAD" == 1 ]]; then
  .venv/bin/python -m photomind download
  .venv/bin/python -m photomind verify-model
fi
if [[ "$PHOTOMIND_TESTS" == 1 ]]; then .venv/bin/python -m pytest -q; fi
if [[ "$PHOTOMIND_BUILD_APP" == 1 ]]; then .venv/bin/python scripts/build_macos_app.py; fi
printf '%s\n' 'Installazione completata. Apri PhotoMind AI.app; il modello si scarica solo con --download-model o photomind download.'
