import json
import os
import re
from typing import Dict, List, Optional, Tuple

import requests
import yaml

from utils.kubectl import (
    get_pod_json,
    get_owner_deployment,
    get_deployment_yaml,
    patch_deployment_merge,
    apply_yaml,
)

def _ollama_host() -> str:
    return os.getenv("OLLAMA_HOST", "http://localhost:11434")

def _ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", "llama3")

SYSTEM_GUIDANCE = """You are a Kubernetes SRE. 
Given pod failure reasons, cluster context, and current deployment YAML, 
propose the minimal safe fix as either:
1) a strategic-merge patch (JSON) for the Deployment spec, or
2) a corrected full Deployment YAML (when the deployment is fundamentally wrong).
Prefer patches when possible. 
Do not include code fences. Respond with ONLY the patch or YAML (no prose)."""

PROMPT_TEMPLATE = """
Namespace: {namespace}
Pod: {pod}
Reason: {reason}

Context (describe/logs excerpt):
{context}

Current Deployment '{deploy_name}' YAML:
{deploy_yaml}

Task:
- Determine the root cause.
- Suggest a fix as a Strategic Merge Patch (JSON) that kubectl can apply with `--type merge -p`.
- If patching is insufficient, output a complete fixed Deployment YAML instead.

Output format:
- EITHER: a pure JSON object (no commentary) representing the merge patch for .spec.template.spec or related fields
- OR: a complete YAML for the Deployment
"""

def call_ollama(system: str, prompt: str) -> str:
    url = f"{_ollama_host()}/api/generate"
    data = {
        "model": _ollama_model(),
        "prompt": f"{system}\n\n{prompt}",
        "stream": False,
        "options": {"temperature": 0.2},
    }
    r = requests.post(url, json=data, timeout=120)
    r.raise_for_status()
    out = r.json().get("response", "")
    # strip accidental fences
    out = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", out.strip(), flags=re.MULTILINE)
    return out.strip()

def looks_like_json(s: str) -> bool:
    s = s.strip()
    return s.startswith("{") and s.endswith("}")

class FixerAgent:
    def __init__(self, namespace: str):
        self.ns = namespace

    def fix_issue_for_pod(self, pod_name: str, reason: str, context: str) -> Tuple[bool, str]:
        # find owning deployment
        podj = get_pod_json(self.ns, pod_name)
        deploy_name = get_owner_deployment(self.ns, podj)
        if not deploy_name:
            return False, f"Could not determine owning Deployment for pod {pod_name}"

        deploy_yaml = get_deployment_yaml(self.ns, deploy_name)

        prompt = PROMPT_TEMPLATE.format(
            namespace=self.ns,
            pod=pod_name,
            reason=reason,
            context=context,
            deploy_name=deploy_name,
            deploy_yaml=deploy_yaml,
        )
        suggestion = call_ollama(SYSTEM_GUIDANCE, prompt)

        # If it's JSON → strategic merge patch
        if looks_like_json(suggestion):
            try:
                patch_obj = json.loads(suggestion)
            except Exception as e:
                return False, f"LLM returned invalid JSON patch: {e}\nRaw:\n{suggestion}"
            # kubectl expects JSON string
            json_patch = json.dumps(patch_obj)
            code, out = patch_deployment_merge(self.ns, deploy_name, json_patch)
            if code != 0:
                return False, f"Patch failed: {out}\nPatch:\n{json_patch}"
            return True, f"Patched {deploy_name} with: {json_patch}\n{out}"

        # Else assume full YAML to apply
        try:
            # validate YAML can parse
            yaml.safe_load(suggestion)
        except Exception as e:
            return False, f"LLM returned invalid YAML: {e}\nRaw:\n{suggestion}"

        code, out = apply_yaml(suggestion)
        if code != 0:
            return False, f"Apply failed: {out}\nYAML:\n{suggestion}"
        return True, f"Applied full YAML for {deploy_name}.\n{out}"
