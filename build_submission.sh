#!/usr/bin/env bash
# Build the Kaggle submission tarball.
#
#   bash build_submission.sh [deckname]     -> submission.tar.gz
#
# The archive has main.py at the TOP LEVEL (Kaggle rejects a nested main.py),
# alongside deck.csv, the shared ptcglib/ package, and the engine cg/.
#
# `deckname` is optional and refers to a file in decks/ (without .csv); it
# defaults to the deck.csv already sitting at the repo root (ogerpon).
set -euo pipefail
cd "$(dirname "$0")"

DECK="${1:-}"

[[ -f main.py ]] || { echo "ERROR: main.py not found"; exit 1; }
[[ -f cg/api.py ]] || { echo "ERROR: ./cg is not the engine (no cg/api.py)"; exit 1; }

# stage into a clean build dir
OUT="build/submission"
rm -rf "$OUT" && mkdir -p "$OUT"
cp main.py "$OUT/main.py"
cp -r ptcglib "$OUT/ptcglib"
cp -r cg "$OUT/cg"

# pick the deck
if [[ -n "$DECK" ]]; then
  SRC="decks/$DECK.csv"
  [[ -f "$SRC" ]] || { echo "ERROR: deck decks/$DECK.csv not found"; exit 1; }
  cp "$SRC" "$OUT/deck.csv"
else
  cp deck.csv "$OUT/deck.csv"
fi
lines=$(grep -c . "$OUT/deck.csv" || true)
[[ "$lines" == "60" ]] || { echo "ERROR: deck.csv must have 60 lines (has $lines)"; exit 1; }

# archive (main.py at top level)
TARBALL="submission.tar.gz"
rm -f "$TARBALL"
tar --exclude='__pycache__' --exclude='*.pyc' -czf "$TARBALL" -C "$OUT" .
echo "Built $TARBALL  (deck=${DECK:-bundled})"
echo "Top-level contents:"
tar -tzf "$TARBALL" | grep -E '^\./(main\.py|deck\.csv)$' || tar -tzf "$TARBALL" | head
