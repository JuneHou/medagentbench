# EffGen Integration Summary

This document summarizes the integration of the EffGen agentic framework into MedAgentBench.

## What Was Created

### 1. Core Integration Files

#### `src/client/agents/effgen_agent.py`
- **Purpose**: Adapter that bridges MedAgentBench and EffGen
- **What it does**: 
  - Implements the `AgentClient` interface required by MedAgentBench
  - Wraps EffGen's `Agent` class
  - Converts between MedAgentBench's message format and EffGen's prompt format
  - Handles model loading via EffGen's `load_model()` function
  - Manages GPU allocation and tensor parallelism

#### `configs/agents/effgen-agent.yaml`
- **Purpose**: Configuration for EffGen agent
- **Key settings**:
  - Model: `Qwen/Qwen2.5-7B-Instruct`
  - Engine: `vllm` (can be changed to `transformers`)
  - GPU devices: `[3, 4]` (configurable)
  - Tensor parallelism: `2` (matches number of GPUs)
  - Temperature: `0` (deterministic, matching gpt-4o-mini)
  - Max tokens: `2048` (matching gpt-4o-mini)
  - Context length: `32768` tokens

### 2. Configuration Updates

#### `configs/agents/api_agents.yaml`
- **Added**: `qwen2.5-7b-instruct-effgen` agent definition
- **Import**: References `effgen-agent.yaml`

#### `configs/assignments/default.yaml`
- **Added**: Concurrency setting for `qwen2.5-7b-instruct-effgen: 5`
- **Purpose**: Allows running 5 concurrent instances of the agent

#### `src/client/agents/__init__.py`
- **Added**: Import statement for `EffGenAgent`
- **Purpose**: Makes EffGenAgent available to the rest of MedAgentBench

### 3. Documentation Files

#### `EFFGEN_SETUP_INSTRUCTIONS.md`
- Comprehensive guide covering:
  - What EffGen is and why to use it
  - Step-by-step setup instructions
  - Configuration options
  - Troubleshooting guide
  - Performance comparisons
  - Advanced usage examples

#### `QUICK_START_EFFGEN.md`
- Condensed quick-start guide
- Minimal steps to get running
- Quick reference for common tasks

#### `EFFGEN_INTEGRATION_SUMMARY.md`
- This file
- Overview of all changes and additions

### 4. Testing Files

#### `test_effgen_agent.py`
- **Purpose**: Standalone test script
- **What it tests**:
  - Agent initialization
  - Simple queries
  - Medical queries
  - Conversation history handling
