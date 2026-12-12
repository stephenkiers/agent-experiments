#!/bin/sh
# A relative DATA_DIR means relative to where the caller is, not to this folder.
case "$DATA_DIR" in
    "" | /*) ;;
    *) export DATA_DIR="$PWD/$DATA_DIR" ;;
esac
cd "$(dirname "$0")" && exec python3 -m codeduel
