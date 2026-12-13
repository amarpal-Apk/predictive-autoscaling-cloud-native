#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
ln -s "$(command -v bash)" "$sandbox/bash"
ln -s "$(command -v dirname)" "$sandbox/dirname"
if PATH="$sandbox" scripts/setup.sh >"$sandbox/missing" 2>&1; then exit 1; fi
grep -F 'Install kubectl' "$sandbox/missing"
if scripts/cleanup.sh >"$sandbox/confirm" 2>&1; then exit 1; fi
grep -F 'Confirm explicitly' "$sandbox/confirm"
if scripts/demo.sh predictive >"$sandbox/receipt" 2>&1; then exit 1; fi
grep -F 'Pass a receipt' "$sandbox/receipt"
