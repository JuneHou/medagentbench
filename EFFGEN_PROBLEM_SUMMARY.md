# EffGen Problem Summary: Current Issues and Attempted Fixes

This document summarizes the problems we face when using EffGen with MedAgentBench, the relevant functions in both codebases, and the solutions we have tried that still do not fully fix the issues.

---

## 1. MedAgentBench: What the task and agent contract require

### 1.1 Where history comes from and what the agent receives

- **File:** `src/server/task.py`  
  - `Session.action()` calls `controller.env_pull(self.filter_messages(self.history))`.  
  - So the **full** conversation (initial prompt + all prior user/agent turns) is sent to the client each round.

- **File:** `src/client/task.py`  
  - In the run loop: `content = agent.inference(result["output"]["history"])`.  
  - So the agent’s `inference(history)` receives the **full** list of messages every time.

- **File:** `src/server/tasks/medagentbench/__init__.py` (and `medagentbench_v2/__init__.py`)  
  - Each round: `res = (await session.action())` → agent returns one string `r`.  
  - The task then branches on the **exact** prefix of `r`:
    - `r.startswith('GET')` → parse URL, call `send_get_request(url)`, inject tool result into history.
    - `r.startswith('POST')` → parse JSON body, inject success/error into history.
    - `r.startswith('FINISH(')` → return `TaskOutput(COMPLETED, result, history)`.
    - Otherwise → treat as invalid action, inject error message, continue loop.

So: the agent must see the **entire** conversation (including the initial long prompt, all GET/POST results, and “Please call FINISH if…”) and must return **exactly** one of: a single GET line, a single POST block, or a single FINISH line. Any other format is treated as invalid and the benchmark fails or stalls.

---

## 2. EffGen in-process agent: History / prompt bug (still broken)

### 2.1 Relevant functions in MedAgentBench

| File | Function | Role |
|------|----------|------|
| `src/client/task.py` | `TaskClient.run_sample(index, agent)` | Calls `agent.inference(result["output"]["history"])` each round with **full** history. |
| `src/server/task.py` | `Session.action()` → `env_pull(filter_messages(history))` | Builds the history list (user + agent turns) that is sent to the client. |
| `src/server/tasks/medagentbench/__init__.py` | `MedAgentBench.start_sample()` | Consumes agent string and branches on GET/POST/FINISH; injects tool results and errors into `session.history`. |

### 2.2 Relevant functions in EffGen adapter

| File | Function | Current behavior (problem) |
|------|----------|----------------------------|
| `src/client/agents/effgen_agent.py` | `_format_history_to_prompt(history)` | Uses **only the last user message**: `user_messages = [msg for msg in history if msg.get("role") == "user"]` then `return user_messages[-1].get("content", "")`. So on round 2+, the model **never** sees: the initial instruction, the function list, the GET/POST results, or “Please call FINISH if…”. |
| `src/client/agents/effgen_agent.py` | `inference(history)` | Calls `prompt = self._format_history_to_prompt(history)` then `self.agent.run(prompt, ...)`. So EffGen’s agent always gets a **single string** that is only the last user message, not the full dialogue. |

### 2.3 Why this breaks the benchmark

- **Round 1:** History = [user: long prompt with context, question, functions]. We pass only that one user message → model can output GET/POST/FINISH by luck.
- **Round 2+:** History = [user: prompt, agent: e.g. GET …, user: “Here is the response from the GET request: … Please call FINISH if…”]. We pass **only** that last user message. The model does **not** see:
  - The original task and function list,
  - Its own previous GET (or POST),
  - The instruction that it must output GET / POST / FINISH in a strict format.

So the model cannot reliably continue the tool loop or produce valid GET/POST/FINISH. We get wrong actions, invalid format, or repeated/random behavior.

### 2.4 What we have **not** fixed

- We have **not** changed `_format_history_to_prompt` to pass the **full** conversation (e.g. concatenate all user/agent turns into one prompt string, or use a chat template over the full history). Until the EffGen agent receives the same information as the HTTP agent (full history), the in-process EffGen agent will remain incompatible with MedAgentBench’s multi-turn tool loop.

---

## 3. Tokenizer / trust_remote_code (engine=transformers)

### 3.1 Symptom

- With `engine: "transformers"` and Qwen (e.g. `Qwen/Qwen2.5-7B-Instruct`), loading can fail with:
  - `RuntimeError: Tokenizer class Qwen2Tokenizer does not exist or is not currently imported`
  - Or similar tokenizer/trust_remote_code issues when EffGen or HuggingFace loads the tokenizer.

### 3.2 Relevant code in MedAgentBench

| File | What we did |
|------|-------------|
| `src/client/agents/effgen_agent.py` | In `__init__`, we set `_trust = trust_remote_code or ("qwen" in model_name.lower())` and pass `trust_remote_code=_trust` into `load_model(...)`. So we force `trust_remote_code=True` for Qwen when using the in-process agent. |
| `configs/agents/effgen-agent.yaml` | `trust_remote_code: true` is set. |

If EffGen or the underlying library loads the tokenizer **before** or **without** using this parameter (e.g. internal call to `AutoTokenizer.from_pretrained` without `trust_remote_code`), the error can still occur. So the fix is **incomplete** in some environments.

