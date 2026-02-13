# Running MedAgentBench with EffGen Framework (Qwen2.5-7B-Instruct)

This guide explains how to run MedAgentBench using the effgen agentic framework instead of raw vLLM API or OpenAI API.

## What is EffGen?

EffGen is an agentic framework that provides:
- **Native model loading** via Transformers or vLLM (no separate server needed)
- **Built-in tool support** (code execution, web search, etc.)
- **Memory management** for long conversations
- **GPU optimization** and automatic batching
- **Sub-agent orchestration** for complex tasks

## Key Differences: EffGen vs vLLM HTTP agent

| Feature | vLLM HTTP agent (qwen2.5-7b-instruct-vllm) | EffGen (qwen2.5-7b-instruct-effgen) |
|---------|------------------------------------------|--------------------------------------|
| Server | Requires separate vLLM server (`start_vllm_qwen.sh` on port 8097) | No server; model loaded **in the assigner process** |
| Where model runs | In the vLLM server process | In the same process as the assigner |
| Install | Assigner needs no vLLM; server runs vLLM | `pip install effgen` (transformers) or `pip install effgen[vllm]` (vLLM backend) |
| Terminals | 3 (task server + vLLM server + assigner) | 2 (task server + assigner) |

**EffGen does not use `start_vllm_qwen.sh`.** That script is for the HTTP agent only. EffGen can use either the **transformers** backend (default, no vLLM install) or the **vLLM** backend (set `engine: "vllm"` and install `effgen[vllm]`) to load the model in-process.

## Prerequisites

1. **FHIR Server Running**: Ensure your Docker container is running on `localhost:8080`
   ```bash
   docker ps | grep medagentbench_fhir
   ```

2. **EffGen Installed**: Install effgen if not already installed
   ```bash
   pip install effgen
   ```
   
   Or if you have a local clone:
   ```bash
   cd /data/wang/junh/githubs/effGen
   pip install -e .
   ```

3. **GPU Available**: Check GPU availability
   ```bash
   nvidia-smi
   ```

## Setup Instructions

### Step 1: Install EffGen (if not already installed)

```bash
conda activate medagentbench
pip install effgen
```

### Step 2: Configure GPU and engine

Edit `configs/agents/effgen-agent.yaml`:

- **Default (`engine: "transformers"`)**: Works with just `pip install effgen`. No vLLM required. Uses HuggingFace Transformers in the assigner process.
- **Optional (`engine: "vllm"`)**: Faster inference; requires `pip install effgen[vllm]`. Still loads the model in the assigner process (no separate vLLM server).

```yaml
parameters:
  model_name: "Qwen/Qwen2.5-7B-Instruct"
  engine: "transformers"   # or "vllm" if you pip install effgen[vllm]
  
  # GPU Configuration (gpu_devices/tensor_parallel_size used when engine is vllm)
  gpu_devices: [3, 4]  # Change these to your available GPUs
  tensor_parallel_size: 2  # Set to 1 for single GPU, 2 for two GPUs, etc.
  
  # Model Configuration
  max_model_len: 32768
  temperature: 0
  max_tokens: 2048
```

**GPU Configuration Examples:**

```yaml
# Single GPU (GPU 0)
gpu_devices: [0]
tensor_parallel_size: 1

# Single GPU (GPU 3)
gpu_devices: [3]
tensor_parallel_size: 1

# Two GPUs (GPUs 3 and 4) with tensor parallelism
gpu_devices: [3, 4]
tensor_parallel_size: 2
```

### Step 3: Configure Which Agent to Run

Edit `configs/assignments/default.yaml`:

#### Option A: Run Only EffGen Agent

```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-effgen
    task:
      - medagentbench-std
```

#### Option B: Compare EffGen vs vLLM API

```yaml
assignments:
  - agent:
      - qwen2.5-7b-instruct-vllm
      - qwen2.5-7b-instruct-effgen
    task:
      - medagentbench-std
```

**Note**: If you run both, you'll need the vLLM server running on port 8097 for the vllm agent.

### Step 4: Test the Agent Configuration

Before running the full benchmark, test if the EffGen agent works:

```bash
conda activate medagentbench
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent qwen2.5-7b-instruct-effgen
```

You should see:
```
Loading EffGen agent with model: Qwen/Qwen2.5-7B-Instruct
  Engine: vllm
  Max model length: 32768
  Temperature: 0
✓ Model loaded successfully
✓ EffGen agent initialized
```

### Step 5: Start the Task Server

```bash
python -m src.start_task -a
```

Wait ~1 minute until you see "200 OK" messages.

### Step 6: Run the Benchmark

