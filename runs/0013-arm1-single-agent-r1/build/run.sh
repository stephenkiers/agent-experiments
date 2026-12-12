#!/bin/sh
# Starts the Code Duel server on the port in the PORT environment variable (default 8000).
set -eu
cd "$(dirname "$0")"
exec python3 -m codeduel
