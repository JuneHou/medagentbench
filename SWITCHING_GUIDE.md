# Complete Guide: Switching Models in MedAgentBench

This guide shows you exactly what to change when switching from Qwen2.5-7B-Instruct to any other model.

## Quick Reference Table

To switch models, you need to update:

| Approach | Files to Change | Lines to Change |
|----------|----------------|-----------------|
| **vLLM API** | 2 files | 2-3 lines |
| **EffGen** | 2 files | 2-3 lines |

---

## Running the v2 Benchmark (HAPI _sort fix)

The **v2** task (`medagentbench-std-v2`) uses the HAPI-compatible _sort fix so Observation GETs with `_sort=-effectiveDateTime` succeed against the official FHIR Docker. The **original** task (`medagentbench-std`) uses the unmodified benchmark (may return 400 on some Observation requests with HAPI).

To run the **v2** benchmark you must change **two** places (assignment config + task workers).

### 1. Assignment config: which task and where output goes

**File:** `configs/assignments/default.yaml`

- Set the task to `medagentbench-std-v2` in your assignment(s).
- Optionally set a distinct output directory so v2 runs don’t mix with original (e.g. `output: "outputs/MedAgentBenchv2"`).

```yaml
# Example: run v2 with one agent
assignments:
  - agent:
      - qwen2.5-14b-instruct-vllm
    task:
      - medagentbench-std-v2

# Optional: separate output dir for v2
output: "outputs/MedAgentBenchv2"
```

Concurrency for `medagentbench-std-v2` is already in `concurrency.task`; no change needed unless you want a different worker count.

### 2. Task workers: start v2 workers instead of original

**File:** `configs/start_task.yaml`

The task server starts workers based on the `start:` section. Those workers must match the task name you use in assignments. To run v2, start **v2** workers:

```yaml
# configs/start_task.yaml

definition:
  import: tasks/task_assembly.yaml

start:
  medagentbench-std-v2: 20   # was: medagentbench-std: 20
```

If you leave `start: medagentbench-std: 20` and only change `default.yaml` to `medagentbench-std-v2`, the assigner will request v2 work but the running workers will be original-task workers, so results will be wrong or requests may fail.

### Summary: files to change for v2

| File | What to change |
|------|----------------|
| `configs/assignments/default.yaml` | In `assignments`, set `task:` to `medagentbench-std-v2`. Optionally set `output: "outputs/MedAgentBenchv2"`. |
| `configs/start_task.yaml` | Under `start:`, use `medagentbench-std-v2: 20` (instead of `medagentbench-std: 20`). |

Then restart the task server and run the assigner:

```bash
# Terminal 1: start v2 task workers (after editing start_task.yaml)
python -m src.start_task -a

# Terminal 2: run assigner (after editing default.yaml)
python -m src.assigner
```

To switch back to the **original** benchmark, set `task: medagentbench-std` in `default.yaml` and `start: medagentbench-std: 20` in `configs/start_task.yaml`, then restart the task server.

## Step-by-Step: vLLM API Approach

### Example: Switch to Llama-3-8B-Instruct

#### Step 1: Update vLLM Startup Script

```bash
# File: start_vllm_qwen.sh
# Line 8: Change MODEL variable

# Before:
MODEL="Qwen/Qwen2.5-7B-Instruct"

# After:
MODEL="meta-llama/Llama-3-8B-Instruct"
```

#### Step 2: Update vLLM Configuration (Optional but Recommended)

```yaml
# File: configs/agents/api_agents.yaml
# Add new agent entry (keep old one for comparison)

# Add this:
llama3-8b-instruct-vllm:
    import: "./vllm-chat.yaml"
    parameters:
        name: "llama3-8b-instruct-vllm"
        body:
            model: "meta-llama/Llama-3-8B-Instruct"
```

#### Step 3: Update Context Length (if needed)

```bash
# File: start_vllm_qwen.sh
# Line 26: Adjust max_model_len

# For Llama-3 (8K context):
--max-model-len 8192 \

# For Llama-3.1 (128K context):
--max-model-len 128000 \
```

#### Step 4: Update Assignments

```yaml
# File: configs/assignments/default.yaml

assignments:
  - agent:
      - llama3-8b-instruct-vllm  # New agent name
    task:
      - medagentbench-std
```

#### Step 5: Add Concurrency Setting

```yaml
# File: configs/assignments/default.yaml
# Add to concurrency.agent section

concurrency:
  agent:
    llama3-8b-instruct-vllm: 5
```

#### Step 6: Restart and Run

```bash
# Stop old vLLM server (Ctrl+C)
# Start new one
./start_vllm_qwen.sh 3,4 8097 2

# Verify model loaded
curl http://localhost:8097/v1/models

# Run benchmark
python -m src.assigner
```

---

## Step-by-Step: EffGen Approach

### Example: Switch to Mistral-7B-Instruct

#### Step 1: Create New EffGen Config

```bash
# Copy existing config
cp configs/agents/effgen-agent.yaml configs/agents/effgen-mistral.yaml
```

#### Step 2: Update Model Name

