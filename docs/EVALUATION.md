# MedAgentBench evaluation metrics

This document describes how to obtain the metrics reported in the MedAgentBench paper from your run outputs.

## Paper metrics (two categories)

### 1. Overall and aggregate rates

| Metric | Description |
|--------|-------------|
| **Overall SR** | Success rate over all samples: fraction of tasks that ended with a correct answer (status ends with `Correct`). |
| **Query SR** | Macro-averaged success rate over **query types** (task_id): for each task type (e.g. task1, task2, …), compute SR, then average those SRs. Use when you want each query type to count equally. |
| **Action SR** | Proportion of **valid** agent actions: `1 - (agent invalid action)` from validation stats. Measures how often the agent produced a valid GET/POST/FINISH (no malformed output). |

### 2. By difficulty (ground-truth reference steps)

Difficulty is defined by the **reference solution** (ground-truth) for each **task type**, not by the agent’s actual trajectory. Each task_id has a fixed number of tool-call steps in the refsol (e.g. task1 = 1 step, task10 = 2 steps, task9 = 3 steps). Samples are grouped by that intended difficulty.

| Level | Reference steps | Task types (example) |
|-------|------------------|----------------------|
| **Easy** | 1 step | task1–task8 (single GET or POST then FINISH). |
| **Medium** | 2 steps | task10 (GET + optional POST). |
| **Hard** | ≥ 3 steps | task9 (GET + up to 2 POSTs). |

For each level, the report shows **success rate** and **count** (number of samples in that level). These metrics are computed **inside the evaluation code** (`calculate_overall` in the task) and written into `custom` in `overall.json`. The script reads them from there when present.

---

## Output files used

All metrics are computed from the **aggregated result** of a run:

- **`overall.json`**  
  Written under  
  `outputs/<bench_version>/<agent_name>/<task_name>/overall.json`  
  after a run (or when the task server aggregates results).

Relevant fields:

- `custom["success rate"]` – overall success rate.
- `custom["raw_results"]` – list of per-sample results (index, status, history).
- **New (evaluation-time metrics):**  
  `custom["query_success_rate"]`, `custom["action_success_rate"]`, `custom["by_difficulty"]`, `custom["per_query"]` – computed in the task’s `calculate_overall` using **ground-truth** reference steps per task_id. If present, the script uses these and reports *Difficulty source: ground-truth (ref steps per task)*.
- `validation` – e.g. `"agent invalid action"` proportion (for Action SR when not in custom).

For **older** `overall.json` files that do not have the new custom keys, the script falls back to **post-hoc** computation: it infers steps from each sample’s `history` (agent trajectory) and assigns difficulty from that. It will report *Difficulty source: post-hoc (from agent trajectory)*. Those numbers are not comparable to the paper, which uses intended difficulty per task type.

---

## How to run the analysis

From the repo root:

```bash
# Default test data: data/medagentbench/test_data_v2.json
python scripts/analyze_metrics.py --overall outputs/MedAgentBenchv1/<agent>/medagentbench-std/overall.json

# Specify test data explicitly (required if you use a different dataset)
python scripts/analyze_metrics.py --overall path/to/overall.json --data data/medagentbench/test_data_v2.json

# Emit machine-readable report only
python scripts/analyze_metrics.py --overall path/to/overall.json --json
```

- **medagentbench-std** (and **medagentbench-std-v2**) use the same 300-sample test set; use `test_data_v2.json` for both so that Query SR and difficulty use the same task IDs and indices.
- If `--data` is omitted and the default file is missing, the script falls back to using `index` as a proxy for task_id (Query SR then differs from the paper definition).

---

## Example output (human-readable)

```
============================================================
MedAgentBench metrics (paper-style)
============================================================
Overall success rate (SR):     0.3233  (n=300)
Query SR (macro avg):           0.3233
Action SR (1 - invalid action): 0.9067

By difficulty (step = GET/POST count):
  Easy (1 step)         SR = 0.3636  (n=220)
  Medium (2 steps)      SR = 0.4242  (n=33)
  Hard (>=3 steps)      SR = 0.0638  (n=47)

Per-query (task_id) SR:
  task1: 0.8333  (n=30)
  task2: 0.0000  (n=30)
  ...
============================================================
```

---

## JSON report (`--json`)

With `--json`, the script prints a single JSON object with:

- `overall.success_rate`, `overall.total`
- `query_success_rate`, `per_query` (per task_id SR and count)
- `action_success_rate`, `validation_agent_invalid_action`
- `by_difficulty`: for `easy`, `medium`, `hard`: `success_rate` and `count`

You can pipe this into other tools or scripts for comparison across agents or runs.

---

## Where metrics come from

- **Evaluation code (preferred):** The task’s `calculate_overall` (in `src/server/tasks/medagentbench/__init__.py` and the v2/original variants) computes overall SR, query SR, action SR, and by_difficulty using **ground-truth** reference steps per task_id (`REFERENCE_STEPS_PER_TASK`). Results are stored in `custom` and written to `overall.json`. This is the definition used in the paper.
- **Script fallback:** For runs that predate this change, `scripts/analyze_metrics.py` can still compute metrics **post-hoc** from `raw_results` and test data: it counts steps from each sample’s `history` and assigns difficulty from that. The script states whether it used *ground-truth* or *post-hoc* in the output.
