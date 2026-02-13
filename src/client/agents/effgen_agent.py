"""
EffGen Agent adapter for MedAgentBench.

In-process agent: loads the model in the assigner (engine transformers or vllm).
For Qwen with engine=transformers you may hit tokenizer/trust_remote_code issues;
use the EffGen host instead: start_effgen_qwen.sh + agent qwen2.5-7b-instruct-effgen-host.
"""

import logging
import threading
from typing import List, Dict, Any
from effgen import Agent, load_model
from effgen.core.agent import AgentConfig

from src.typings import *
from src.utils import *
from ..agent import AgentClient


class EffGenAgent(AgentClient):
    """
    EffGen-based agent that uses local models via the effgen framework.
    
    This adapter allows MedAgentBench to use effgen's Agent class, which supports
    local models loaded via Transformers or vLLM.
    """
    
    def __init__(
        self,
        model_name: str,
        engine: str = "vllm",
        gpu_devices: List[int] = None,
        tensor_parallel_size: int = 1,
        gpu_memory_utilization: float = 0.9,
        max_model_len: int = 32768,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        trust_remote_code: bool = True,
        system_prompt: str = "",
        tools: List = None,
        enable_sub_agents: bool = False,
        **kwargs
    ) -> None:
        """
        Initialize EffGen agent. Only parameters used by effgen basic_agent_vllm.py
        are passed to load_model; no extra vLLM settings.
        enable_sub_agents: effgen config (configs/config.yaml agent.enable_sub_agents).
            False = single agent only; True = allow task decomposition/sub-agents.
        """
        super().__init__(**kwargs)
        
        self.model_name = model_name
        self.engine = engine
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.system_prompt = system_prompt or ""
        
        logging.getLogger("effgen").setLevel(logging.WARNING)
        
        print(f"Loading EffGen agent with model: {model_name}")
        print(f"  Engine: {engine}")
        print(f"  Temperature: {temperature}")
        
        # Only what effgen basic_agent_vllm.py uses: engine, gpu_memory_utilization, trust_remote_code
        _trust = trust_remote_code or ("qwen" in model_name.lower())
        model_params = {
            "engine": engine,
            "gpu_memory_utilization": gpu_memory_utilization,
            "trust_remote_code": _trust,
        }
        
        if gpu_devices:
            import os
            os.environ["CUDA_VISIBLE_DEVICES"] = ",".join(map(str, gpu_devices))
        if engine == "vllm":
            if tensor_parallel_size > 1:
                model_params["tensor_parallel_size"] = tensor_parallel_size
        
        try:
            self.model = load_model(model_name, **model_params)
            print(f"✓ Model loaded successfully")
        except Exception as e:
            print(f"✗ Failed to load model: {e}")
            raise
        
        # Agent config: effgen configs/config.yaml agent section (enable_sub_agents = single vs sub-agents).
        agent_config = AgentConfig(
            name="medagent",
            model=self.model,
            tools=tools or [],
            system_prompt=system_prompt,
            max_iterations=5,
            temperature=temperature,
            enable_sub_agents=enable_sub_agents,
        )
        
        self.agent = Agent(config=agent_config)
        # In-process vLLM is not thread-safe: concurrent requests cause router/EngineCoreRequestType
        # crashes. Serialize all inference so only one request hits the model at a time.
        self._inference_lock = threading.Lock()

        # Monkey-patch: effgen's DecompositionEngine calls llm_client.generate() but Agent has .run().
        # The router is given llm_client=self (the Agent), so we add .generate() that delegates to .run().
        def _agent_generate(prompt: str, max_tokens: int = 1000, temperature: float = 0.3, **kwargs) -> str:
            result = self.agent.run(prompt, max_tokens=max_tokens, temperature=temperature)
            return result.output if hasattr(result, "output") else str(result)
        self.agent.generate = _agent_generate
        
        print(f"✓ EffGen agent initialized")
    
    def _format_history_to_prompt(self, history: List[dict]) -> str:
        """
        Convert MedAgentBench message history to a single prompt string.
        EXACT same format as original MedAgentBench Prompter.prompt_string() defaults:
        https://github.com/stanfordmlgroup/MedAgentBench/blob/main/src/client/agents/http_agent.py
        - user_format = "USER: {content}\\n\\n", agent_format = "AGENT: {content}\\n\\n", suffix = "AGENT:"
        """
        # Original: prompt = prefix; for item in messages: prompt += user_format/agent_format; prompt += suffix
        parts = []
        for item in history:
            role = item.get("role", "user")
            content = item.get("content", "")
            if role == "user":
                parts.append("USER: " + content + "\n\n")
            else:
                parts.append("AGENT: " + content + "\n\n")
        parts.append("AGENT:")
        return "".join(parts)

    def generate(self, prompt: str, **kwargs) -> str:
        """
        Generate a response for a given prompt (for compatibility).
        This is a wrapper around the agent's run() method.
        
        Args:
            prompt: The input prompt
            **kwargs: Additional generation parameters
        
        Returns:
            Generated response text
        """
        try:
            # Run the agent
            result = self.agent.run(
                prompt,
                temperature=kwargs.get('temperature', self.temperature),
                max_tokens=kwargs.get('max_tokens', self.max_tokens)
            )
            
            # Extract the output
            if hasattr(result, 'output'):
                return result.output
            elif isinstance(result, str):
                return result
            else:
                return str(result)
                
        except Exception as e:
            error_msg = str(e).lower()
            
            # Check if it's a context limit error
            if any(keyword in error_msg for keyword in ["context", "length", "tokens", "limit"]):
                raise AgentContextLimitException(str(e))
            
            # Re-raise other exceptions
            raise Exception(f"EffGen agent generate failed: {e}")
    
    def inference(self, history: List[dict]) -> str:
        """
        Run inference on the given conversation history.
        Returns the model's response text (not the prompt).
        Note: When debugging, evaluating self.generate(prompt) in the console can
        hit a 3s timeout (PYDEVD_WARN_EVALUATION_TIMEOUT) because inference is slow;
        that is the debugger, not the model echoing the prompt.
        """
        try:
            prompt = self._format_history_to_prompt(history)
            with self._inference_lock:
                return self.generate(prompt)
        except Exception as e:
            error_msg = str(e).lower()
            
            # Check if it's a context limit error
            if any(keyword in error_msg for keyword in ["context", "length", "tokens", "limit"]):
                raise AgentContextLimitException(str(e))
            
            # Re-raise other exceptions
            raise Exception(f"EffGen agent inference failed: {e}")
    
    def __del__(self):
        """Clean up resources when agent is deleted."""
        try:
            if hasattr(self, 'model'):
                self.model.unload()
        except:
            pass
