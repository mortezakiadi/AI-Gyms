#!/bin/sh
set -eu

HARBORRL_REVISION="419aea89011c0c2275a8ab0fc91004fd86efa3bd"
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
CHECKOUT="$ROOT/.external/HarborRL"
OUTPUT=${1:-"$ROOT/artifacts/harborrl-hello"}

if [ ! -d "$CHECKOUT/.git" ]; then
  mkdir -p "$ROOT/.external"
  git clone https://github.com/datamllab/HarborRL.git "$CHECKOUT"
fi

git -C "$CHECKOUT" fetch origin "$HARBORRL_REVISION"
git -C "$CHECKOUT" checkout --detach "$HARBORRL_REVISION"

cd "$CHECKOUT"
uv venv
uv pip install -e '.[dev]'
uv run --no-sync harborrl hello --out-dir "$OUTPUT"
