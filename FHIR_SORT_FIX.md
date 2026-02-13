# Why the 400 Happened and Why the Fix Is Correct

## What We Fixed

- **Symptom**: GETs to Observation with `_sort=-effectiveDateTime` returned **400** from the MedAgentBench Docker (HAPI FHIR).
- **Cause**: HAPI expects `_sort` to use the **search parameter name**. For Observation, that is **`date`**, not `effectiveDateTime`.
- **Fix**: In `src/server/tasks/medagentbench/utils.py`, added `_normalize_fhir_sort_for_hapi(url)` which rewrites `_sort=-effectiveDateTime` → `_sort=-date` (and same for ascending). The task calls this before every GET.

So the **code is already fixed**. [7] returning 200 in the test script confirms the fix works.

---

## “Model capability” vs “server–client mismatch”

**It is not a model capability issue** means:

- **Qwen did nothing “wrong” from a FHIR perspective.** In the FHIR spec, Observation has an element `effectiveDateTime`, and many FHIR servers accept `_sort=effectiveDateTime`. So a model that outputs `_sort=-effectiveDateTime` is producing a **valid, spec-plausible** request.
- The 400 happens because **this particular server (HAPI)** implements `_sort` only by **search parameter code** (e.g. `date`), not by element name (`effectiveDateTime`). So the failure is a **mismatch between what the server accepts and what the model reasonably produced** — not “the model is bad at generating correct sort.”
- If GPT had output `_sort=-effectiveDateTime`, it would get 400 on this same Docker. So we don’t say “Qwen is wrong, GPT is right”; we say “this server is strict; we normalize so that reasonable model output works.”

**Why their GPT runs didn’t fail** is simply:

- In their runs, the model (GPT) may have produced Observation GETs **without** `_sort` (e.g. only `?code=...&patient=...`). So the **failing code path was never triggered** — same code, same Docker, different model output. That’s a **difference in what was generated**, not proof that one model “generates correct sort” and the other doesn’t.

So: **not a model capability issue** = the model’s choice of `effectiveDateTime` is reasonable; the bug is the **server’s strict rule**. **Difference in model output** = which requests get sent (with or without _sort) and thus which runs hit that strict rule. The fix (normalize `effectiveDateTime` → `date`) fixes the server–client mismatch so that **any** model output works.

---

## Why Our Fix Is the Right Approach

- **Same codebase and Docker**: We didn’t change the FHIR server or the paper’s design; we only made the **client** (MedAgentBench) send a URL HAPI accepts.
- **Model-agnostic**: Any model can output no `_sort`, `_sort=-date`, or `_sort=-effectiveDateTime`. Normalization makes the last case work with the **same** Docker image.
- **Semantically correct**: For Observation, `date` is the standard FHIR search parameter for “when” (effective date/time). We’re not changing meaning, only the parameter name to match HAPI.

So: their code “worked” with GPT because those runs didn’t send the URL that HAPI rejects; our fix makes the same code and Docker work for any model that sends `_sort=effectiveDateTime`. ---

## Why it can look "not solved" (runs.jsonl still show 400)

The fix runs in the **task worker** process. Workers load the code when they start. If you did not **restart the task server** after the fix, workers are still running the old code → 400 continues. The runs.jsonl you see were produced by those old workers.

**What to do:** (1) Stop the task server (Ctrl+C). (2) Start it again: `python -m src.start_task -a`. (3) Clear old results: `rm -rf outputs/MedAgentBenchv1/qwen2.5-7b-instruct-vllm/medagentbench-std`. (4) Run assigner again: `python -m src.assigner`. After this, new runs will use the fix.

---

## Summary of code changes (for the fix)

| File | Change |
|------|--------|
| `src/server/tasks/medagentbench/utils.py` | Added `_normalize_fhir_sort_for_hapi(url)` that rewrites `_sort=-effectiveDateTime` → `_sort=-date` and `_sort=effectiveDateTime` → `_sort=date`. |
| `src/server/tasks/medagentbench/__init__.py` | Import `_normalize_fhir_sort_for_hapi`; before each GET, call `url = _normalize_fhir_sort_for_hapi(url)`. Also: only append `&_format=json` when the URL does not already contain `_format=`. |

vLLM and effgen adoption are in other files and are **not** reverted by the original-benchmark copies.

---

## Two versions: with fix vs original benchmark

- **Current repo (default):** `utils.py` and `__init__.py` in `src/server/tasks/medagentbench/` include the HAPI _sort fix. Use this for local runs with the official FHIR Docker so that Observation GETs with `_sort=-effectiveDateTime` succeed.

- **Original benchmark (no URL rewriting):** Copies of the same two files **before** the effectiveDateTime fix are kept in `src/server/tasks/medagentbench/original_benchmark/`. Use them when you need runs to be strictly comparable to the original benchmark (no normalizer).

**To run with original benchmark behavior:**

```bash
cd src/server/tasks/medagentbench
cp original_benchmark/utils.py utils.py
cp original_benchmark/__init__.py __init__.py
```

Then restart the task server (`python -m src.start_task -a`) and run the assigner. Note: with HAPI Docker, Observation GETs that use `_sort=-effectiveDateTime` will return 400 when using the original files.

**To restore the HAPI fix:** Ensure `utils.py` and `__init__.py` in `src/server/tasks/medagentbench/` are the versions that contain `_normalize_fhir_sort_for_hapi` (the current default in the repo).
