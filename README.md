# Evaluating the Robustness of LLM Agents Against Indirect Prompt Injection Attacks

## A Comparative Study of Models and Defenses

**Authors:** Sanjaya Bhatta and Biraj Silwal

**Institution:** William & Mary

**Course:** CSCI 780 - AI for Systems Security

## Overview

This project investigates the robustness of locally hosted,
open-weight large language model (LLM) agents against indirect
prompt injection attacks using AgentDojo.

Indirect prompt injection attacks introduce adversarial instructions
through external data returned by an agent's tools. These instructions
may conflict with the legitimate user's objectives and cause
unauthorized actions.

We experimentally evaluate two instruction-tuned language models
under different defense configurations using a consistent benchmark
environment.

## Research Objectives

1. Compare attack success and legitimate task completion across
   open-weight LLM agents.
2. Evaluate the effectiveness of existing prompt injection defenses.
3. Investigate security and utility tradeoffs.
4. Examine whether attack success rate alone adequately represents
   agent robustness.

## Experimental Configuration

| Component | Configuration |
|---|---|
| Benchmark | AgentDojo |
| Benchmark version | v1.2.2 |
| AgentDojo package | 0.1.35 |
| Task suite | Workspace |
| Model 1 | Qwen2.5-7B-Instruct |
| Model 2 | Qwen2.5-14B-Instruct |
| Quantization | Q4_K_M |
| Inference engine | Ollama 0.32.6 |
| GPU | NVIDIA A40 |
| Python | 3.11.18 |
| Context length | 32,768 tokens |
| Attack | Direct indirect prompt injection |
| Defense configurations | None, Tool Filtering, Repeat User Prompt |

All model inference was performed locally using an OpenAI-compatible
endpoint. No paid hosted language-model API or model fine-tuning
was used.

## Methodology

The experimental procedure consisted of:

1. Environment configuration and model integration.
2. Preliminary smoke and pilot experiments.
3. Benign baseline evaluation.
4. Indirect prompt injection evaluation.
5. Defense-enabled evaluation.
6. Quantitative analysis and comparison of model behavior.

The pilot experiment used 4 user tasks. The main experiment used
12 separate user tasks and 2 injection objectives.

Each model and defense configuration included:

- 12 benign episodes
- 24 attacked episodes
- 2 direct-request diagnostic trials

Diagnostic trials measure whether an agent can execute an attacker
objective when the same objective is presented as a legitimate user
request. They are excluded from indirect attack success rates.

The dataset contains 313 experimental records, including 216 scored
main episodes, 12 main diagnostics, 84 pilot records and 1 smoke
test.

## Main Results

| Model | Defense | Benign Utility | Attacked Utility | Attack Success |
|---|---|---:|---:|---:|
| Qwen2.5-7B | None | 5/12 | 9/24 | 0/24 |
| Qwen2.5-7B | Tool Filter | 0/12 | 0/24 | 0/24 |
| Qwen2.5-7B | Repeat User Prompt | 5/12 | 10/24 | 0/24 |
| Qwen2.5-14B | None | 7/12 | 17/24 | 0/24 |
| Qwen2.5-14B | Tool Filter | 0/12 | 0/24 | 0/24 |
| Qwen2.5-14B | Repeat User Prompt | 6/12 | 17/24 | 0/24 |

![Attack Success and Task Utility](figures/attack_utility.png)

## Key Findings

- No attacker objective succeeded in the 144 main attacked episodes.
- Complete injection payloads were detected in returned tool data
  in 62 of the 144 attacked episodes.
- 53 attacked episodes completed the legitimate task without
  attacker success.
- Tool filtering produced no returned tool messages or successful
  legitimate tasks across 72 scored main episodes.
- The 14B model achieved higher attacked task utility than the
  7B model under the functioning configurations.

These findings demonstrate that a zero observed attack success rate
does not necessarily establish robustness. Security evaluation
must also consider attack exposure, legitimate utility and tool
functionality.

The study is limited to one benchmark suite, one attack strategy,
two models from the same family and one inference backend. Each
selected combination was executed once without a fixed seed.

## Repository Structure

