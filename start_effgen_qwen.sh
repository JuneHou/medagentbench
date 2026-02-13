#!/bin/bash
# Start EffGen model as an OpenAI-compatible server for MedAgentBench.
# Uses effgen with engine=transformers only (no vLLM).
# Usage: ./start_effgen_qwen.sh [GPU_IDS] [PORT]
# Example: ./start_effgen_qwen.sh 3,4 8098
# Then run task server and assigner; use agent qwen2.5-7b-instruct-effgen-host.

GPU_IDS=${1:-0}
PORT=${2:-8098}
MODEL=${EFFGEN_MODEL:-Qwen/Qwen2.5-7B-Instruct}

echo "======================================"
echo "Starting EffGen server (transformers only, no vLLM) for MedAgentBench"
echo "======================================"
echo "Model: $MODEL"
echo "GPU: $GPU_IDS"
echo "Port: $PORT"
echo "======================================"
echo "Ensure: pip install effgen fastapi uvicorn"
echo "When ready, use agent 'qwen2.5-7b-instruct-effgen-host' in assignments."
echo "======================================"

export CUDA_VISIBLE_DEVICES=$GPU_IDS
export PORT=$PORT
export EFFGEN_MODEL=$MODEL

cd "$(dirname "$0")"
exec python scripts/effgen_openai_server.py
