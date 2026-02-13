# MedAgentBench: Assigner Workflow Overview

Step-by-step flow from `python -m src.assigner` until output and evaluation results are written. For each step we list **file** and **function** (or endpoint).

---

## Phase 0: Startup (assigner process)

| Step | File | Function / What |
|------|------|-----------------|
| 0.1 | `src/assigner.py` | `__main__`: parse args, load config |
| 0.2 | `src/configs.py` | `ConfigLoader.load_from(args.config)` — loads `configs/assignments/default.yaml` |
| 0.3 | `configs/assignments/default.yaml` | Referenced: merges `definition.yaml` (task + agent definitions) |
| 0.4 | `configs/assignments/definition.yaml` | Task defs from `../tasks/task_assembly.yaml`, agent defs from `api_agents.yaml`, etc. |
| 0.5 | `src/typings/config.py` | `AssignmentConfig.model_validate(config_)`, `post_validate()` |
| 0.6 | `src/assigner.py` | `Assigner(value, args.retry)` constructor |

---

## Phase 1: Assigner initialization

| Step | File | Function / What |
|------|------|-----------------|
| 1.1 | `src/assigner.py` | `Assigner.__init__`: create output dir, write `config.yaml` |
| 1.2 | `src/assigner.py` | `Assigner.__init__`: scan `{output}/{agent}/{task}/runs.jsonl`, remove finished indices from `remaining_tasks`, optionally `record_completion` for resume |
| 1.3 | `src/assigner.py` | For each (agent, task) in assignments: `self.tasks[task] = config.definition.task[task].create()` → **TaskClient** |
| 1.4 | `src/typings/general.py` | `InstanceFactory.parse_obj(conf[task]).create()` → instantiates **TaskClient** (from definition overwrite: `src.client.TaskClient`) |
| 1.5 | `src/assigner.py` | `self.task_indices[task] = self.tasks[task].get_indices()` |
| 1.6 | `src/client/task.py` | `TaskClient.get_indices()`: GET `{controller}/get_indices?name={task}` |
| 1.7 | `src/server/task_controller.py` | Controller: `get_indices` → returns task indices (from worker heartbeat data or direct ask) |
| 1.8 | `src/assigner.py` | Create **AgentClient** for each agent: `self.agents[agent] = config.definition.agent[agent].create()` (e.g. HTTP agent with URL to model API) |

---

## Phase 2: Assigner main loop and dispatching

| Step | File | Function / What |
|------|------|-----------------|
| 2.1 | `src/assigner.py` | `Assigner.start()`: build `worker_generator()`, tqdm bars, then for each (agent, task, index) from generator call `start_worker(agent, task, index, finish_callback)` |
| 2.2 | `src/assigner.py` | `worker_generator()`: respect concurrency, yield (agent, task, index); uses `TaskClient.get_concurrency()` (GET controller `/list_workers`) to decide when to assign |
| 2.3 | `src/assigner.py` | `start_worker()`: start a **thread** that runs `tasks[task].run_sample(index, agents[agent])` then calls `finish_callback(agent, task, index, result)` |

---

## Phase 3: Running one sample (client side — TaskClient)

| Step | File | Function / What |
|------|------|-----------------|
| 3.1 | `src/client/task.py` | `TaskClient.run_sample(index, agent)`: POST `{controller}/start_sample` with `{name: task_name, index}` |
| 3.2 | `src/server/task_controller.py` | `start_sample(data)`: pick a worker for that task, create session, POST worker `/start_sample` with `{index, session_id}` |
| 3.3 | `src/server/task_worker.py` | Worker `start_sample(parameters)`: create `Session`, run `task_start_sample_wrapper(index, session, session_id)` in asyncio task, then `session.controller.agent_pull()` (blocks until first agent response would be sent); return `{session_id, output}` to controller → to client |
| 3.4 | `src/server/task.py` | `Session.controller.agent_pull()`: set `env_output.history`, release `agent_signal`; worker is now waiting for client to send agent response |
| 3.5 | `src/client/task.py` | `TaskClient.run_sample` loop: **while** `output.status == RUNNING`: call `agent.inference(result["output"]["history"])` |
| 3.6 | `src/client/agents/http_agent.py` | `HTTPAgent.inference(history)`: build request body from history, POST to **model API** (e.g. `http://localhost:8097/v1/chat/completions`) → get model reply text |
| 3.7 | `src/client/task.py` | POST `{controller}/interact` with `{session_id, agent_response}` |
| 3.8 | `src/server/task_controller.py` | `interact(data)`: POST worker `/interact` with same payload |
| 3.9 | `src/server/task_worker.py` | Worker `interact(parameters)`: `session.controller.agent_pull(parameters.agent_response)` → inject agent response, release task; task coroutine continues |
| 3.10 | (repeat 3.5–3.9) | Task on worker runs until it returns (e.g. FINISH, limit, or error). Each round: `session.action()` → `env_pull(history)` (blocks until client sends response) → client gets history, calls model, sends response via `/interact`. |

---

## Phase 4: Task execution on worker (one round)