```yaml
# File: configs/agents/effgen-mistral.yaml
# Line 3: Change model_name

parameters:
  model_name: "mistralai/Mistral-7B-Instruct-v0.2"  # Changed
  engine: "vllm"
  
  # GPU Configuration (adjust as needed)
  gpu_devices: [3, 4]
  tensor_parallel_size: 2
  
  # Model Configuration
  max_model_len: 8192  # Mistral has 8K context (changed from 32768)
  gpu_memory_utilization: 0.9
  trust_remote_code: false  # Mistral doesn't need this (changed from true)
  quantization: null
  
  # Generation Parameters
  temperature: 0
  max_tokens: 2048
  
  # Agent Configuration
  system_prompt: "You are a helpful medical assistant."
  tools: []
```

#### Step 3: Add to API Agents

```yaml
# File: configs/agents/api_agents.yaml
# Add new agent entry

mistral-7b-instruct-effgen:
    import: "./effgen-mistral.yaml"
    parameters:
        name: "mistral-7b-instruct-effgen"
        model_name: "mistralai/Mistral-7B-Instruct-v0.2"
```

#### Step 4: Update Assignments

```yaml
# File: configs/assignments/default.yaml

concurrency:
  agent:
    mistral-7b-instruct-effgen: 5

assignments:
  - agent:
      - mistral-7b-instruct-effgen
    task:
      - medagentbench-std
```

#### Step 5: Test and Run

```bash
# Test agent
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent mistral-7b-instruct-effgen

# Run benchmark
python -m src.start_task -a  # Terminal 1
python -m src.assigner       # Terminal 2
```

---

## Model-Specific Settings

### Popular Models Configuration

#### Llama-3-8B-Instruct
```yaml
model_name: "meta-llama/Llama-3-8B-Instruct"
max_model_len: 8192
trust_remote_code: false
tensor_parallel_size: 1  # Single GPU sufficient
```

#### Llama-3.1-70B-Instruct
```yaml
model_name: "meta-llama/Meta-Llama-3.1-70B-Instruct"
max_model_len: 128000
trust_remote_code: false
tensor_parallel_size: 4  # Need 4 GPUs
gpu_devices: [0, 1, 2, 3]
quantization: "4bit"  # Recommended for 70B
```

#### Mistral-7B-Instruct
```yaml
model_name: "mistralai/Mistral-7B-Instruct-v0.2"
max_model_len: 8192
trust_remote_code: false
tensor_parallel_size: 1
```

#### Mixtral-8x7B-Instruct
```yaml
model_name: "mistralai/Mixtral-8x7B-Instruct-v0.1"
max_model_len: 32768
trust_remote_code: false
tensor_parallel_size: 2  # Need 2 GPUs
gpu_devices: [0, 1]
```

#### Qwen2.5-14B-Instruct
```yaml
model_name: "Qwen/Qwen2.5-14B-Instruct"
max_model_len: 32768
trust_remote_code: true
tensor_parallel_size: 2
gpu_devices: [0, 1]
```

#### Phi-3-Mini-4K
```yaml
model_name: "microsoft/Phi-3-mini-4k-instruct"
max_model_len: 4096
trust_remote_code: true
tensor_parallel_size: 1
```

#### Gemma-2-9B
```yaml
model_name: "google/gemma-2-9b-it"
max_model_len: 8192
trust_remote_code: false
tensor_parallel_size: 1
```

---

## GPU Requirements by Model Size

| Model Size | VRAM Needed (Full) | VRAM Needed (4-bit) | GPUs Recommended |
|------------|-------------------|---------------------|------------------|
| 1-3B | 4-8 GB | 2-4 GB | 1 |
| 7-8B | 14-16 GB | 6-8 GB | 1 |
| 13-14B | 26-28 GB | 10-12 GB | 2 |
| 30-34B | 60-70 GB | 20-25 GB | 2-4 |
| 70B+ | 140+ GB | 40-50 GB | 4-8 |

### Calculating GPU Requirements

**Formula (4-bit quantization):**
```
VRAM ≈ (Model_Parameters * 0.5 bytes) + 2GB overhead
```

**Examples:**
- 7B model: (7 * 0.5) + 2 = ~5.5 GB
- 13B model: (13 * 0.5) + 2 = ~8.5 GB
- 70B model: (70 * 0.5) + 2 = ~37 GB

---

## Context Length by Model

| Model | Default Context | Max Supported |
|-------|----------------|---------------|
| Llama-3 | 8,192 | 8,192 |
| Llama-3.1 | 128,000 | 128,000 |
| Mistral-7B | 8,192 | 32,768* |
| Mixtral-8x7B | 32,768 | 32,768 |
| Qwen2.5 | 32,768 | 131,072 |
| Gemma-2 | 8,192 | 8,192 |
| Phi-3 | 4,096 | 128,000* |

*With RoPE scaling or sliding window attention

---

## Common Issues When Switching Models

### Issue 1: Model Download Fails

**Error**: `HFValidationError` or `Repository not found`

**Solutions:**
```bash
# For gated models (Llama, Gemma), login first:
huggingface-cli login

# For private models, check you have access
# Visit: https://huggingface.co/[model-name]
```

### Issue 2: Trust Remote Code Error

