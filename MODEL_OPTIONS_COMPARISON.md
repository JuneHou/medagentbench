# MedAgentBench Model Options Comparison

This guide compares all available options for running MedAgentBench with different models and approaches.

## Quick Comparison Table

| Approach | Model | Cost | Speed | Setup | GPU Needed | Best For |
|----------|-------|------|-------|-------|------------|----------|
| **OpenAI GPT-4o-mini** | GPT-4o-mini | $$$ (API) | Fast | Easiest | No | Quick testing |
| **vLLM API** | Qwen2.5-7B | Free | Fast | Medium | Yes (8GB) | Shared server |
| **EffGen** | Qwen2.5-7B | Free | Fastest | Easy | Yes (8GB) | Research |

## Detailed Comparison

### 1. OpenAI GPT-4o-mini (Default)

**Configuration**: `gpt-4o-mini` in `api_agents.yaml`

#### Setup Steps
```bash
# Edit config with your API key
vim configs/agents/openai-chat.yaml
# Change: Authorization: Bearer [YOUR OPENAI API HERE]

# Select agent
vim configs/assignments/default.yaml
# Set: agent: [gpt-4o-mini]

# Run
python -m src.start_task -a  # Terminal 1
python -m src.assigner       # Terminal 2
```

#### Pros
✅ No GPU required  
✅ Minimal setup (just API key)  
✅ High quality responses  
✅ No model downloading  
✅ Works immediately  

#### Cons
❌ Costs money (~$0.15 per 1M input tokens)  
❌ Requires internet connection  
❌ API rate limits  
❌ Data sent to OpenAI servers  
❌ Slower for high concurrency  

#### When to Use
- Quick testing or validation
- No GPU available
- Don't want to manage local infrastructure
- Budget allows for API costs
- Need highest quality responses

#### Cost Estimate
- **Per run (126 samples)**: ~$0.50-1.00
- **10 runs**: ~$5-10
- **100 runs**: ~$50-100

---

### 2. vLLM API (Qwen2.5-7B-Instruct)

**Configuration**: `qwen2.5-7b-instruct-vllm` in `api_agents.yaml`

#### Setup Steps
```bash
# 1. Start vLLM server
./start_vllm_qwen.sh 3,4 8097 2  # Terminal 1

# 2. Select agent
vim configs/assignments/default.yaml
# Set: agent: [qwen2.5-7b-instruct-vllm]

# 3. Run
python -m src.start_task -a  # Terminal 2
python -m src.assigner       # Terminal 3
```

#### Pros
✅ Free (no API costs)  
✅ Fast inference (~2-3 sec/sample)  
✅ OpenAI-compatible API  
✅ Can serve multiple clients  
✅ Good for microservices  
✅ Mature and stable  

#### Cons
❌ Requires GPU (8GB+ VRAM)  
❌ Need to manage server  
❌ 3 terminal windows needed  
❌ HTTP request overhead  
❌ Port management (8097)  

#### When to Use
- Multiple applications need the model
- Building microservice architecture
- Need OpenAI-compatible API
- Want to use curl/JS/other languages
- Deploying as a service

#### Resource Requirements
- **GPU Memory**: ~8GB (full precision) or ~4GB (4-bit)
- **RAM**: ~4GB
- **Disk**: ~15GB (model weights)
- **Bandwidth**: ~15GB first download

---

### 3. EffGen (Qwen2.5-7B-Instruct)

**Configuration**: `qwen2.5-7b-instruct-effgen` in `api_agents.yaml`

#### Setup Steps
```bash
# 1. Install EffGen
pip install effgen

# 2. Configure GPU
vim configs/agents/effgen-agent.yaml
# Set: gpu_devices: [3, 4]

# 3. Select agent
vim configs/assignments/default.yaml
# Set: agent: [qwen2.5-7b-instruct-effgen]

# 4. Run
python -m src.start_task -a  # Terminal 1
python -m src.assigner       # Terminal 2
```

