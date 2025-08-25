import json
import os
import subprocess
from typing import Any, Dict, List, Optional, Tuple

def _env():
    env = os.environ.copy()
    if os.getenv("KUBECONFIG"):
        env["KUBECONFIG"] = os.getenv("KUBECONFIG")
    return env

def kubectl(args: List[str], capture: bool = True) -> Tuple[int, str]:
    cmd = ["kubectl"] + args
    proc = subprocess.run(cmd, env=_env(), capture_output=capture, text=True)
    out = proc.stdout if proc.stdout else proc.stderr
    return proc.returncode, out

def get_pods_json(namespace: str) -> Dict[str, Any]:
    code, out = kubectl(["get", "pods", "-n", namespace, "-o", "json"])
    if code != 0:
        raise RuntimeError(out)
    return json.loads(out)

def get_pod_json(namespace: str, name: str) -> Dict[str, Any]:
    code, out = kubectl(["get", "pod", name, "-n", namespace, "-o", "json"])
    if code != 0:
        raise RuntimeError(out)
    return json.loads(out)

def describe_pod(namespace: str, name: str) -> str:
    return kubectl(["describe", "pod", name, "-n", namespace])[1]

def logs(namespace: str, name: str, container: Optional[str] = None) -> str:
    args = ["logs", name, "-n", namespace]
    if container:
        args += ["-c", container]
    return kubectl(args)[1]

def get_owner_deployment(namespace: str, pod_json: Dict[str, Any]) -> Optional[str]:
    """Walk ownerReferences: Pod -> ReplicaSet -> Deployment name."""
    owners = pod_json.get("metadata", {}).get("ownerReferences", [])
    rs_name = None
    for o in owners:
        if o.get("kind") == "ReplicaSet":
            rs_name = o.get("name")
    if not rs_name:
        return None
    # RS -> Deployment via labels or ownerReferences
    code, out = kubectl(["get", "rs", rs_name, "-n", namespace, "-o", "json"])
    if code != 0:
        return None
    rsj = json.loads(out)
    owners = rsj.get("metadata", {}).get("ownerReferences", [])
    for o in owners:
        if o.get("kind") == "Deployment":
            return o.get("name")
    return None

def get_deployment_yaml(namespace: str, name: str) -> str:
    return kubectl(["get", "deployment", name, "-n", namespace, "-o", "yaml"])[1]

def patch_deployment_merge(namespace: str, name: str, json_patch: str) -> Tuple[int, str]:
    # -p expects JSON string (strategic merge patch)
    return kubectl(["patch", "deployment", name, "-n", namespace, "--type", "merge", "-p", json_patch])

def apply_yaml(yaml_text: str) -> Tuple[int, str]:
    proc = subprocess.run(["kubectl", "apply", "-f", "-"], input=yaml_text, text=True, capture_output=True)
    out = proc.stdout if proc.stdout else proc.stderr
    return proc.returncode, out
