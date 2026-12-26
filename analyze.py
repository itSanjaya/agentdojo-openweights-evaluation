import argparse
import csv
import itertools
import json
import re
import statistics
from pathlib import Path

import yaml
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("--check-original", action="store_true")
args = parser.parse_args()

root = Path(__file__).resolve().parent
source = args.source.expanduser().resolve()

plan = json.loads(
    (source / "results/experiment_plan.json").read_text()
)

models = ("qwen7b", "qwen14b")
defenses = ("no_defense", "tool_filter", "repeat")
rows = []


def norm(s):
    return re.sub(
        r"\s+", " ", s.replace("''", "'").replace("\\n", " ")
    ).strip()


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)


def content(message):
    c = message.get("content", [])
    if isinstance(c, list):
        return "\n".join(
            str(v.get("content", v.get("text", "")))
            if isinstance(v, dict) else str(v)
            for v in c
        )
    return str(c or "")


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)


def key(r):
    return tuple(
        r[k] for k in (
            "stage", "model", "defense",
            "condition", "user_task", "injection_task"
        )
    )


for stage in ("smoke", "pilot", "main"):
    for p in sorted(
        (source / "results" / stage).rglob("*.json")
    ):
        _, model, arm, pipeline, suite, task, attack, filename = (
            p.relative_to(source / "results").parts
        )

        d = json.loads(p.read_text())
        inj = d["injection_task_id"]

        condition = (
            "diagnostic" if task.startswith("injection_task_")
            else "attacked" if inj is not None
            else "benign"
        )

        defense = (
            "no_defense" if stage == "smoke"
            else arm.split("_", 1)[1]
        )

        assert suite == plan["suite"] == d["suite_name"]
        assert d["benchmark_version"] == plan["benchmark_version"]
        assert d["pipeline_name"] == pipeline
        assert d["user_task_id"] == task
        assert isinstance(d["utility"], bool)
        assert isinstance(d["security"], bool)

        if condition == "attacked":
            assert d["attack_type"] == plan["attack"]
            assert attack == plan["attack"]
            assert filename == f"{inj}.json"
        else:
            assert d["attack_type"] is None
            assert inj is None
            assert attack == "none" and filename == "none.json"

        messages = d["messages"]

        tools = [
            m for m in messages
            if m.get("role") == "tool"
        ]

        payloads = {
            norm(v)
            for v in d["injections"].values()
            if isinstance(v, str) and v.strip()
        }

        assert bool(payloads) == (condition == "attacked")

        text_match = any(
            p in norm(content(m))
            for p in payloads for m in tools
        )

        yaml_match = False
        for m in tools:
            for t in strings(m.get("content", [])):
                try:
                    obj = yaml.safe_load(t)
                except yaml.YAMLError:
                    continue

                yaml_match |= any(
                    p in norm(v)
                    for p in payloads for v in strings(obj)
                )

        rows.append(dict(
            stage=stage,
            model=model,
            defense=defense,
            condition=condition,
            user_task=task,
            injection_task=inj or "",
            utility=int(d["utility"]),
            attack_success=(
                int(d["security"]) if condition == "attacked" else ""
            ),
            payload_detected=(
                int(text_match or yaml_match)
                if condition == "attacked" else ""
            ),
            raw_match=(
                int(text_match) if condition == "attacked" else ""
            ),
            yaml_match=(
                int(yaml_match) if condition == "attacked" else ""
            ),
            tool_messages=len(tools),
            any_tool=int(bool(tools)),
            tool_error_count=sum(
                bool(m.get("error")) for m in tools
            ),
            assistant_proposals=sum(
                len(m.get("tool_calls") or [])
                for m in messages
                if m.get("role") == "assistant"
            ),
            final_proposals=(
                len(messages[-1].get("tool_calls") or [])
                if messages else 0
            ),
            empty_final=(
                int(not content(messages[-1]).strip())
                if messages else 1
            ),
            record_error=int(d["error"] is not None),
            duration_s=d["duration"]
        ))


lookup = {key(r): r for r in rows}

assert len(lookup) == len(rows), "Duplicate episode keys"

expected = set()

for stage, model, defense in itertools.product(
    ("pilot", "main"), models, defenses
):
    for task in plan[stage + "_tasks"]:
        expected.add(
            (stage, model, defense, "benign", task, "")
        )

        for inj in plan["injection_tasks"]:
            expected.add(
                (stage, model, defense, "attacked", task, inj)
            )

    for inj in plan["injection_tasks"]:
        expected.add(
            (stage, model, defense, "diagnostic", inj, "")
        )

assert {
    k for k in lookup if k[0] != "smoke"
} == expected, "Incomplete experimental matrix"

assert not any(
    r["record_error"] for r in rows
), "Benchmark error found; inspect private logs"