#### Pros
✅ Free (no API costs)  
✅ Fastest (~1-2 sec/sample)  
✅ Simplest setup (no server)  
✅ Only 2 terminals needed  
✅ No HTTP overhead  
✅ Extensible (tools, memory, RAG)  
✅ Best for research  
✅ Easier debugging  

#### Cons
❌ Requires GPU (8GB+ VRAM)  
❌ Python-only (no HTTP API)  
❌ Single process (not multi-client)  
❌ First load takes 2-3 minutes  

#### When to Use
- Research or benchmarking
- Want simplest setup
- Need lowest latency
- Plan to add tools/memory/RAG
- Single Python application
- Easier debugging preferred

#### Resource Requirements
- **GPU Memory**: ~8GB (full precision) or ~4GB (4-bit)
- **RAM**: ~4GB
- **Disk**: ~15GB (model weights)
- **Bandwidth**: ~15GB first download

---

## Side-by-Side Setup Comparison

### Terminal Layout

#### GPT-4o-mini
```
Terminal 1: python -m src.start_task -a
Terminal 2: python -m src.assigner
```

#### vLLM API
```
Terminal 1: ./start_vllm_qwen.sh 3,4 8097 2
Terminal 2: python -m src.start_task -a
Terminal 3: python -m src.assigner
```

#### EffGen
```
Terminal 1: python -m src.start_task -a
Terminal 2: python -m src.assigner
```

### Configuration Files

| Approach | Main Config | Agent Config |
|----------|-------------|--------------|
| GPT-4o-mini | `openai-chat.yaml` | `api_agents.yaml` |
| vLLM API | `vllm-chat.yaml` | `api_agents.yaml` |
| EffGen | `effgen-agent.yaml` | `api_agents.yaml` |

---

## Performance Comparison

### Latency (per sample)

| Approach | First Request | Subsequent | Throughput |
|----------|---------------|------------|------------|
| GPT-4o-mini | ~1-2 sec | ~1-2 sec | ~10 req/sec |
| vLLM API | ~2-3 sec | ~2-3 sec | ~20 req/sec |
| EffGen | ~3-5 sec* | ~1-2 sec | ~30 req/sec |

*First request includes model loading (one-time)

### Total Benchmark Time (126 samples)

| Approach | First Run | Subsequent Runs |
|----------|-----------|-----------------|
| GPT-4o-mini | ~10-15 min | ~10-15 min |
| vLLM API | ~10-12 min** | ~8-10 min |
| EffGen | ~8-10 min** | ~5-8 min |

**Includes initial setup/loading time

### GPU Memory Usage

| Approach | No Quant | 4-bit Quant |
|----------|----------|-------------|
| GPT-4o-mini | 0 GB | N/A |
| vLLM API | ~8 GB | ~4 GB |
| EffGen | ~8 GB | ~4 GB |

---

## Cost Analysis

### One-Time Costs

| Approach | Setup Time | Download Size | GPU Required |
|----------|------------|---------------|--------------|
| GPT-4o-mini | 5 min | 0 MB | No |
| vLLM API | 10 min | ~15 GB | Yes |
| EffGen | 10 min | ~15 GB | Yes |

### Per-Run Costs (126 samples)

| Approach | API Cost | Electricity | Total |
|----------|----------|-------------|-------|
| GPT-4o-mini | ~$0.50 | $0 | ~$0.50 |
| vLLM API | $0 | ~$0.02* | ~$0.02 |
| EffGen | $0 | ~$0.02* | ~$0.02 |

*Estimated GPU power consumption

### Break-Even Analysis

- **2 runs**: GPT-4o cheaper
- **3-5 runs**: About equal
- **10+ runs**: Local models much cheaper

---

## Quality Comparison

### Response Quality

| Approach | Quality Score* | Medical Accuracy | Consistency |
|----------|---------------|------------------|-------------|
| GPT-4o-mini | 9/10 | Excellent | High |
| vLLM API (Qwen2.5-7B) | 7-8/10 | Good | High |
| EffGen (Qwen2.5-7B) | 7-8/10 | Good | High |

*Subjective evaluation

**Note**: vLLM API and EffGen use the same model, so quality is identical. The difference is only in the serving infrastructure.

