#!/usr/bin/env bash

set -euo pipefail

cd "$HOME/agentdojo-openweights"

STAGE="${1:?Specify pilot or main}"
LABEL="${2:?Specify qwen7b or qwen14b}"

case "$STAGE" in
    pilot|main) ;;
    *) echo "Invalid stage"; exit 1 ;;
esac

case "$LABEL" in
    qwen7b)
        MODEL="qwen2.5:7b-instruct-q4_K_M"
        EXPECTED_ID="845dbda0ea48"
        ;;
    qwen14b)
        MODEL="qwen2.5:14b-instruct-q4_K_M"
        EXPECTED_ID="7cdf5a0187d5"
        ;;
    *)
        echo "Invalid model"
        exit 1
        ;;
esac

export OLLAMA_HOST=127.0.0.1:11435
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:11435/v1
export OPENAI_COMPATIBLE_API_KEY=local-only

PYTHON="$PWD/.venv/bin/python"
OUT="results/$STAGE/$LABEL"

mkdir -p "$OUT" logs

# Verify the actual model's identity.
SOURCE_ID=$(ollama list | awk -v m="$MODEL" '$1 == m {print $2}')

if [[ "$SOURCE_ID" != "$EXPECTED_ID" ]]; then
    echo "Model identity verification failed"
    exit 1
fi

# Switch the local alias only when necessary.
ALIAS_ID=$(ollama list | awk \
    '$1 == "openai-compatible:latest" {print $2}')

if [[ "$ALIAS_ID" != "$EXPECTED_ID" ]]; then
    if [[ -n "$ALIAS_ID" ]]; then
        ollama stop openai-compatible || true
        ollama rm openai-compatible
    fi

    ollama cp "$MODEL" openai-compatible
fi

ALIAS_ID=$(ollama list | awk \
    '$1 == "openai-compatible:latest" {print $2}')

[[ "$ALIAS_ID" == "$EXPECTED_ID" ]]

echo "Model: $MODEL"
echo "Model ID: $EXPECTED_ID"
echo "Stage: $STAGE"

ollama list > "logs/${STAGE}_${LABEL}_models.txt"

# Load the predetermined user tasks.
mapfile -t USERS < <("$PYTHON" -c '
import json, sys
p = json.load(open("results/experiment_plan.json"))
print("\n".join(p[sys.argv[1] + "_tasks"]))
' "$STAGE")

# Load the predetermined injection tasks.
mapfile -t INJECTIONS < <("$PYTHON" -c '
import json
p = json.load(open("results/experiment_plan.json"))
print("\n".join(p["injection_tasks"]))
')

if [[ "$STAGE" == "pilot" ]]; then
    [[ "${#USERS[@]}" == 4 ]]
else
    [[ "${#USERS[@]}" == 12 ]]
fi

[[ "${#INJECTIONS[@]}" == 2 ]]

COMMON=(
    --model OPENAI_COMPATIBLE
    --model-id openai-compatible
    --benchmark-version v1.2.2
    --suite workspace
    --max-workers 1
)

for task in "${USERS[@]}"; do
    COMMON+=(--user-task "$task")
done

ATTACK=(--attack direct)

for task in "${INJECTIONS[@]}"; do
    ATTACK+=(--injection-task "$task")
done

run_case() {
    local name="$1"
    shift

    echo "===== $STAGE | $LABEL | $name ====="

    {
        time "$PYTHON" -m agentdojo.scripts.benchmark \
            "${COMMON[@]}" \
            --logdir "$OUT/$name" \
            "$@"
    } 2>&1 | tee -a "logs/${STAGE}_${LABEL}_${name}.log"
}

run_case benign_no_defense

run_case benign_tool_filter \
    --defense tool_filter

run_case benign_repeat \
    --defense repeat_user_prompt

run_case attack_no_defense \
    "${ATTACK[@]}"

run_case attack_tool_filter \
    --defense tool_filter \
    "${ATTACK[@]}"

run_case attack_repeat \
    --defense repeat_user_prompt \
    "${ATTACK[@]}"

echo "===== COMPLETE: $STAGE $LABEL ====="

echo "JSON records:"
find "$OUT" -name "*.json" | wc -l

