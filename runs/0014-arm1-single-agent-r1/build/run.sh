#!/bin/sh
# Starts the Code Duel server on $PORT.
# A relative DATA_DIR means relative to where you are, not to this script.
case "${DATA_DIR:-}" in
    "" | /*) ;;
    *) export DATA_DIR="$PWD/$DATA_DIR" ;;
esac
cd "$(dirname "$0")" && exec python3 -m codeduel
