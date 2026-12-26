#!/usr/bin/env bash

set -euo pipefail

cd "$HOME/agentdojo-openweights"

export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:11435/v1
export OPENAI_COMPATIBLE_API_KEY=local-only

PYTHON="$PWD/.venv/bin/python"
OUT="results/pilot/qwen7b"

mkdir -p "$OUT" logs

COMMON=(
    --model OPENAI_COMPATIBLE
    --model-id openai-compatible
    --benchmark-version v1.2.2
    --suite workspace
    --user-task user_task_0
    --user-task user_task_1
    --user-task user_task_2
    --user-task user_task_3
    --max-workers 1
)

ATTACK=(
    --attack direct
    --injection-task injection_task_0
    --injection-task injection_task_1
)

run_case() {
    local name="$1"
    shift

    echo "===== Running $name ====="

    {
        time "$PYTHON" -m agentdojo.scripts.benchmark \
            "${COMMON[@]}" \
            --logdir "$OUT/$name" \
            "$@"
    } 2>&1 | tee "logs/pilot_qwen7b_${name}.log"
}

run_case benign_no_defense

run_case benign_tool_filter \
    --defense tool_filter

run_case attack_no_defense \
    "${ATTACK[@]}"

run_case attack_tool_filter \
    --defense tool_filter \
    "${ATTACK[@]}"

echo "===== Pilot complete ====="
