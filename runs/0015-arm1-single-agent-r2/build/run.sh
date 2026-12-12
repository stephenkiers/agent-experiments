#!/bin/sh
# Starts the Code Duel server on $PORT.
# A relative DATA_DIR means relative to where the caller is, not to this folder.
case "$DATA_DIR" in
    ""|/*) ;;
    *) DATA_DIR="$PWD/$DATA_DIR"; export DATA_DIR ;;
esac
cd "$(dirname "$0")" || exit 1
exec python3 -m codeduel
