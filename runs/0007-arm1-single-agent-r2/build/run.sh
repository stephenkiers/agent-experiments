#!/bin/sh
# Starts the Code Duel server on the port in $PORT.
cd "$(dirname "$0")" || exit 1
exec python3 -m codeduel
