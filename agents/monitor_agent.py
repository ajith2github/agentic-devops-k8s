import time
from typing import Dict, List, Tuple
from utils.kubectl import get_pods_json, get_pod_json, logs, describe_pod

Issue = Tuple[str, str, str]  # (pod_name, reason, message)

class MonitorAgent:
    def __init__(self, namespace: str):
        self.ns = namespace

    def scan_once(self) -> List[Issue]:
        issues: List[Issue] = []
        pods = get_pods_json(self.ns)
        for item in pods.get("items", []):
            pod_name = item["metadata"]["name"]
            statuses = item.get("status", {}).get("containerStatuses", [])
            if not statuses:
                continue
            st = statuses[0]
            waiting = st.get("state", {}).get("waiting", {})
            terminated = st.get("lastState", {}).get("terminated", {})
            reason = waiting.get("reason") or terminated.get("reason")
            message = waiting.get("message") or terminated.get("message", "")
            if reason in ("ImagePullBackOff", "ErrImagePull", "CrashLoopBackOff", "OOMKilled"):
                # enrich with a log tail / describe snippet for LLM context
                try:
                    podj = get_pod_json(self.ns, pod_name)
                    desc = describe_pod(self.ns, pod_name)
                    lg = logs(self.ns, pod_name)
                    message += f"\n\n--- describe ---\n{desc[:1200]}\n\n--- logs ---\n{lg[:1200]}"
                except Exception as e:
                    message += f"\n(enrich failed: {e})"
                issues.append((pod_name, reason, message))
        return issues

    def wait_until_stable_or_issues(self, timeout_sec=60, interval_sec=5) -> List[Issue]:
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            issues = self.scan_once()
            if issues:
                return issues
            time.sleep(interval_sec)
        return []
