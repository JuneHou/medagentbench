#!/usr/bin/env python3
"""
Compute MedAgentBench paper metrics from overall.json.

Metrics (as in the paper):
1. Overall SR (success rate)
2. Query SR (success rate per query/task type, then macro-averaged)
3. Action SR (rate of valid agent actions; 1 - agent_invalid_action proportion)
4. By difficulty: Easy (1 step), Medium (2 steps), Hard (>=3 steps)

Difficulty is defined by GROUND-TRUTH reference steps per task type (from refsol), not
by the agent's actual trajectory. New runs produce these in custom at evaluation time.
If custom already has query_success_rate, action_success_rate, by_difficulty, those
are used. Otherwise the script falls back to post-hoc computation using agent step
count (steps from history), which is not comparable to the paper.

Usage:
  python scripts/analyze_metrics.py --overall path/to/overall.json --data data/medagentbench/test_data_v2.json
  python scripts/analyze_metrics.py --overall outputs/MedAgentBenchv1/qwen2.5-14b-instruct-vllm/medagentbench-std/overall.json
  (--data defaults to data/medagentbench/test_data_v2.json if not given)
"""

import argparse
import json
import os
from collections import defaultdict


def count_steps(history: list) -> int:
    """Count tool-call steps: agent messages that are GET or POST (not FINISH)."""
    if not history:
        return 0
    steps = 0
    for msg in history:
        if msg.get("role") != "agent":
            continue
        content = (msg.get("content") or "").strip()
        if content.startswith("GET ") or content.startswith("POST "):
            steps += 1
    return steps


def difficulty_label(steps: int) -> str:
    if steps <= 1:
        return "easy"
    if steps == 2:
        return "medium"
    return "hard"


