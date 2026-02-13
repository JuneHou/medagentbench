# v2 task: same benchmark with HAPI _sort fix (configs/tasks/medagentbench.yaml).
# Export MedAgentBench so task_worker can load src.server.tasks.medagentbench_v2.MedAgentBench.
from src.server.tasks.medagentbench import MedAgentBench

__all__ = ["MedAgentBench"]
