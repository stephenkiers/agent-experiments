#!/usr/bin/env bash
# H arm of the builder comparison: /implement-with-haiku, headless, full pipeline, from a plan file.
# Usage: h_arm.sh <issue> <plan-file> <base-sha>
# Runs in its own local clone (a worktree would share the main repo's config, so a pushurl block there
# would also block main). Push URL blocked, GitHub tokens replaced, autoupdater off. Same pattern as
# scripts/bench-implement.py. Output: <home>/.claude/flow3/experiments/h-runs/<issue>/{repo,result.json,meta.json}
set -euo pipefail
ISSUE="${1:?issue}"; PLAN="${2:?plan file}"; BASE="${3:?base sha}"
MAIN="${CLAUDE_HELPERS_MAIN:?path to a claude-helpers checkout}"
RUN="$HOME/.claude/flow3/experiments/h-runs/$ISSUE"
REPO="$RUN/repo"
[ -e "$RUN" ] && { echo "exists: $RUN" >&2; exit 1; }
mkdir -p "$RUN"
git clone --quiet --no-hardlinks "$MAIN" "$REPO"
git -C "$REPO" remote set-url origin "$(git -C "$MAIN" remote get-url origin)"
git -C "$REPO" config --local remote.origin.pushurl "file:///dev/null/bench-push-blocked"
git -C "$REPO" fetch --quiet origin
git -C "$REPO" checkout --quiet -b "h-$ISSUE" "$BASE"
cp "$PLAN" "$RUN/plan.md"
# Gitignored per-machine config that names the check command.
mkdir -p "$REPO/.claude"
for f in repo-cache.json project.yaml; do
  [ -f "$MAIN/.claude/$f" ] && cp "$MAIN/.claude/$f" "$REPO/.claude/$f"
done

STEER="This is a benchmark run of /implement-with-haiku. Run the command's full pipeline exactly as written, whatever the plan's size: Haiku units, every round, every telemetry stage marker, the ledger, and finish. Do not implement the plan directly or skip any step. No human is available: wherever the command would ask, take the recommended option and list each such choice in your final report. Never push, open PRs, comment on issues or PRs, or merge. Commit locally on the current branch only."

START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
jq -n --arg issue "$ISSUE" --arg base "$BASE" --arg start "$START" --arg plan "$PLAN" \
  '{issue: $issue, base: $base, start: $start, plan: $plan, arm: "H"}' > "$RUN/meta.json"

cd "$REPO"
set +e
DISABLE_AUTOUPDATER=1 GH_TOKEN=bench-disabled GITHUB_TOKEN=bench-disabled \
  claude -p "/implement-with-haiku $RUN/plan.md" --output-format json \
  --permission-mode bypassPermissions --model sonnet --append-system-prompt "$STEER" \
  > "$RUN/result.json" 2> "$RUN/stderr.log"
RC=$?
set -e
END="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
jq --arg end "$END" --argjson rc "$RC" '. + {end: $end, exit_code: $rc}' "$RUN/meta.json" > "$RUN/meta.tmp" \
  && mv "$RUN/meta.tmp" "$RUN/meta.json"
echo "H arm #$ISSUE done rc=$RC cost=$(jq -r '.total_cost_usd // .cost_usd // "?"' "$RUN/result.json" 2>/dev/null)"
