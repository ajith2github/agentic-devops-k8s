import os
import time

from agents.deployer_agent import DeployerAgent
from agents.monitor_agent import MonitorAgent
from agents.fixer_agent import FixerAgent

NAMESPACE = os.getenv("NAMESPACE", "agentic-demo")
MANIFESTS_DIR = os.path.join("k8s", "manifests")
MAX_ITER = int(os.getenv("MAX_ITERATIONS", "5"))

def main():
    print("=== Agentic DevOps on Kubernetes (k3d + Ollama + CrewAI) ===")
    print(f"Namespace: {NAMESPACE}")

    # 1) Deploy intentionally broken workloads
    DeployerAgent(MANIFESTS_DIR).deploy_all()

    monitor = MonitorAgent(NAMESPACE)
    fixer = FixerAgent(NAMESPACE)

    # 2) Iterate: monitor → fix → verify
    for i in range(1, MAX_ITER + 1):
        print(f"\n--- Iteration {i}/{MAX_ITER} ---")
        issues = monitor.wait_until_stable_or_issues(timeout_sec=30, interval_sec=5)
        if not issues:
            print("✅ No issues detected. Workloads appear healthy.")
            return 0

        for pod, reason, message in issues:
            print(f"\n[Monitor] Issue detected: pod={pod} reason={reason}")
            ok, info = fixer.fix_issue_for_pod(pod, reason, message)
            print(f"[Fixer] {'✅ Success' if ok else '❌ Failed'}: {info}")

        print("⏳ Waiting for pods to reconcile...")
        time.sleep(10)

    print("⚠️ Max iterations reached. Some issues may remain.")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