In a **new terminal**:

```bash
conda activate medagentbench
python -m src.assigner
```

The benchmark will now run using the EffGen agent with local model inference.

### Step 7: Retrieve Results

Results will be saved to:

```
outputs/MedAgentBenchv1/qwen2.5-7b-instruct-effgen/medagentbench-std/overall.json
```

View results:
```bash
cat outputs/MedAgentBenchv1/qwen2.5-7b-instruct-effgen/medagentbench-std/overall.json
```

## Advantages of Using EffGen

### 1. No Separate Server Needed

**vLLM API approach:**
- Terminal 1: Run vLLM server
- Terminal 2: Run task server
- Terminal 3: Run assigner

**EffGen approach:**
- Terminal 1: Run task server
- Terminal 2: Run assigner

### 2. Lower Latency

- **vLLM API**: HTTP request → vLLM server → HTTP response (~10-50ms overhead)
- **EffGen**: Direct Python function call (~0ms overhead)

### 3. Better Resource Management

EffGen automatically:
- Manages GPU memory efficiently
- Handles model loading/unloading
- Batches concurrent requests
- Caches model weights

### 4. Extensibility (Future)

EffGen agents can easily be extended with:
- Custom tools (e.g., FHIR API tools)
- Memory systems
- Sub-agents for complex tasks
- Retrieval-augmented generation (RAG)

## Advanced Configuration

### Using a Different Model

Edit `configs/agents/effgen-agent.yaml`:

```yaml
parameters:
  model_name: "meta-llama/Llama-3-8B-Instruct"  # Change model here
  # ... rest stays the same
```

Or create a new agent config:

```bash
cp configs/agents/effgen-agent.yaml configs/agents/effgen-llama3.yaml
```

Then edit the new file and add to `api_agents.yaml`:

```yaml
llama3-8b-instruct-effgen:
    import: "./effgen-llama3.yaml"
    parameters:
        name: "llama3-8b-instruct-effgen"
        model_name: "meta-llama/Llama-3-8B-Instruct"
```

### Using Transformers Instead of vLLM

For smaller models or debugging, you can use the Transformers engine:

```yaml
parameters:
  engine: "transformers"  # Change from "vllm"
  quantization: "4bit"    # Use 4-bit quantization
  gpu_devices: [0]        # Single GPU only for transformers
```

**Note**: Transformers is slower than vLLM but uses less GPU memory.

### Adding Quantization

To use less GPU memory, enable 4-bit or 8-bit quantization:

```yaml
parameters:
  quantization: "4bit"  # Options: null, "4bit", "8bit"
```

### Adjusting Temperature

Match different API models:

```yaml
# For deterministic outputs (like GPT-4o-mini default)
temperature: 0

# For more creative outputs
temperature: 0.7

# For diverse outputs
temperature: 1.0
```

### Custom System Prompt

Customize the agent's behavior:

```yaml
parameters:
  system_prompt: "You are an expert medical AI assistant specializing in EHR analysis. You have access to patient records via FHIR API. Always verify information before providing recommendations."
```

## Troubleshooting

### Issue 1: Import Error - Module 'effgen' not found

**Error**: `ModuleNotFoundError: No module named 'effgen'`

**Solution**:
```bash
conda activate medagentbench
pip install effgen
# Or if using local clone:
cd /data/wang/junh/githubs/effGen
pip install -e .
```

### Issue 2: CUDA Out of Memory

**Error**: `torch.cuda.OutOfMemoryError: CUDA out of memory`

**Solutions**:

1. **Enable quantization**:
   ```yaml
   quantization: "4bit"
   ```

2. **Reduce max_model_len**:
   ```yaml
   max_model_len: 16384  # Instead of 32768
   ```

3. **Lower GPU memory utilization**:
   ```yaml
   gpu_memory_utilization: 0.8  # Instead of 0.9
   ```

4. **Use single GPU** (if using tensor parallelism):
   ```yaml
   gpu_devices: [3]
   tensor_parallel_size: 1
   ```

### Issue 3: Qwen2Tokenizer does not exist or is not currently imported

**Error**: `RuntimeError: Transformers model loading failed: Tokenizer class Qwen2Tokenizer does not exist or is not currently imported`

**Cause**: Qwen2/Qwen2.5 models need a recent `transformers` version and `trust_remote_code=True` for the tokenizer.

**Solutions**:

1. **Upgrade transformers** (recommended):
   ```bash
   pip install -U transformers
   ```

2. **Ensure `trust_remote_code: true`** in `configs/agents/effgen-agent.yaml` (it is there by default).