| Step | File | Function / What |
|------|------|-----------------|
| 4.1 | `src/server/task_worker.py` | `task_start_sample_wrapper()`: `await self.task.start_sample(index, session)` |
| 4.2 | `src/server/tasks/medagentbench_v2/__init__.py` (or `medagentbench/`) | `MedAgentBench.start_sample(index, session)`: inject prompt (context, question, functions), then loop up to `max_round` |
| 4.3 | `src/server/task.py` | `session.action()`: inject optional args, then `controller.env_pull(filter_messages(history))` — blocks until assigner sends agent response via `/interact` |
| 4.4 | (worker) | When client POSTs `/interact`, worker sets `env_input = agent_response`, releases `env_signal`; `env_pull` returns so task continues |
| 4.5 | `src/server/tasks/medagentbench_v2/__init__.py` | Parse agent response: if GET → normalize URL (v2: `_normalize_fhir_sort_for_hapi`), `send_get_request(url)`; if POST → parse JSON, inject reply; if FINISH(...) → return `TaskOutput(COMPLETED, result, history)`; else inject error or invalid action message |
| 4.6 | `src/server/tasks/medagentbench_v2/utils.py` | `send_get_request(url)` (and v2: `_normalize_fhir_sort_for_hapi(url)` before GET) |
| 4.7 | (repeat 4.3–4.6) | Until FINISH, TASK_ERROR, AGENT_CONTEXT_LIMIT, or max_round. Then `task_start_sample_wrapper` calls `session.controller.env_finish(TaskOutput(...))` and worker returns final output to controller → client. |

---

## Phase 5: Sample finished — write result and maybe overall

| Step | File | Function / What |
|------|------|-----------------|
| 5.1 | `src/assigner.py` | `finish_callback(agent, task, index, result)`: if error → write to `{output}/{agent}/{task}/error.jsonl`; else increment `finished_count`, call `record_completion(agent, task, index, result.output)` |
| 5.2 | `src/assigner.py` | Append one JSON line to `{output}/{agent}/{task}/runs.jsonl` (success) or `error.jsonl` (failure) |
| 5.3 | `src/assigner.py` | `record_completion()`: append result to `self.completions[agent][task]`. If all indices for that (agent, task) are done, start thread: `task_client.calculate_overall(self.completions[agent][task])` |
| 5.4 | `src/client/task.py` | `TaskClient.calculate_overall(results)`: POST `{controller}/calculate_overall` with `{name, results}` |
| 5.5 | `src/server/task_controller.py` | `calculate_overall(data)`: pick an alive worker for that task, POST worker `/calculate_overall` with `data` |
| 5.6 | `src/server/task_worker.py` | Worker `calculate_overall(request)`: return `self.task.calculate_overall(request.results)` |
| 5.7 | `src/server/tasks/medagentbench_v2/__init__.py` | `MedAgentBench.calculate_overall(results)`: for each result with a result payload, call `eval(self.data[index], results[i], self.fhir_api_base)`; count correct/incorrect, set `result.status += 'Correct'/'Incorrect'`; return `{'success rate', 'raw_results'}` |
| 5.8 | `src/server/tasks/medagentbench_v2/eval.py` | `eval(case_data, results, fhir_api_base)`: load grader from `refsol` by task_id, return `grader_func(case_data, results, fhir_api_base)` |
| 5.9 | `src/server/tasks/medagentbench/refsol.py` | Task-specific grader functions (e.g. compare agent answer to reference using FHIR API if needed) |
| 5.10 | `src/client/task.py` | Merge server “custom” result into local stats; return to assigner |
| 5.11 | `src/assigner.py` | In `calculate_overall_worker`: write `overall.json` under `{output}/{agent}/{task}/overall.json` with the returned overall dict (includes `success rate`, `raw_results`, etc.) |

---

## Phase 6: Assigner exit

| Step | File | Function / What |
|------|------|-----------------|
| 6.1 | `src/assigner.py` | When all samples have been started (generator exhausted), `Assigner.start()` closes progress bars and prints summary (finished count, failed count, output path). |

---

## Summary diagram (high level)

```
assigner (main)
  ├── load config (default.yaml → definition → task_assembly, api_agents)
  ├── create TaskClients (one per task name) + AgentClients (one per agent)
  ├── get_indices() via controller → workers
  └── for each (agent, task, index): thread
        └── TaskClient.run_sample(index, agent)
              ├── POST controller /start_sample → controller → worker /start_sample
              │     └── worker: MedAgentBench.start_sample(index, session) → agent_pull() [block]
              ├── while RUNNING:
              │     ├── agent.inference(history)  →  HTTP to model API (e.g. :8097)
              │     └── POST controller /interact  →  worker /interact  →  session gets response, task continues
              └── when done: finish_callback
                    ├── append runs.jsonl / error.jsonl
                    └── if all samples for (agent,task) done:
                          └── TaskClient.calculate_overall(results)
                                → controller → worker → MedAgentBench.calculate_overall
                                → eval() → refsol graders
                                → write overall.json
```

---

## Key files reference

| Role | File |
|------|------|
| Entry | `src/assigner.py` |
| Config | `configs/assignments/default.yaml`, `definition.yaml`, `configs/tasks/task_assembly.yaml`, `medagentbench.yaml` |
| Task client (talks to controller) | `src/client/task.py` — `TaskClient` |
| Agent (calls model API) | `src/client/agents/http_agent.py` — `HTTPAgent.inference()` |
| Controller | `src/server/task_controller.py` — `/start_sample`, `/interact`, `/calculate_overall` |
| Task worker | `src/server/task_worker.py` — `/start_sample`, `/interact`, `/calculate_overall` |
| Session / sync | `src/server/task.py` — `Session`, `SessionController.agent_pull`, `env_pull`, `env_finish` |
| Benchmark task (v2) | `src/server/tasks/medagentbench_v2/__init__.py` — `MedAgentBench.start_sample`, `calculate_overall` |
| Benchmark task (original) | `src/server/tasks/medagentbench/__init__.py` |
| Helpers (GET, FHIR sort fix) | `src/server/tasks/medagentbench_v2/utils.py` |
| Evaluation | `src/server/tasks/medagentbench_v2/eval.py` → `src/server/tasks/medagentbench/refsol.py` |
| Output | `{output}/{agent}/{task}/runs.jsonl`, `error.jsonl`, `overall.json` |
