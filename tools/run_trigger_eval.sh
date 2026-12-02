#!/usr/bin/env bash
# Trigger eval for a skill (https://agentskills.io/skill-creation/optimizing-descriptions).
# Runs each query through Claude Code RUNS times and reports how often the skill was loaded.
#
# Usage: tools/run_trigger_eval.sh <queries.json> [skill-name] [runs]
#   queries.json  [{"query": "...", "should_trigger": true|false}, ...]
#   skill-name    default: vamana
#   runs          default: 3
# Needs: claude (Claude Code CLI) with the skill installed, and jq.
# Prints a JSON array, then "passed N/M" on stderr. Exit 0 if all pass, 1 otherwise.
set -euo pipefail

QUERIES_FILE="${1:?Usage: $0 <queries.json> [skill-name] [runs]}"
SKILL_NAME="${2:-vamana}"
RUNS="${3:-3}"

command -v claude >/dev/null || { echo "Error: the claude CLI is not on PATH." >&2; exit 2; }
command -v jq >/dev/null || { echo "Error: jq is not on PATH." >&2; exit 2; }

check_triggered() {
  # claude exits 1 when it hits --max-turns, which is expected here (we stop
  # once it has picked a skill or started without one), so ignore its status.
  local out
  out=$(claude -p "$1" --output-format stream-json --verbose --max-turns 2 2>/dev/null || true)
  printf '%s' "$out" \
    | jq -se --arg skill "$SKILL_NAME" \
      'any(.[]; .type == "assistant" and any(.message.content[]?; .type == "tool_use" and .name == "Skill" and (.input.skill == $skill)))' \
      >/dev/null 2>&1
}

count=$(jq length "$QUERIES_FILE")
passed=0
results=()
for i in $(seq 0 $((count - 1))); do
  query=$(jq -r ".[$i].query" "$QUERIES_FILE")
  should=$(jq -r ".[$i].should_trigger" "$QUERIES_FILE")
  triggers=0
  for _ in $(seq 1 "$RUNS"); do
    if check_triggered "$query"; then triggers=$((triggers + 1)); fi
  done
  rate=$(awk "BEGIN {print $triggers / $RUNS}")
  ok=$(awk "BEGIN {print (\"$should\" == \"true\") ? ($rate > 0.5) : ($rate < 0.5)}")
  [ "$ok" = "1" ] && passed=$((passed + 1))
  results+=("$(jq -nc --arg q "$query" --argjson s "$should" --argjson t "$triggers" --argjson r "$RUNS" --argjson ok "$ok" \
    '{query: $q, should_trigger: $s, triggers: $t, runs: $r, trigger_rate: ($t / $r), pass: ($ok == 1)}')")
  echo "[$((i + 1))/$count] $( [ "$ok" = "1" ] && echo pass || echo FAIL ) rate=$rate should=$should" >&2
done

printf '%s\n' "${results[@]}" | jq -s '.'
echo "passed $passed/$count" >&2
[ "$passed" -eq "$count" ]
