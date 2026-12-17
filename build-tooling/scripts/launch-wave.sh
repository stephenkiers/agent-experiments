#!/bin/bash
# Usage: launch-wave.sh <ticket-key>... ; e.g. 2a-arms 2b-seats-viewpoints
# Starts opus, sonnet and haiku builders for each ticket from the current tip of feat/flow3-xbed.
set -u
REPO=~/Repositories/claude-helpers/worktrees
MAIN=$REPO/main
COWBOY_NEW=$REPO/cowboy-model-flag/scripts/cowboy-coder.py
BASE=$(git -C "$MAIN" rev-parse feat/flow3-xbed)
LOG=$HOME/.claude/flow3/experiments/builder-models/runs.jsonl
for key in "$@"; do
  plan=$HOME/.claude/plans/xbed-$key.md
  for model in ${MODELS:-opus sonnet haiku}; do
    wt=$REPO/xbed-$key-$model; br=feat/flow3-xbed-$key-$model
    git -C "$MAIN" worktree add -q -b "$br" "$wt" "$BASE" || { echo "worktree failed $wt"; continue; }
    prep=$(python3 "$COWBOY_NEW" prepare --worktree "$wt" --main-worktree "$MAIN" --branch "$br" --plan "$plan" \
      --check-cmd "PYTHONPATH=$MAIN python3 -m scripts.workflow.cli checks validate --mode minimum --worktree $wt --main-worktree $MAIN" \
      --check-timeout 900 | tail -1)
    run_dir=$(printf '%s' "$prep" | python3 -c 'import json,sys;print(json.load(sys.stdin)["run_dir"])') || { echo "prepare failed $key $model: $prep"; continue; }
    python3 "$COWBOY_NEW" preflight --run-dir "$run_dir" | tail -1
    out=$(python3 "$COWBOY_NEW" launch --run-dir "$run_dir" --name "cowboy-xbed-$key-$model" --model "$model" | tail -1)
    echo "$out"
    python3 - "$LOG" "$key" "$model" "$BASE" "$wt" "$br" "$run_dir" "$plan" <<'PY'
import json,sys,datetime
log,key,model,base,wt,br,run_dir,plan=sys.argv[1:]
open(log,"a").write(json.dumps({"ticket":key,"model":model,"base":base,"worktree":wt,"branch":br,"run_dir":run_dir,"plan":plan,"started":datetime.datetime.now(datetime.timezone.utc).isoformat()})+"\n")
PY
  done
done
