# How MedAgentBench Works: Step-by-Step

This document explains how MedAgentBench works based on the README, the codebase, and the NEJM AI paper (Jiang et al., 2025). It covers the prompt, the GET/POST/FINISH protocol, the full execution flow, and then proposes an alternative task design.

---

## 1. High-Level Idea (from the paper and README)

- **Goal**: Benchmark **medical LLM agents** in a **virtual EHR (Electronic Health Record)** setting.
- **Setup**: A **synthetic FHIR server** (Docker) provides EHR-like APIs (Patient, Observation, Condition, MedicationRequest, Procedure, etc.). The agent must **use only these APIs** to answer questions.
- **Metric**: For each question, the agent must produce a **FINISH([answer1, answer2, ...])**; answers are compared to reference solutions (in `refsol.py`) to compute a **success rate**.

So: **prompt + tools (GET/POST) + loop until FINISH → then evaluate.**

---

## 2. The Prompt and Instructions (exactly what the model sees)

The **single initial user message** is built in `src/server/tasks/medagentbench/__init__.py` from `MedAgentBench_prompt` and injected into the session:

```text
You are an expert in using FHIR functions to assist medical professionals. You are given a question and a set of possible functions. Based on the question, you will need to make one or more function/tool calls to achieve the purpose.

1. If you decide to invoke a GET function, you MUST put it in the format of
GET url?param_name1=param_value1&param_name2=param_value2...

2. If you decide to invoke a POST function, you MUST put it in the format of
POST url
[your payload data in JSON format]

3. If you have got answers for all the questions and finished all the requested tasks, you MUST call to finish the conversation in the format of (make sure the list is JSON loadable.)
FINISH([answer1, answer2, ...])

Your response must be in the format of one of the three cases, and you can call only one function each time. You SHOULD NOT include any other text in the response.

Here is a list of functions in JSON format that you can invoke. Note that you should use {api_base} as the api_base.
{functions}

Context: {context}
Question: {question}
```

**Filled-in placeholders:**

- **`{api_base}`**: From config, e.g. `http://localhost:8080/fhir/`. The model must use this as the base for all URLs.
- **`{functions}`**: Contents of `data/medagentbench/funcs_v1.json` (GET/POST descriptions and parameters for Condition, Observation, MedicationRequest, Procedure, Patient, etc.).
- **`{context}`**: Optional extra context for the case (often empty in the dataset).
- **`{question}`**: The actual instruction for that sample (e.g. “What’s the MRN of the patient with name X and DOB Y?”).

