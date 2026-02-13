#!/usr/bin/env python3
"""
Simple test script to verify EffGen agent integration with MedAgentBench.

This script tests the EffGenAgent adapter without running the full benchmark.
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.client.agents.effgen_agent import EffGenAgent

def test_effgen_agent():
    """Test basic EffGen agent functionality."""
    
    print("=" * 80)
    print("Testing EffGen Agent Integration")
    print("=" * 80)
    
    # Configuration
    config = {
        "model_name": "Qwen/Qwen2.5-7B-Instruct",
        "engine": "vllm",
        "gpu_devices": [3, 4],  # Adjust to your GPUs
        "tensor_parallel_size": 2,  # 1 for single GPU
        "max_model_len": 32768,
        "gpu_memory_utilization": 0.9,
        "temperature": 0.0,
        "max_tokens": 2048,
        "trust_remote_code": True,
        "system_prompt": "You are a helpful medical assistant.",
    }
    
    print("\n[1/4] Creating EffGen agent...")
    print(f"  Model: {config['model_name']}")
    print(f"  GPUs: {config['gpu_devices']}")
    print(f"  Engine: {config['engine']}")
    
    try:
        agent = EffGenAgent(**config)
        print("✓ Agent created successfully")
    except Exception as e:
        print(f"✗ Failed to create agent: {e}")
        return False
    
    print("\n[2/4] Testing simple query...")
    test_messages_1 = [
        {"role": "user", "content": "What is 15 + 27?"}
    ]
    
    try:
        response_1 = agent.inference(test_messages_1)
        print(f"✓ Response received: {response_1[:100]}...")
    except Exception as e:
        print(f"✗ Failed inference: {e}")
        return False
    
    print("\n[3/4] Testing medical query...")
    test_messages_2 = [
        {"role": "user", "content": "What are the common symptoms of hypertension?"}
    ]
    
    try:
        response_2 = agent.inference(test_messages_2)
        print(f"✓ Response received: {response_2[:200]}...")
    except Exception as e:
        print(f"✗ Failed inference: {e}")
        return False
    
    print("\n[4/4] Testing conversation history...")
    test_messages_3 = [
        {"role": "user", "content": "Hello, I need medical information."},
        {"role": "agent", "content": "Hello! I'm here to help with medical information. What would you like to know?"},
        {"role": "user", "content": "What is diabetes?"}
    ]
    
    try:
        response_3 = agent.inference(test_messages_3)
        print(f"✓ Response received: {response_3[:200]}...")
    except Exception as e:
        print(f"✗ Failed inference: {e}")
        return False
    
    print("\n" + "=" * 80)
    print("All tests passed! ✓")
    print("=" * 80)
    print("\nYou can now run the full benchmark with:")
    print("  1. Start task server: python -m src.start_task -a")
    print("  2. Run assigner: python -m src.assigner")
    print("=" * 80)
    
    return True

if __name__ == "__main__":
    print("\nNote: First run will download the model (~15GB) and take 2-3 minutes to load.")
    print("Subsequent runs will be much faster.\n")
    
    try:
        success = test_effgen_agent()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