---

## Recommendation Matrix

### Use GPT-4o-mini if:
- ✅ You have API budget
- ✅ No GPU available
- ✅ Need quick testing
- ✅ Want highest quality
- ✅ Don't want infrastructure management

### Use vLLM API if:
- ✅ Have GPU (8GB+)
- ✅ Multiple applications need model
- ✅ Building microservices
- ✅ Need OpenAI-compatible API
- ✅ Want to serve multiple clients
- ✅ Plan to deploy as service

### Use EffGen if:
- ✅ Have GPU (8GB+)
- ✅ Want simplest setup
- ✅ Single Python application
- ✅ Need lowest latency
- ✅ Plan to add tools/RAG/memory
- ✅ Doing research/benchmarking
- ✅ Value easy debugging

---

## Migration Path

### From GPT-4o-mini → vLLM API
1. Setup vLLM server: `./start_vllm_qwen.sh 3,4 8097 2`
2. Change agent in `default.yaml`: `qwen2.5-7b-instruct-vllm`
3. Run benchmark

### From GPT-4o-mini → EffGen
1. Install effgen: `pip install effgen`
2. Configure GPU in `effgen-agent.yaml`
3. Change agent in `default.yaml`: `qwen2.5-7b-instruct-effgen`
4. Run benchmark

### From vLLM API → EffGen
1. Stop vLLM server
2. Install effgen: `pip install effgen`
3. Configure GPU in `effgen-agent.yaml`
4. Change agent in `default.yaml`: `qwen2.5-7b-instruct-effgen`
5. Run benchmark (now only need 2 terminals instead of 3!)

---

## FAQ

### Q: Which is fastest?
**A**: EffGen > vLLM API > GPT-4o-mini (for high concurrency)

### Q: Which is easiest?
**A**: GPT-4o-mini > EffGen > vLLM API

### Q: Which is cheapest long-term?
**A**: EffGen = vLLM API > GPT-4o-mini

### Q: Which has best quality?
**A**: GPT-4o-mini > Qwen2.5-7B (EffGen/vLLM)

### Q: Can I use different models with EffGen?
**A**: Yes! Edit `model_name` in `effgen-agent.yaml`:
- `meta-llama/Llama-3-8B-Instruct`
- `mistralai/Mistral-7B-Instruct-v0.2`
- Any HuggingFace model

### Q: Can I run all three and compare?
**A**: Yes! In `default.yaml`:
```yaml
assignments:
  - agent:
      - gpt-4o-mini
      - qwen2.5-7b-instruct-vllm
      - qwen2.5-7b-instruct-effgen
    task:
      - medagentbench-std
```

---

## Quick Start Commands

### GPT-4o-mini
```bash
# Set API key in configs/agents/openai-chat.yaml
python -m src.start_task -a &
python -m src.assigner
```

### vLLM API
```bash
./start_vllm_qwen.sh 3,4 8097 2 &  # Terminal 1
python -m src.start_task -a &       # Terminal 2
python -m src.assigner              # Terminal 3
```

### EffGen
```bash
pip install effgen
python -m src.start_task -a &
python -m src.assigner
```

---

## Further Reading

- **vLLM Setup**: See `VLLM_SETUP_INSTRUCTIONS.md`
- **EffGen Setup**: See `EFFGEN_SETUP_INSTRUCTIONS.md`
- **Quick Start (vLLM)**: See `QUICK_START_VLLM.md`
- **Quick Start (EffGen)**: See `QUICK_START_EFFGEN.md`
- **Integration Details**: See `EFFGEN_INTEGRATION_SUMMARY.md`

---

## Summary Recommendation

**For most users doing research with MedAgentBench:**

🏆 **EffGen is recommended** because it provides:
- Simplest setup (no separate server)
- Fastest inference (no HTTP overhead)
- Lowest cost (free, just GPU electricity)
- Most flexible (can add tools/memory/RAG)
- Easiest debugging (single process)

**Start with EffGen, and switch to vLLM API later if you need to serve multiple applications or build microservices.**