def load_data(data_path: str) -> list:
    with open(data_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description="Compute MedAgentBench paper metrics from overall.json")
    parser.add_argument("--overall", "-o", required=True, help="Path to overall.json")
    parser.add_argument("--data", "-d", default=None, help="Path to test data JSON (default: data/medagentbench/test_data_v2.json)")
    parser.add_argument("--json", action="store_true", help="Output full report as JSON only")
    args = parser.parse_args()

    with open(args.overall, "r", encoding="utf-8") as f:
        overall = json.load(f)

    # Resolve data path
    if args.data is None:
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        args.data = os.path.join(repo_root, "data", "medagentbench", "test_data_v2.json")
    if not os.path.isfile(args.data):
        print(f"Warning: data file not found: {args.data}. Query SR and difficulty will use index only.")
        data = []  # will use index as fake task_id
    else:
        data = load_data(args.data)

    custom = overall.get("custom") or {}
    raw_results = custom.get("raw_results") or []
    validation = overall.get("validation") or {}
    total = overall.get("total") or len(raw_results)

    # Overall SR (from paper)
    overall_sr = custom.get("success rate")
    if overall_sr is None and raw_results:
        correct = sum(1 for r in raw_results if (r.get("status") or "").endswith("Correct"))
        overall_sr = correct / len(raw_results) if raw_results else 0.0

    # Prefer ground-truth metrics from evaluation code (custom) when present
    use_ground_truth = (
        custom.get("query_success_rate") is not None
        and custom.get("by_difficulty") is not None
    )
    if use_ground_truth:
        query_sr = custom["query_success_rate"]
        action_sr = custom.get("action_success_rate")
        if action_sr is None:
            agent_invalid = validation.get("agent invalid action") or 0.0
            action_sr = 1.0 - agent_invalid
        else:
            agent_invalid = 1.0 - action_sr
        per_query_sr = {tid: v["success_rate"] for tid, v in (custom.get("per_query") or {}).items()}
        by_task = {tid: v.get("count", 0) for tid, v in (custom.get("per_query") or {}).items()}
        by_difficulty_custom = custom.get("by_difficulty") or {}
        difficulty_sr = {}
        for diff in ("easy", "medium", "hard"):
            v = by_difficulty_custom.get(diff) or {}
            difficulty_sr[diff] = (v.get("success_rate"), v.get("count", 0))
    else:
        # Post-hoc fallback: derive from agent trajectory (steps from history)
        agent_invalid = validation.get("agent invalid action") or 0.0
        action_sr = 1.0 - agent_invalid
        samples = []
        for r in raw_results:
            idx = r.get("index", -1)
            status = (r.get("status") or "")
            correct = status.endswith("Correct")
            history = r.get("history") or []
            steps = count_steps(history)
            task_id = "unknown"
            if 0 <= idx < len(data) and data:
                task_id = data[idx].get("id", "").split("_")[0] if isinstance(data[idx].get("id"), str) else "unknown"
            samples.append({"index": idx, "correct": correct, "steps": steps, "task_id": task_id})
        by_task = defaultdict(lambda: {"correct": 0, "total": 0})
        for s in samples:
            by_task[s["task_id"]]["total"] += 1
            if s["correct"]:
                by_task[s["task_id"]]["correct"] += 1
        per_query_sr = {tid: (v["correct"] / v["total"] if v["total"] else 0.0) for tid, v in by_task.items()}
        query_sr = sum(per_query_sr.values()) / len(per_query_sr) if per_query_sr else 0.0
        by_difficulty = defaultdict(lambda: {"correct": 0, "total": 0})
        for s in samples:
            diff = difficulty_label(s["steps"])
            by_difficulty[diff]["total"] += 1
            if s["correct"]:
                by_difficulty[diff]["correct"] += 1
        difficulty_sr = {}
        for diff in ("easy", "medium", "hard"):
            v = by_difficulty[diff]
            difficulty_sr[diff] = (v["correct"] / v["total"] if v["total"] else None, v["total"])
        by_task = {tid: by_task[tid]["total"] for tid in by_task}

    def _task_count(tid):
        x = by_task.get(tid)
        return x if isinstance(x, int) else (x or {}).get("total", 0)

    report = {
        "overall": {"success_rate": overall_sr, "total": total},
        "query_success_rate": query_sr,
        "per_query": {tid: {"success_rate": sr, "count": _task_count(tid)} for tid, sr in per_query_sr.items()},
        "action_success_rate": action_sr,
        "validation_agent_invalid_action": agent_invalid,
        "by_difficulty": {
            "easy": {"success_rate": difficulty_sr["easy"][0], "count": difficulty_sr["easy"][1]},
            "medium": {"success_rate": difficulty_sr["medium"][0], "count": difficulty_sr["medium"][1]},
            "hard": {"success_rate": difficulty_sr["hard"][0], "count": difficulty_sr["hard"][1]},
        },
        "difficulty_source": "ground_truth" if use_ground_truth else "post_hoc_from_agent_trajectory",
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return

    # Human-readable
    print("=" * 60)
    print("MedAgentBench metrics (paper-style)")
    print("=" * 60)
    print(f"Difficulty source: {'ground-truth (ref steps per task)' if use_ground_truth else 'post-hoc (from agent trajectory)'}")
    print(f"Overall success rate (SR):     {overall_sr:.4f}  (n={total})")
    print(f"Query SR (macro avg):           {query_sr:.4f}")
    print(f"Action SR (1 - invalid action): {action_sr:.4f}")
    print()
    print("By difficulty (easy=1 step, medium=2, hard>=3):")
    for diff in ("easy", "medium", "hard"):
        sr, n = difficulty_sr[diff]
        label = {"easy": "Easy (1 step)", "medium": "Medium (2 steps)", "hard": "Hard (>=3 steps)"}[diff]
        sr_str = f"{sr:.4f}" if sr is not None else "N/A"
        print(f"  {label:20s}  SR = {sr_str}  (n={n})")
    print()
    print("Per-query (task_id) SR:")
    for tid in sorted(per_query_sr.keys(), key=lambda x: (x.lower() if x != "unknown" else "z")):
        print(f"  {tid}: {per_query_sr[tid]:.4f}  (n={_task_count(tid)})")
    print("=" * 60)


if __name__ == "__main__":
    main()