3. **Use the vLLM engine instead** (avoids this tokenizer path):
   - In `configs/agents/effgen-agent.yaml` set `engine: "vllm"`.
   - Install vLLM for effgen: `pip install effgen[vllm]`.

### Issue 4: Model Download Issues

**Error**: Model fails to download from HuggingFace

**Solution**:
```bash
# Login to HuggingFace (if model requires authentication)
huggingface-cli login

# Pre-download the model
python -c "from transformers import AutoTokenizer, AutoModelForCausalLM; AutoTokenizer.from_pretrained('Qwen/Qwen2.5-7B-Instruct'); AutoModelForCausalLM.from_pretrained('Qwen/Qwen2.5-7B-Instruct')"
```

### Issue 5: Slow First Request

**Issue**: First inference takes 30+ seconds

**Explanation**: This is normal - the model needs to:
1. Load weights from disk
2. Move to GPU
3. Compile CUDA kernels (first time)

Subsequent requests will be fast (~1-2 seconds).

### Issue 6: Agent Test Hangs

**Error**: Agent test seems frozen

**Solution**: 
- Be patient - first load can take 1-5 minutes depending on model size
- Check GPU memory: `nvidia-smi`
- Check if model is downloading: `du -sh ~/.cache/huggingface/`

## Performance Comparison

Expected performance on MedAgentBench (126 samples):

| Method | Setup Time | Per-Sample Time | Total Time | GPU Memory |
|--------|------------|-----------------|------------|------------|
| GPT-4o-mini API | ~0 min | ~3-5 sec | ~10-15 min | 0 GB |
| vLLM API (8097) | ~2 min | ~2-3 sec | ~8-12 min | ~8 GB |
| EffGen (vLLM) | ~3 min* | ~1-2 sec | ~5-10 min | ~8 GB |
| EffGen (Transformers) | ~2 min* | ~5-8 sec | ~15-20 min | ~6 GB |

*First model load only

## File Structure

Files created for EffGen integration:

```
MedAgentBench/
├── configs/
│   └── agents/
│       ├── effgen-agent.yaml          # EffGen agent configuration
│       └── api_agents.yaml            # Updated with effgen agent
├── src/
│   └── client/
│       └── agents/
│           ├── effgen_agent.py        # EffGen adapter implementation
│           └── __init__.py            # Updated imports
└── EFFGEN_SETUP_INSTRUCTIONS.md       # This file
```

## Comparison with vLLM API Approach

### Similarities
- ✓ Both use the same Qwen2.5-7B-Instruct model
- ✓ Both support tensor parallelism across multiple GPUs
- ✓ Both achieve similar generation quality
- ✓ Both use the same temperature and max_tokens settings

### Differences

| Aspect | vLLM API | EffGen |
|--------|----------|---------|
| **Architecture** | Separate server process | Integrated in Python process |
| **Communication** | HTTP requests | Direct function calls |
| **Startup** | Start server manually | Auto-loads on first use |
| **Port Management** | Need to manage port 8097 | No ports needed |
| **Debugging** | Check server logs + client logs | Single process logs |
| **Concurrency** | Server handles batching | Agent handles batching |
| **Memory** | Server keeps model loaded | Can unload between runs |

## When to Use Each Approach

### Use vLLM API when:
- ✓ You want to share one model server across multiple applications
- ✓ You need OpenAI-compatible API
- ✓ You're deploying as a microservice
- ✓ You want to use different clients (curl, JavaScript, etc.)

### Use EffGen when:
- ✓ You want simpler setup (no separate server)
- ✓ You need lower latency
- ✓ You want to add tools/RAG/memory later
- ✓ You're running benchmarks or research experiments
- ✓ You want better Python integration

## Next Steps

After successfully running MedAgentBench with EffGen:

1. **Add Custom Tools**: Extend the agent with FHIR-specific tools
2. **Enable Memory**: Use effgen's memory system for better conversation handling
3. **Try Different Models**: Test Llama-3, Mistral, or other models
4. **Optimize Performance**: Experiment with quantization and batch sizes
5. **Compare Results**: Run both vLLM API and EffGen agents to compare

## Summary

EffGen provides a **simpler, faster, and more integrated** approach to using local LLMs with MedAgentBench compared to the vLLM API approach. It's ideal for research and benchmarking scenarios where you want maximum control and minimum setup overhead.

**Key Advantages:**
- 🚀 No separate server needed
- ⚡ Lower latency (no HTTP overhead)
- 🛠️ Extensible with tools and memory
- 🔧 Easier debugging (single process)
- 📊 Better resource management

For production deployments where you need to serve multiple clients or applications, the vLLM API approach may still be preferable.