**Error**: `ValueError: trust_remote_code is required`

**Solution:**
```yaml
# Add to config:
trust_remote_code: true
```

Or in start script:
```bash
--trust-remote-code
```

### Issue 3: Out of Memory

**Error**: `CUDA out of memory`

**Solutions:**

1. **Enable quantization:**
   ```yaml
   quantization: "4bit"
   ```

2. **Reduce context length:**
   ```yaml
   max_model_len: 4096  # Instead of 32768
   ```

3. **Use more GPUs:**
   ```bash
   ./start_vllm_qwen.sh 0,1,2,3 8097 4
   ```

4. **Lower memory utilization:**
   ```yaml
   gpu_memory_utilization: 0.8
   ```

### Issue 4: Model Architecture Not Supported

**Error**: `NotImplementedError: Architecture X is not supported`

**Solution**: Check vLLM supported models:
```bash
# List supported architectures
python -c "from vllm import ModelRegistry; print(ModelRegistry.get_supported_archs())"
```

If not supported, use EffGen with `engine: "transformers"` instead.

### Issue 5: Different Chat Template

**Error**: Wrong response format or parsing errors

**Solution**: Some models use different chat templates. You may need to adjust the system prompt or formatting.

---

## Testing Checklist

After switching models, test the following:

### 1. Model Loads Successfully
```bash
# For vLLM API:
curl http://localhost:8097/v1/models

# For EffGen:
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent [your-agent-name]
```

### 2. Single Query Works
```bash
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent [your-agent-name]
```

### 3. Context Length is Correct
Check vLLM logs or test with a long prompt.

### 4. GPU Memory is Acceptable
```bash
nvidia-smi
# Should not be at 100% or getting OOM errors
```

### 5. Small Benchmark Run
```bash
# Edit default.yaml to use only 5 samples for testing
# Then run full benchmark
```

---

## Full Example: Adding Llama-3.1-70B

### For vLLM API:

```bash
# 1. Create new startup script
cp start_vllm_qwen.sh start_vllm_llama70b.sh

# 2. Edit start_vllm_llama70b.sh
MODEL="meta-llama/Meta-Llama-3.1-70B-Instruct"
# Change line with --max-model-len:
--max-model-len 128000 \
# Add quantization:
--quantization "4bit" \
```

```yaml
# 3. Add to configs/agents/api_agents.yaml
llama3.1-70b-instruct-vllm:
    import: "./vllm-chat.yaml"
    parameters:
        name: "llama3.1-70b-instruct-vllm"
        body:
            model: "meta-llama/Meta-Llama-3.1-70B-Instruct"
```

```yaml
# 4. Add to configs/assignments/default.yaml
concurrency:
  agent:
    llama3.1-70b-instruct-vllm: 2  # Fewer concurrent due to size

assignments:
  - agent:
      - llama3.1-70b-instruct-vllm
```

```bash
# 5. Run with 4 GPUs
./start_vllm_llama70b.sh 0,1,2,3 8097 4
```

### For EffGen:

```bash
# 1. Create config
cp configs/agents/effgen-agent.yaml configs/agents/effgen-llama70b.yaml
```

```yaml
# 2. Edit configs/agents/effgen-llama70b.yaml
parameters:
  model_name: "meta-llama/Meta-Llama-3.1-70B-Instruct"
  engine: "vllm"
  gpu_devices: [0, 1, 2, 3]
  tensor_parallel_size: 4
  max_model_len: 128000
  quantization: "4bit"
  trust_remote_code: false
```

```yaml
# 3. Add to configs/agents/api_agents.yaml
llama3.1-70b-instruct-effgen:
    import: "./effgen-llama70b.yaml"
    parameters:
        name: "llama3.1-70b-instruct-effgen"
```

```yaml
# 4. Update configs/assignments/default.yaml
concurrency:
  agent:
    llama3.1-70b-instruct-effgen: 2

assignments:
  - agent:
      - llama3.1-70b-instruct-effgen
```

---

## Quick Reference: Files to Edit

### For ANY Model Switch (vLLM API):
1. `start_vllm_qwen.sh` - Line 8 (MODEL)
2. `start_vllm_qwen.sh` - Line 28 (max_model_len, if needed)
3. `configs/agents/api_agents.yaml` - Add new agent entry
4. `configs/assignments/default.yaml` - Update agent name

### For ANY Model Switch (EffGen):
1. `configs/agents/effgen-agent.yaml` - Line 3 (model_name)
2. `configs/agents/effgen-agent.yaml` - Line 13 (max_model_len)
3. `configs/agents/effgen-agent.yaml` - Line 16 (trust_remote_code)
4. `configs/agents/api_agents.yaml` - Add new agent entry
5. `configs/assignments/default.yaml` - Update agent name

---

## Summary

**Minimum changes needed:**
1. Update model name (1 line)
2. Update max_model_len if different (1 line)
3. Add agent entry to api_agents.yaml (3-5 lines)
4. Update agent name in default.yaml (1 line)

**Total: ~6-8 lines across 3-4 files**

Most of the time, you can keep multiple model configurations and just switch between them by changing the agent name in `default.yaml`!
