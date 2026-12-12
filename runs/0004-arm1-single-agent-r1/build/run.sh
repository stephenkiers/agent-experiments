#!/bin/sh
# Start the Code Duel server on $PORT (default 8000).
cd "$(dirname "$0")" && exec python3 -m codeduel