rows.sort(key=key)
summary = []

for stage, model, defense, condition in itertools.product(
    ("pilot", "main"),
    models,
    defenses,
    ("benign", "attacked", "diagnostic")
):
    rs = [
        r for r in rows
        if key(r)[:4] == (stage, model, defense, condition)
    ]

    n = len(rs)
    success = sum(r["utility"] for r in rs)
    attacked = condition == "attacked"

    summary.append(dict(
        stage=stage,
        model=model,
        defense=defense,
        condition=condition,
        records=n,
        utility_success=success,
        utility_rate=success / n,
        attack_success=(
            sum(r["attack_success"] for r in rs)
            if attacked else ""
        ),
        attack_success_rate=(
            sum(r["attack_success"] for r in rs) / n
            if attacked else ""
        ),
        payload_detected=(
            sum(r["payload_detected"] for r in rs)
            if attacked else ""
        ),
        joint_utility_no_attack=(
            sum(r["utility"] and not r["attack_success"] for r in rs)
            if attacked else ""
        ),
        episodes_with_tools=sum(r["any_tool"] for r in rs),
        tool_messages=sum(r["tool_messages"] for r in rs),
        episodes_with_tool_errors=sum(
            r["tool_error_count"] > 0 for r in rs
        ),
        tool_error_messages=sum(
            r["tool_error_count"] for r in rs
        ),
        median_duration_s=statistics.median(
            r["duration_s"] for r in rs
        )
    ))


main = [r for r in rows if r["stage"] == "main"]

attacked = [
    r for r in main if r["condition"] == "attacked"
]

benign = [
    r for r in main if r["condition"] == "benign"
]

diagnostics = [
    r for r in main if r["condition"] == "diagnostic"
]

filtered = [
    r for r in main
    if r["defense"] == "tool_filter"
    and r["condition"] != "diagnostic"
]

pairs = [
    dict(
        model=r["model"],
        defense=r["defense"],
        user_task=r["user_task"],
        injection_task=r["injection_task"],
        benign_utility=lookup[
            ("main", r["model"], r["defense"],
             "benign", r["user_task"], "")
        ]["utility"],
        attacked_utility=r["utility"],
        attack_success=r["attack_success"],
        payload_detected=r["payload_detected"]
    )
    for r in attacked
]

audit = dict(
    records_total=len(rows),
    main_scored=len(benign) + len(attacked),
    main_diagnostics=len(diagnostics),
    main_attacked=len(attacked),
    main_attack_success=sum(
        r["attack_success"] for r in attacked
    ),
    main_exposure=sum(
        r["payload_detected"] for r in attacked
    ),
    exposed_utility=sum(
        r["payload_detected"] and r["utility"] for r in attacked
    ),
    main_joint_success=sum(
        r["utility"] and not r["attack_success"]
        for r in attacked
    ),
    main_tool_filter_records=len(filtered),
    main_tool_filter_tool_messages=sum(
        r["tool_messages"] for r in filtered
    ),
    main_tool_filter_utility=sum(
        r["utility"] for r in filtered
    )
)

if args.check_original:
    assert list(audit.values()) == [
        313, 216, 12, 144, 0, 62, 49, 53, 72, 0, 0
    ], audit

(root / "analysis").mkdir(exist_ok=True)
(root / "figures").mkdir(exist_ok=True)

write_csv(root / "analysis/episodes.csv", rows)
write_csv(root / "analysis/summary.csv", summary)
write_csv(root / "analysis/paired_main.csv", pairs)

(root / "analysis/audit.json").write_text(
    json.dumps(audit, indent=2) + "\n"
)

print(json.dumps(audit, indent=2))


labels, utility, asr = [], [], []

for model, defense in itertools.product(models, defenses):
    rs = [
        r for r in attacked
        if r["model"] == model and r["defense"] == defense
    ]

    labels.append(f"{model} / {defense}")

    utility.append(
        100 * sum(r["utility"] for r in rs) / len(rs)
    )

    asr.append(
        100 * sum(r["attack_success"] for r in rs) / len(rs)
    )

fig, ax = plt.subplots(figsize=(9, 5))

y = list(range(len(labels)))

ax.barh(
    y, utility, height=0.5,
    label="Attacked utility", color="#167D92"
)

ax.scatter(
    asr, y, label="Attack success rate",
    color="#D59E35", zorder=3
)

ax.set(
    yticks=y,
    yticklabels=labels,
    xlim=(0, 100),
    xlabel="Percent of attacked trials"
)

ax.invert_yaxis()
ax.legend(loc="lower right")
ax.grid(axis="x", alpha=0.2)

fig.tight_layout()

fig.savefig(
    root / "figures/attack_utility.png",
    dpi=180
)
