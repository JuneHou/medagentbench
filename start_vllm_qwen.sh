#!/bin/bash

# Script to start vLLM server with Qwen2.5-7B-Instruct for MedAgentBench
# Usage: ./start_vllm_qwen.sh [GPU_ID] [PORT] [TENSOR_PARALLEL_SIZE]
# Examples:
#   ./start_vllm_qwen.sh 0 8097 1        # Single GPU 0
#   ./start_vllm_qwen.sh 3,4 8097 2      # GPUs 3 and 4 with tensor parallelism

GPU_ID=${1:-0}
PORT=${2:-8097}
TENSOR_PARALLEL=${3:-1}
#MODEL="Qwen/Qwen2.5-14B-Instruct"
#MODEL="Qwen/Qwen2.5-7B-Instruct"
MODEL="Qwen/Qwen3-8B"

echo "======================================"
echo "Starting vLLM Server for MedAgentBench"
echo "======================================"
echo "Model: $MODEL"
echo "GPU: $GPU_ID"
echo "Port: $PORT"
echo "Tensor Parallel Size: $TENSOR_PARALLEL"
echo "======================================"
echo ""
echo "Waiting for server to start..."
echo "You should see 'Application startup complete' when ready."
echo ""

CUDA_VISIBLE_DEVICES=$GPU_ID python -m vllm.entrypoints.openai.api_server \
    --model $MODEL \
    --port $PORT \
    --host 0.0.0.0 \
    --tensor-parallel-size $TENSOR_PARALLEL \
    --dtype auto \
    --max-model-len 32768 \
    --gpu-memory-utilization 0.9