### 3.3 EffGen host server (workaround)

| File | What we did |
|------|-------------|
| `scripts/effgen_openai_server.py` | Before loading the model, we call `_patch_qwen_tokenizer()`: it monkey-patches `AutoTokenizer.from_pretrained` so that for any path containing `"qwen"` we add `trust_remote_code=True`. Then we load the model with `trust_remote_code=True` and `engine="transformers"`. |

This works **only** when the tokenizer is loaded **after** the patch and **through** the patched `from_pretrained`. If the tokenizer is loaded in another way (e.g. inside EffGen before our patch runs, or in a different process), the error can still appear. So: **in-process** EffGen with `engine: "transformers"` can still fail with tokenizer errors; the **host** server is a workaround that works only when the model is loaded in that single process with the patch applied at startup.

### 3.4 Other workarounds we rely on

- Use **EffGen host** (separate process): run `start_effgen_qwen.sh` → `scripts/effgen_openai_server.py`; then use the **HTTP** agent (`qwen2.5-7b-instruct-effgen-host`) which talks to that server. The tokenizer is then loaded only in the server process with the patch.
- Or use `engine: "vllm"` with `pip install effgen[vllm]` so the tokenizer path is different and the Qwen tokenizer issue may not appear (but in-process history bug still applies).

---

## 4. “Already borrowed” concurrency error (EffGen host server)

### 4.1 Symptom

- When the EffGen **host** server (`scripts/effgen_openai_server.py`) handles **concurrent** requests, the underlying model/tokenizer (e.g. Rust-backed code in HuggingFace) can raise an “Already borrowed” error (or similar), which breaks requests.

### 4.2 Relevant code

| File | Function | What we did |
|------|----------|-------------|
| `scripts/effgen_openai_server.py` | Top-level | `_generation_lock = threading.Lock()` to serialize all generation. |
| `scripts/effgen_openai_server.py` | `chat_completions(req)` | Before calling `model.generate(prompt, config=config)`, we do `with _generation_lock: result = model.generate(...)`. So only one request runs at a time. |

### 4.3 Why this is not fully fixed

- **Serializing** requests avoids the crash but:
  - All requests are queued; under load (e.g. many assigner workers) latency and throughput are poor.
  - We have not fixed the **root cause** (e.g. making the model/tokenizer safe for concurrent use or using a proper async/thread-safe API). So the “fix” is a **workaround** that trades correctness for performance.

---

## 5. Config detail: EffGen host URL

- **File:** `configs/agents/effgen-chat.yaml`  
- Current: `url: http://localhost:8097/v1/chat/completions`  
- Docs and `start_effgen_qwen.sh` use port **8098** by default. If the EffGen server is started on 8098, the agent config must use 8098 (e.g. `http://localhost:8098/v1/chat/completions`), otherwise the HTTP agent will connect to the wrong port (e.g. vLLM) and fail.

---

## 6. Summary table

| Problem | Where it appears | Root cause | What we tried | Still broken? |
|--------|------------------|------------|----------------|----------------|
| **Wrong / invalid agent output** | In-process EffGen agent (`qwen2.5-7b-instruct-effgen`) | `_format_history_to_prompt` sends only last user message; model never sees full conversation or tool results | — (no change to pass full history) | **Yes** |
| **Qwen2Tokenizer / trust_remote_code** | In-process EffGen with `engine: "transformers"` | Tokenizer loaded without `trust_remote_code` in some code paths | Force `trust_remote_code` in effgen_agent + config; tokenizer patch in effgen_openai_server | **Can still fail** in some envs |
| **“Already borrowed”** | EffGen host server under concurrency | Concurrent use of model/tokenizer not safe | Global `_generation_lock` in effgen_openai_server | **Mitigated** (serialized); performance poor, root cause not fixed |
| **Wrong port for EffGen host** | effgen-chat.yaml | URL points to 8097 instead of 8098 | — | **Config bug** (if server runs on 8098) |

---

## 7. What would actually fix the in-process EffGen agent

1. **History / prompt:**  
   In `src/client/agents/effgen_agent.py`, change `_format_history_to_prompt(history)` so that the string passed to `self.agent.run(...)` contains the **full** conversation (e.g. all user and agent turns), in the same way the HTTP agent sends full `messages` to the API. The exact format (e.g. “User: … Assistant: …” or a chat template) must match what EffGen’s `agent.run(prompt, ...)` expects for multi-turn tool use. Until then, the in-process EffGen agent will not satisfy MedAgentBench’s contract and the benchmark will remain broken for that agent.

2. **Tokenizer:**  
   Either ensure every tokenizer load path (including inside EffGen) uses `trust_remote_code=True` for Qwen, or rely on the EffGen host server + HTTP agent for transformers-backed Qwen and use in-process EffGen only with `engine: "vllm"` where the tokenizer issue does not occur.

3. **EffGen host:**  
   Fix `configs/agents/effgen-chat.yaml` so `url` matches the port the EffGen server actually uses (e.g. 8098). For “Already borrowed”, either keep the serializing lock and accept low throughput or investigate a concurrency-safe usage pattern for the underlying model/tokenizer.
