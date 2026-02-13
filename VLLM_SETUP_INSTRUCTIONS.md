# Running MedAgentBench with vLLM (Qwen2.5-7B-Instruct)

This guide explains how to run MedAgentBench using vLLM-deployed models instead of or in addition to GPT-4o.

## Prerequisites

1. **FHIR Server Running**: Ensure your Docker container with the FHIR server is running on `localhost:8080`
   ```bash
   docker ps | grep medagentbench_fhir
   ```
   
2. **vLLM Installed**: Install vLLM if not already installed
   ```bash
   pip install vllm
   ```

## Step 1: Start vLLM Server with Qwen2.5-7B-Instruct

Start the vLLM server with OpenAI-compatible API on port 8000:

```bash
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-7B-Instruct \
    --port 8000 \
    --host 0.0.0.0 \
    --tensor-parallel-size 1 \
    --dtype auto \
    --max-model-len 4096
```

### Alternative: Using vLLM with GPU specifications

If you want to specify GPU usage or other parameters:

```bash
CUDA_VISIBLE_DEVICES=0 python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-7B-Instruct \
    --port 8000 \
    --host 0.0.0.0 \
    --tensor-parallel-size 1 \
    --dtype auto \
    --max-model-len 4096 \
    --gpu-memory-utilization 0.9
```

### Verify vLLM Server is Running

Wait for the server to start (you should see "Application startup complete"). Then test it:

```bash
curl http://localhost:8000/v1/models
```

You should see output listing the model:
```json
{
  "object": "list",
  "data": [
    {
      "id": "Qwen/Qwen2.5-7B-Instruct",
      "object": "model",
      ...
    }
  ]
}
```

## Step 2: Configure MedAgentBench

The configuration files have already been created:

1. **`configs/agents/vllm-chat.yaml`**: Base configuration for vLLM endpoint
2. **`configs/agents/api_agents.yaml`**: Added `qwen2.5-7b-instruct-vllm` agent
3. **`configs/assignments/default.yaml`**: Added concurrency settings for the vLLM agent

### Optional: Modify vLLM Server URL

If your vLLM server is running on a different host/port, edit `configs/agents/vllm-chat.yaml`:

```yaml
module: src.client.agents.HTTPAgent
parameters:
  url: http://YOUR_HOST:YOUR_PORT/v1/chat/completions  # Change this line
  headers:
    Content-Type: application/json
  body:
    temperature: 0
    max_tokens: 2048
  prompter:
    name: role_content_dict
    args:
      agent_role: assistant
  return_format: "{response[choices][0][message][content]}"
```

## Step 3: Test the Agent Configuration

Before running the full benchmark, test if the vLLM agent is configured correctly:

```bash
conda activate medagentbench
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent qwen2.5-7b-instruct-vllm
```

You should see a response from the model if everything is configured correctly.

## Step 4: Configure Which Models to Run

Edit `configs/assignments/default.yaml` to specify which agents to test:

### Option A: Run Only vLLM (Qwen2.5-7B-Instruct)

```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-vllm
    task:
      - medagentbench-std
```

### Option B: Run Both GPT-4o and vLLM (Compare Results)

```yaml
assignments:
  - agent:
      - gpt-4o-mini
      - qwen2.5-7b-instruct-vllm
    task:
      - medagentbench-std
```

**Note**: Make sure to uncomment/comment the appropriate lines in the `assignments` section.

## Step 5: Start the Task Server

The task server needs to be running to handle the benchmark tasks:

```bash
python -m src.start_task -a
```

Wait for approximately 1 minute until you see ".... 200 OK" messages indicating the task workers are ready.

## Step 6: Run the Benchmark

In a **new terminal** (keep the task server running):

```bash
conda activate medagentbench
python -m src.assigner
```

The benchmark will now run using the configured agents (vLLM and/or GPT-4o).

## Step 7: Retrieve Results

Results will be saved to:

### For vLLM Model:
```
outputs/MedAgentBenchv1/qwen2.5-7b-instruct-vllm/medagentbench-std/overall.json
```