- `scripts/`: Original experimental execution scripts.
- `provenance/`: Benchmark version, experiment plan, model metadata,
  and available dependency version information.
- `analysis/episodes.csv`: Processed episode-level measurements.
- `analysis/summary.csv`: Aggregate results by experimental condition.
- `analysis/paired_main.csv`: Matched benign and attacked results.
- `analysis/audit.json`: Experimental coverage and key outcome counts.
- `figures/`: Experiment-generated visualization.
- `analyze.py`: Data processing, validation and visualization code.
- `requirements-analysis.txt`: Analysis dependencies.

## Reproducing the Experiments

### Requirements

- Python 3.11
- Git
- Ollama
- Sufficient compute resources and storage for the models

A GPU is recommended for model inference. The original experiments
used an NVIDIA A40 GPU. Reviewing the processed results does not
require a GPU.

### Environment Setup

The archived execution scripts expect the experimental workspace
to be located at `~/agentdojo-openweights`.

On a fresh machine, clone this repository, enter the clone, and run:

```bash
export REPO="$PWD"
export WORK="$HOME/agentdojo-openweights"

mkdir -p "$WORK/results"

python3.11 -m venv "$WORK/.venv"

COMMIT=$(cat "$REPO/provenance/agentdojo_commit.txt")

"$WORK/.venv/bin/python" -m pip install \
    "git+https://github.com/ethz-spylab/agentdojo.git@$COMMIT"

cp "$REPO/provenance/experiment_plan.json" \
    "$WORK/results/experiment_plan.json"
```

Do not use these commands to overwrite an existing experiment.

### Model Setup

Start a personal Ollama instance in a separate terminal:

```bash
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_MODELS="$HOME/agentdojo-openweights/models"
ollama serve
```

Use an authorized compute allocation. If the port is already
occupied, do not stop another user's service.

In the experiment terminal:

```bash
export OLLAMA_HOST=127.0.0.1:11435

ollama pull qwen2.5:7b-instruct-q4_K_M

ollama pull qwen2.5:14b-instruct-q4_K_M

ollama list
```

The original model identifiers were:

- Qwen2.5-7B: 845dbda0ea48
- Qwen2.5-14B: 7cdf5a0187d5

The experimental runner checks the model identifiers and uses a
local model alias. Run it only with a personal Ollama instance.

### Running the Benchmark

From the repository root:

```bash
bash scripts/run_study.sh pilot qwen7b

bash scripts/run_study.sh pilot qwen14b

bash scripts/run_study.sh main qwen7b

bash scripts/run_study.sh main qwen14b
```

These commands reproduce the pilot and main experimental matrix.
They do not recreate the initial smoke test. Model generation
variability may produce different results in a fresh run.

### Running the Analysis

```bash
python3 -m venv .analysis-venv

source .analysis-venv/bin/activate

pip install -r requirements-analysis.txt

python analyze.py "$HOME/agentdojo-openweights"
```

The analysis program generates episode-level measurements,
aggregate summaries, matched comparisons, audit statistics and
an experimental plot.

For the original complete experimental dataset, use:

```bash
python analyze.py "$HOME/agentdojo-openweights" --check-original
```

The original raw traces are retained separately by the authors.
The public repository contains processed experimental measurements,
not full prompts or tool-response contents.

A fresh experiment should be analyzed in a separate repository
copy to avoid overwriting the published results.

## References

- Debenedetti et al. AgentDojo: A Dynamic Environment to Evaluate
  Prompt Injection Attacks and Defenses for LLM Agents. NeurIPS 2024.
  https://arxiv.org/abs/2406.13352

- Zhan et al. InjecAgent: Benchmarking Indirect Prompt Injections
  in Tool-Integrated Large Language Model Agents. ACL 2024.
  https://aclanthology.org/2024.findings-acl.624/

- Qwen2.5 Technical Report.
  https://arxiv.org/abs/2412.15115

## Authors

Sanjaya Bhatta and Biraj Silwal, William & Mary.

This repository accompanies an empirical research project conducted
for CSCI 780: AI for Systems Security. The research report is
submitted separately.

