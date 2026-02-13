# Quick Start: MedAgentBench with EffGen

## Option A: EffGen host (recommended, avoids tokenizer issues)

Run the model in a **separate process** (like vLLM). No model loading in the assigner.

**1. Install and start EffGen server (transformers only, no vLLM)**
```bash
conda activate medagentbench
pip install effgen fastapi uvicorn
cd /data/wang/junh/githubs/MedAgentBench
chmod +x start_effgen_qwen.sh
./start_effgen_qwen.sh 3,4 8098
# GPU_IDS=3,4  PORT=8098; wait until server is ready
```

**2. Start task server (Docker etc.)**
```bash
python -m src.start_task -a
```

**3. Use the EffGen host agent and run assigner**
In `configs/assignments/default.yaml` set:
```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-effgen-host
    task:
      - medagentbench-std
```
Then: `python -m src.assigner`

The agent `qwen2.5-7b-instruct-effgen-host` talks to the server at `http://localhost:8098/v1/chat/completions` (default port; change in `configs/agents/effgen-chat.yaml` if you use another port in the script).

---

## Option B: In-process EffGen agent

EffGen loads the model **inside the assigner process**. For Qwen with `engine: "transformers"` you may hit tokenizer/trust_remote_code issues; use Option A or `engine: "vllm"` with `pip install effgen[vllm]`.

## Minimal Setup (3 Steps) for Option B

### Step 1: Install EffGen
```bash
conda activate medagentbench
pip install effgen
```
Default config uses `engine: "transformers"` (no vLLM required). For faster inference, set `engine: "vllm"` in the config and run `pip install effgen[vllm]`.

### Step 2: Configure GPU
Edit `configs/agents/effgen-agent.yaml`:
```yaml
parameters:
  gpu_devices: [3, 4]  # Change to your GPUs
  tensor_parallel_size: 2  # 1 for single GPU, 2 for two GPUs
```

### Step 3: Select Agent
Edit `configs/assignments/default.yaml`:
```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-effgen  # Use EffGen
    task:
      - medagentbench-std
```

## Run Benchmark (2 Terminals)

### Terminal 1: Start Task Server
```bash
conda activate medagentbench
cd /data/wang/junh/githubs/MedAgentBench
python -m src.start_task -a
# Wait for "200 OK" messages (~1 minute)
```

### Terminal 2: Run Assigner
```bash
conda activate medagentbench
cd /data/wang/junh/githubs/MedAgentBench
python -m src.assigner
```

**First run will take 2-3 minutes to load the model, then it will be fast!**

## View Results
```bash
cat outputs/MedAgentBenchv1/qwen2.5-7b-instruct-effgen/medagentbench-std/overall.json
```

## Test Before Running Full Benchmark
```bash
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent qwen2.5-7b-instruct-effgen
```

## Key Differences: EffGen vs vLLM HTTP agent

| EffGen | vLLM HTTP agent (qwen2.5-7b-instruct-vllm) |
|--------|--------------------------------------------|
| 2 terminals (task server + assigner) | 3 terminals (task server + vLLM server + assigner) |
| Model loaded in assigner process | vLLM server runs separately (e.g. `start_vllm_qwen.sh`) |
| No `start_vllm_qwen.sh` | Requires vLLM server on port 8097 |
| Backend: `transformers` (default) or `vllm` (needs `pip install effgen[vllm]`) | Assigner only needs HTTP; vLLM runs in the server process |

## Advantages

✅ **Simpler**: No separate vLLM server needed  
✅ **Faster**: Direct function calls (no HTTP overhead)  
✅ **Integrated**: Model loads automatically when needed  
✅ **Flexible**: Easy to add tools, memory, RAG later  

## Common Issues

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: effgen` | `pip install effgen` |
| `vLLM is not installed` (when using `engine: "vllm"`) | Use `engine: "transformers"` (default, no extra deps) or run `pip install effgen[vllm]` |
| `Qwen2Tokenizer does not exist or is not currently imported` | Qwen2 needs a recent `transformers` and `trust_remote_code: true`. Run: `pip install -U transformers` and ensure `trust_remote_code: true` in `configs/agents/effgen-agent.yaml`. If it still fails, use `engine: "vllm"` with `pip install effgen[vllm]` instead. |
| `CUDA out of memory` | Set `quantization: "4bit"` in config (transformers) or reduce `gpu_memory_utilization` (vllm) |
| First request slow | Normal - model loading (1-3 min) |
| Port 5000 in use (Mac) | See main README.md |

## Files Overview

- `configs/agents/effgen-agent.yaml` - EffGen configuration
- `src/client/agents/effgen_agent.py` - EffGen adapter
- `EFFGEN_SETUP_INSTRUCTIONS.md` - Detailed guide

## Need Help?

See `EFFGEN_SETUP_INSTRUCTIONS.md` for:
- Detailed explanations
- Advanced configuration
- Troubleshooting guide
- Performance comparisons
- Model selection guide
