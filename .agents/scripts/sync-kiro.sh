#!/usr/bin/env bash
# Copies the master skills (.agents/skills) into .kiro/skills so Kiro can discover them.
# Run from anywhere:  bash .agents/scripts/sync-kiro.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="$ROOT/.agents/skills"
DST="$ROOT/.kiro/skills"
[ -d "$SRC" ] || { echo "No skills folder at $SRC" >&2; exit 1; }
mkdir -p "$DST"
count=0
for dir in "$SRC"/*/; do
  name="$(basename "$dir")"
  rm -rf "$DST/$name"
  cp -R "$dir" "$DST/$name"
  count=$((count + 1))
done
echo "Synced $count skills: .agents/skills -> .kiro/skills"