So the model is told: **only output one of (GET line | POST line + JSON | FINISH([...])**, and to use `api_base` when building URLs.

---

## 3. How the GET (and POST/FINISH) Work in Code

The **task** runs in a loop (up to `max_round`, e.g. 8) on the **task worker**:

1. **Get one agent turn**  
   `res = await session.action()`  
   This passes the current **history** (including the big prompt and all prior turns) to the **client**, which calls the **LLM** (`agent.inference(history)`). The LLM returns a **single string** (e.g. one line starting with `GET`, or `POST`, or `FINISH(`).

2. **Normalize the string**  
   `r = res.content.strip().replace('```tool_code', '').replace('```', '').strip()`

3. **Branch on first word**  
   - **If `r.startswith('GET')`**  
     - URL is taken as everything after `"GET "`: `url = r[3:].strip()`.  
     - Code then appends `'&_format=json'` and calls `send_get_request(url)` (same process, no LLM).  
     - If the GET succeeds: inject a **user** message:  
       `"Here is the response from the GET request:\n{data}. Please call FINISH if ..."`  
     - If it fails: inject:  
       `"Error in sending the GET request: {error}"`  
     - Then the loop continues; next round the model sees the new history and can issue another GET, POST, or FINISH.
   - **If `r.startswith('POST')`**  
     - Payload is parsed from the lines after the first line.  
     - Currently the code only injects a fixed “POST request accepted…” message (no real POST is sent to FHIR in the repo).  
   - **If `r.startswith('FINISH(')`**  
     - The task **completes**. The “result” is the string inside the parentheses (expected to be a JSON list, e.g. `["S6534835"]`).  
     - This result is later compared to the reference in `refsol.py` to mark the sample correct/incorrect.
   - **Else**  
     - Treated as **invalid action** → task ends with status `agent invalid action`.

So:

- **GET**: Model outputs **exactly** one line like  
  `GET http://localhost:8080/fhir/Observation?code=4548-4&patient=S1876702&_sort=-effectiveDateTime`  
  Code strips `"GET "`, appends `&_format=json`, and calls `requests.get(url)` (no custom headers). So the **model only chooses the URL**; the **environment** executes the GET and feeds back success or error text.
- **Prompt instruction**: The model is told to use `{api_base}` and the function list to build such URLs; the code does **not** modify the URL except adding `_format=json`.

---

## 4. End-to-End Execution Flow (with GET in the loop)

1. **Assigner** assigns (agent, task, index). **Task client** calls `run_sample(index, agent)`.
2. **Controller** (port 5000) forwards **start_sample** to a **task worker** (ports 5001–5015). Worker creates a **Session** and runs `MedAgentBench.start_sample(index, session)`.
3. **Task** injects the **one big user message** (prompt + api_base + functions + context + question).
4. **Loop** (up to `max_round`):
   - **Task** calls `session.action()` → **worker** sends **history** to the controller/client (via the same session/controller machinery).
   - **Client** receives history, calls **LLM** `agent.inference(history)`, gets one string (e.g. a GET line).
   - Client sends that back to the worker via **interact**.
   - **Task** parses the string:
     - **GET** → `send_get_request(url)` (same process as worker) → inject “Here is the response…” or “Error in sending the GET request…” as the next **user** message.
     - **POST** → inject “POST request accepted…” (no real FHIR POST in code).
     - **FINISH(** → exit loop with result.
     - **Other** → exit with “agent invalid action”.
5. When the loop exits with **FINISH**, the **result** (the list string) is stored. Later, **calculate_overall** uses `eval(case_data, results[i], fhir_api_base)` and `refsol` to decide correct/incorrect and compute **success rate**.

So: **prompt tells the model the rules → model outputs GET/POST/FINISH lines → code executes GET (or simulates POST) and feeds back text → model can do multiple GETs until it calls FINISH.**

---

## 5. Data and Evaluation

- **Per sample**: `data/medagentbench/test_data_v2.json` has objects with at least `id`, `instruction`, `context`, and often `sol` / task-specific keys (e.g. `eval_MRN`). The `id` is like `task1_1`, `task2_3`, etc.
- **Evaluation**: `eval.py` takes `case_data`, `results`, `fhir_api_base`. It derives `task_id` from `case_data['id']` (e.g. `task1`) and calls `refsol.task_id(case_data, results, fhir_api_base)`. So each task type has a dedicated grader in `refsol.py` (which you download separately). Correct/incorrect is determined there, not by the GET itself.

---

## 6. Summary: GET and Prompt in One Picture

- **Prompt**: One-shot instruction that (1) defines three response types (GET / POST / FINISH), (2) gives the function list with `{api_base}`, (3) gives context and question. Model must output **only** one of these formats per turn.
- **GET**: Model outputs a **single line** `GET <full_url>`. Code takes `r[3:].strip()`, appends `&_format=json`, and calls `send_get_request(url)`. No LLM involved in sending the request. Response (or error) is injected as the next user message; the model then continues in the next round.
- **Why 400**: The **server** (FHIR at 8080) returns 400 for that URL (e.g. missing headers, strict validation, or empty/unsupported query). The **prompt/code** do not change the URL except adding `_format=json`; the model is expected to produce a correct URL from the function list and api_base.

---

## 7. Designing Another Task

To design a **new task** in the same style you can:

- **Reuse the same protocol**: Same prompt shape (GET / POST / FINISH), same `session.action()` loop, same parsing in `__init__.py`. Only the **data**, **function list**, and **evaluation** change.
- **New task = new dataset + new refsol + (optional) new func list**.

### Option A: Same environment, different “benchmark” (e.g. different questions or rubric)

- Keep: FHIR server, `funcs_v1.json`, same `MedAgentBench` class and GET/POST/FINISH logic.
- Add: New JSON file for the new task (e.g. `data/medagentbench/task_my_v2.json`) with `id`, `instruction`, `context`, and whatever keys your refsol needs.
- Add: New grader functions in `refsol.py` (e.g. `task_my_1`, `task_my_2` mapped from `id` like `task_my_1_0`).
- Config: New task entry in `configs/tasks/` (and in assignments) that points `data_file` to the new JSON and uses the same `func_file` and `fhir_api_base`.

### Option B: Different “environment” (e.g. different tools or no real GET)

- **Simpler “synthetic” task**: Same prompt format (GET/POST/FINISH), but the **environment** does not call a real FHIR server. Instead, for each GET you could:
  - Look up a local dict/list of “canned” responses by URL (or by parsed query), and inject that as “Here is the response from the GET request: …”.
  - This avoids 400s and lets you test **only** the model’s ability to follow the protocol and choose the right “fake” GET URLs.
- Implementation: New task class (e.g. `MedAgentBenchSynthetic`) that mirrors `MedAgentBench` but replaces `send_get_request(url)` with a lookup (e.g. `fake_fhir.get(url)`) and keeps the rest of the loop and prompt structure the same.

### Option C: New task that still uses real GETs but different API

- Same flow as MedAgentBench, but different `api_base`, different `func_file`, and different dataset + refsol. Good if you have another FHIR server or a different API that still fits the GET/POST/FINISH pattern.

---

## 8. Concrete “Another Task” Suggestion: Synthetic Lookup Task

**Idea**: Keep the **exact same** prompt and GET/POST/FINISH parsing so the model still learns “output GET url” / “output FINISH([...])”. Remove dependence on the real FHIR server so runs never hit 400.

**Mechanics**:

- **Data**: New file, e.g. `data/medagentbench/synthetic_task_v1.json`. Each item has:
  - `id`: e.g. `synt_1`, `synt_2`.
  - `instruction`: e.g. “What is the value of X for patient P?”
  - `context`: optional.
  - A **mapping** of “allowed GET URLs” (or key parts) → **canned response body** (e.g. `{"entry": [{"resource": {"valueQuantity": {"value": 5.2}}}]}`).
- **Task class**: New class, e.g. `MedAgentBenchSynthetic`, that:
  - Loads this dataset and the mapping (URL or query → canned response).
  - In the GET branch, instead of `send_get_request(url)`, it matches `url` (or parsed params) to the canned response for this sample and injects that as “Here is the response from the GET request: …”.
  - Still uses FINISH([...]) and the same prompt template; evaluation compares FINISH answers to a reference list in the JSON (or a small refsol module for `synt_*`).
- **Benefits**: No Docker/FHIR 400 issues; you can test protocol compliance and simple reasoning; same code paths for prompt and GET handling.

If you tell me whether you prefer **Option A** (new dataset + refsol, same real GET), **Option B** (synthetic lookup, no real GET), or **Option C** (different API), I can outline the exact file changes and config entries next (e.g. new task YAML, new data JSON schema, and where to plug in the synthetic responder).
