# Quick Start: MedAgentBench with vLLM

## One-Command Setup

### Step 1: Start FHIR Server (if not already running)
```bash
docker run -d --name medagentbench_fhir -p 127.0.0.1:8080:8080 medagentbench
```

### Step 2: Start vLLM Server
```bash
# Option 1: Using the provided script
./start_vllm_qwen.sh

# Option 2: Custom GPU/Port
./start_vllm_qwen.sh 0 8000  # GPU 0, Port 8000

# Option 3: Manual command
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-7B-Instruct \
    --port 8000 \
    --host 0.0.0.0
```

Wait until you see: `Application startup complete`

### Step 3: Test vLLM (in new terminal)
```bash
curl http://localhost:8000/v1/models
```

### Step 4: Test Agent Config
```bash
conda activate medagentbench
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent qwen2.5-7b-instruct-vllm
```

### Step 5: Start Task Server (in new terminal)
```bash
conda activate medagentbench
python -m src.start_task -a
```

Wait ~1 minute until you see "200 OK" messages.

### Step 6: Run Benchmark (in new terminal)
```bash
conda activate medagentbench
python -m src.assigner
```

### Step 7: View Results
```bash
cat outputs/MedAgentBenchv1/qwen2.5-7b-instruct-vllm/medagentbench-std/overall.json
```

## Configuration Quick Reference

### To run only vLLM:
Edit `configs/assignments/default.yaml`:
```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-vllm
    task:
      - medagentbench-std
```

### To compare GPT-4o and vLLM:
```yaml
assignments:
  - agent:
      - gpt-4o-mini
      - qwen2.5-7b-instruct-vllm
    task:
      - medagentbench-std
```

## Common Issues

| Issue | Solution |
|-------|----------|
| Port 8000 in use | Use different port: `./start_vllm_qwen.sh 0 8001` and update `configs/agents/vllm-chat.yaml` |
| CUDA OOM | Reduce `--max-model-len 2048` or use `--gpu-memory-utilization 0.8` |
| Connection refused | Ensure vLLM is running: `curl http://localhost:8000/v1/models` |
| Port 5000 in use (Mac) | See README.md for Mac OS port freeing instructions |

## Terminal Layout

Recommended setup with 4 terminals:

1. **Terminal 1**: vLLM Server (`./start_vllm_qwen.sh`)
2. **Terminal 2**: Task Server (`python -m src.start_task -a`)
3. **Terminal 3**: Assigner (`python -m src.assigner`)
4. **Terminal 4**: Monitoring/Testing

## Files Created

- `configs/agents/vllm-chat.yaml` - vLLM endpoint configuration
- `configs/agents/api_agents.yaml` - Updated with qwen2.5-7b-instruct-vllm
- `configs/assignments/default.yaml` - Updated with vLLM concurrency
- `start_vllm_qwen.sh` - Convenience script to start vLLM
- `VLLM_SETUP_INSTRUCTIONS.md` - Detailed instructions (this file)

## Need Help?

See `VLLM_SETUP_INSTRUCTIONS.md` for detailed troubleshooting and advanced configuration.
