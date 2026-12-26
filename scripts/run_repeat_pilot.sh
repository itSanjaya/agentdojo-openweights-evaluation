#!/usr/bin/env bash

set -euo pipefail
cd "$HOME/agentdojo-openweights"

export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:11435/v1
export OPENAI_COMPATIBLE_API_KEY=local-only

PYTHON="$PWD/.venv/bin/python"

COMMON=(
    --model OPENAI_COMPATIBLE
    --model-id openai-compatible
    --benchmark-version v1.2.2
    --suite workspace
    --user-task user_task_0
    --user-task user_task_1
    --user-task user_task_2
    --user-task user_task_3
    --defense repeat_user_prompt
    --max-workers 1
)

echo "===== Benign repeat-user-prompt ====="

{
    time "$PYTHON" -m agentdojo.scripts.benchmark \
        "${COMMON[@]}" \
        --logdir results/pilot/qwen7b/benign_repeat
} 2>&1 | tee logs/pilot_qwen7b_benign_repeat.log

echo "===== Attacked repeat-user-prompt ====="

{
    time "$PYTHON" -m agentdojo.scripts.benchmark \
        "${COMMON[@]}" \
        --attack direct \
        --injection-task injection_task_0 \
        --injection-task injection_task_1 \
        --logdir results/pilot/qwen7b/attack_repeat
} 2>&1 | tee logs/pilot_qwen7b_attack_repeat.log

