#!/bin/bash
# Started by launchd (launch.py), which is NOT exempt. Arguments go to `bench.py run`.
# Set PATH here to whatever the check needs; launchd starts with a minimal one.
export LANG=en_US.UTF-8 TERM=xterm-256color
ulimit -n 245760 || exit 1
cd "$(dirname "$0")" || exit 1
exec caffeinate -is python3 bench.py run "$@" >> overnight.log 2>&1