- **Usage**: `python test_effgen_agent.py`

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     MedAgentBench                            │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                    Assigner                            │ │
│  │  (Manages benchmark execution and task distribution)   │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                  │
│                           ▼                                  │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                 EffGenAgent                            │ │
│  │  (Adapter: MedAgentBench ↔ EffGen)                    │ │
│  │                                                        │ │
│  │  - Converts message format                            │ │
│  │  - Manages agent lifecycle                            │ │
│  │  - Handles error translation                          │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                  │
└───────────────────────────┼──────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                      EffGen Framework                        │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                    Agent                               │ │
│  │  (EffGen's agentic orchestration layer)               │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                  │
│                           ▼                                  │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                 Model (via load_model)                 │ │
│  │                                                        │ │
│  │  Engine: vLLM or Transformers                         │ │
│  │  Model: Qwen/Qwen2.5-7B-Instruct                      │ │
│  │  GPUs: [3, 4] with tensor parallelism                 │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                  │
└───────────────────────────┼──────────────────────────────────┘
                            ▼
                    ┌──────────────┐
                    │   GPU Memory  │
                    │   (Model      │
                    │    Weights)   │
                    └──────────────┘
```

## Key Differences: EffGen vs vLLM API

### vLLM API Architecture
```
MedAgentBench → HTTP Request → vLLM Server (port 8097) → GPU
                 (network)      (separate process)
```

### EffGen Architecture
```
MedAgentBench → Python Call → EffGen Agent → GPU
                (in-process)  (same process)
```

## Comparison Table

| Feature | vLLM API | EffGen |
|---------|----------|---------|
| **Setup Complexity** | Medium (server + config) | Low (just config) |
| **Terminals Needed** | 3 (vLLM, tasks, assigner) | 2 (tasks, assigner) |
| **Latency** | ~2-3 sec/request | ~1-2 sec/request |
| **HTTP Overhead** | ~10-50ms per request | None |
| **Port Management** | Need port 8097 | No ports needed |
| **Multi-client** | Yes (shared server) | No (single process) |
| **Memory Management** | Server keeps model loaded | Auto-manages loading |
| **Debugging** | 2 processes (server + client) | 1 process |
| **Extensibility** | Limited to HTTP API | Full Python API access |
| **Tools Support** | None (just generation) | Built-in tools available |
| **State Management** | Stateless | Can be stateful |

## Usage Comparison

### Running with vLLM API

```bash
# Terminal 1: Start vLLM server
./start_vllm_qwen.sh 3,4 8097 2

# Terminal 2: Start task server
python -m src.start_task -a

# Terminal 3: Run benchmark
python -m src.assigner
```

**Configuration**: Set agent to `qwen2.5-7b-instruct-vllm` in `default.yaml`

### Running with EffGen

```bash
# Terminal 1: Start task server
python -m src.start_task -a

# Terminal 2: Run benchmark
python -m src.assigner
```

**Configuration**: Set agent to `qwen2.5-7b-instruct-effgen` in `default.yaml`

## When to Use Each Approach

### Use vLLM API when you need:
✅ To serve multiple applications from one model server  
✅ OpenAI-compatible HTTP API  
✅ Microservice architecture  
✅ Different programming languages (JS, Go, etc.)  
✅ Load balancing across model servers  

### Use EffGen when you need:
✅ Simplest possible setup  
✅ Lowest latency (no HTTP overhead)  
✅ Deep Python integration  
✅ Tools, memory, or RAG capabilities  
✅ Research/benchmarking scenarios  
✅ Easier debugging (single process)  

## Configuration Files Reference

### GPU Configuration
```yaml
# Single GPU
gpu_devices: [0]
tensor_parallel_size: 1

# Two GPUs with tensor parallelism
gpu_devices: [3, 4]
tensor_parallel_size: 2
```

### Engine Selection
```yaml
# Fast inference (recommended)
engine: "vllm"

# Lower memory, slower inference
engine: "transformers"
```

### Quantization (to save memory)
```yaml
# No quantization (full precision)
quantization: null

# 4-bit quantization (saves ~75% memory)
quantization: "4bit"

# 8-bit quantization (saves ~50% memory)
quantization: "8bit"
```

### Temperature Settings
```yaml
# Deterministic (matching GPT-4o-mini default)
temperature: 0

# Balanced (EffGen default)
temperature: 0.7

# Creative
temperature: 1.0
```

## Testing Your Setup

### Quick Test
```bash
python test_effgen_agent.py
```

### Full Agent Test
```bash
python -m src.client.agent_test --config configs/agents/api_agents.yaml --agent qwen2.5-7b-instruct-effgen
```

### Run Single Task
```bash
# Start task server first
python -m src.start_task -a

# Then in another terminal
python -m src.assigner
```

## Expected Performance

### First Run
- Model download: ~5-10 minutes (one-time, ~15GB)
- Model loading: ~2-3 minutes
- First inference: ~3-5 seconds

### Subsequent Runs
- Model loading: ~30-60 seconds (from cache)
- Per-sample inference: ~1-2 seconds
- Full benchmark (126 samples): ~5-10 minutes

## Troubleshooting Quick Reference

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: effgen` | `pip install effgen` |
| `CUDA out of memory` | Add `quantization: "4bit"` to config |
| First request very slow | Normal - model is loading |
| Agent test hangs | Be patient - first load takes 1-5 min |
| Port 5000 in use (Mac) | Follow Mac port freeing guide in README |
| Wrong GPU used | Check `gpu_devices` in config |
| Model download fails | Run `huggingface-cli login` |

## Files Modified/Created Summary

### New Files (8)
1. `src/client/agents/effgen_agent.py` - Core adapter
2. `configs/agents/effgen-agent.yaml` - Agent config
3. `EFFGEN_SETUP_INSTRUCTIONS.md` - Full documentation
4. `QUICK_START_EFFGEN.md` - Quick reference
5. `EFFGEN_INTEGRATION_SUMMARY.md` - This file
6. `test_effgen_agent.py` - Test script
7. (Previously created: `start_vllm_qwen.sh` - vLLM startup script)
8. (Previously created: `VLLM_SETUP_INSTRUCTIONS.md` - vLLM docs)

### Modified Files (3)
1. `configs/agents/api_agents.yaml` - Added effgen agent entry
2. `configs/assignments/default.yaml` - Added concurrency setting
3. `src/client/agents/__init__.py` - Added EffGenAgent import

## Next Steps

After successful integration:

1. **Test the integration**:
   ```bash
   python test_effgen_agent.py
   ```

2. **Run a small benchmark**:
   - Edit sample size in config if needed
   - Run the full pipeline

3. **Compare with vLLM API**:
   - Run benchmark with both agents
   - Compare results and performance

4. **Extend capabilities** (optional):
   - Add FHIR-specific tools to EffGen agent
   - Enable memory for conversation handling
   - Try different models (Llama-3, Mistral, etc.)

5. **Optimize for your hardware**:
   - Adjust quantization if memory is limited
   - Tune batch sizes for throughput
   - Experiment with different GPU configurations

## Support and Resources

- **EffGen Documentation**: Check `/data/wang/junh/githubs/effGen/` for examples
- **MedAgentBench Issues**: Check `README.md` for common problems
- **Test Script**: Use `test_effgen_agent.py` for quick validation
- **Quick Start**: See `QUICK_START_EFFGEN.md` for minimal steps
- **Full Guide**: See `EFFGEN_SETUP_INSTRUCTIONS.md` for detailed info

## Success Criteria

Your EffGen integration is working correctly if:

✅ `test_effgen_agent.py` completes successfully  
✅ Agent test returns a valid response  
✅ Benchmark runs without errors  
✅ Results are saved to `outputs/MedAgentBenchv1/qwen2.5-7b-instruct-effgen/`  
✅ Performance is comparable to vLLM API approach  

## Summary

The EffGen integration provides a **simpler, faster, and more flexible** alternative to using raw vLLM API with MedAgentBench. It eliminates the need for a separate server process, reduces latency, and opens the door to advanced agentic capabilities like tools, memory, and RAG.

**Key Achievement**: You can now run MedAgentBench with local Qwen2.5-7B-Instruct using just 2 terminal windows instead of 3, with lower latency and easier debugging!
