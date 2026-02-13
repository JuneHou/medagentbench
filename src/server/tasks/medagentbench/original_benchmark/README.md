# Original benchmark task files (no HAPI _sort fix)

These files are **copies** of `utils.py` and `__init__.py` as they were **before** the effectiveDateTime → date normalization for HAPI FHIR. Use them when you want runs to be strictly consistent with the original MedAgentBench benchmark (no URL rewriting). vLLM and effgen adoption are unchanged.

**To run with original benchmark behavior** (no _sort normalization):

```bash
cd src/server/tasks/medagentbench
cp original_benchmark/utils.py utils.py
cp original_benchmark/__init__.py __init__.py
```

Then restart the task server and run the assigner as usual.

**To restore the HAPI-compatible fix** (recommended for local HAPI Docker):

Copy from the repo’s current `utils.py` and `__init__.py` (they already contain the fix), or re-apply the changes described in `FHIR_SORT_FIX.md`.