### For GPT-4o-mini (if running both):
```
outputs/MedAgentBenchv1/gpt-4o-mini/medagentbench-std/overall.json
```

### View Results:

```bash
cat outputs/MedAgentBenchv1/qwen2.5-7b-instruct-vllm/medagentbench-std/overall.json
```

## Troubleshooting

### Issue 1: Connection Refused to vLLM Server

**Error**: `Connection refused to http://localhost:8000`

**Solution**: 
- Ensure vLLM server is running: `curl http://localhost:8000/v1/models`
- Check if port 8000 is available: `lsof -i :8000`
- Try restarting the vLLM server

### Issue 2: CUDA Out of Memory

**Error**: `CUDA out of memory`

**Solution**:
- Reduce `--max-model-len` parameter when starting vLLM
- Use `--gpu-memory-utilization 0.8` (default is 0.9)
- Reduce the batch size or use tensor parallelism across multiple GPUs

### Issue 3: Model Not Found

**Error**: Model `Qwen/Qwen2.5-7B-Instruct` not found

**Solution**:
- The model will be downloaded on first run. Ensure you have:
  - Internet connection
  - Sufficient disk space (~15GB for Qwen2.5-7B)
  - Hugging Face access token if needed: `huggingface-cli login`

### Issue 4: Slow Response from vLLM

**Solution**:
- Ensure you're using a GPU: Check with `nvidia-smi`
- Increase `--tensor-parallel-size` if you have multiple GPUs
- Adjust `--gpu-memory-utilization` for better performance

## Using Different vLLM Models

To use a different model (e.g., Llama-3-8B, Mistral-7B):

1. **Edit `configs/agents/api_agents.yaml`**:
   ```yaml
   my-custom-model-vllm:
       import: "./vllm-chat.yaml"
       parameters:
           name: "my-custom-model-vllm"
           body:
               model: "meta-llama/Llama-3-8B-Instruct"  # Change model here
   ```

2. **Start vLLM with the new model**:
   ```bash
   python -m vllm.entrypoints.openai.api_server \
       --model meta-llama/Llama-3-8B-Instruct \
       --port 8000
   ```

3. **Add to `configs/assignments/default.yaml`**:
   ```yaml
   concurrency:
     agent:
       my-custom-model-vllm: 5
   
   assignments:
     - agent:
         - my-custom-model-vllm
       task:
         - medagentbench-std
   ```

## Running Multiple vLLM Models

To run multiple vLLM models simultaneously, start each on a different port:

```bash
# Terminal 1: Qwen2.5-7B on port 8000
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-7B-Instruct \
    --port 8000

# Terminal 2: Another model on port 8001
python -m vllm.entrypoints.openai.api_server \
    --model meta-llama/Llama-3-8B-Instruct \
    --port 8001
```

Then create separate config files (`vllm-chat-8001.yaml`) pointing to different ports.

## Performance Tips

1. **Concurrency**: Adjust the concurrency value in `default.yaml` based on your GPU memory:
   - For 7B models: 5-10 concurrent requests
   - For 13B+ models: 1-3 concurrent requests

2. **Max Tokens**: Adjust `max_tokens` in `vllm-chat.yaml` based on your needs:
   - Longer responses = higher memory usage
   - Recommended: 2048-4096 for medical tasks

3. **Temperature**: Set to 0 for deterministic outputs (good for benchmarking)

## Clean Shutdown

When finished:

1. Stop the assigner (Ctrl+C)
2. Stop the task server (Ctrl+C)
3. Stop the vLLM server (Ctrl+C)
4. Stop the Docker FHIR server:
   ```bash
   docker stop medagentbench_fhir
   ```

## Summary of All Running Services

For a complete MedAgentBench run with vLLM, you need:

1. **FHIR Server**: Docker container on port 8080
2. **vLLM Server**: OpenAI-compatible API on port 8000
3. **Task Server**: MedAgentBench task workers on ports 5000-5015
4. **Assigner**: MedAgentBench main process

All services should be running before starting the benchmark.
