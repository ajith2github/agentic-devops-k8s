import glob
import os
from utils.kubectl import kubectl

class DeployerAgent:
    def __init__(self, manifests_dir: str):
        self.manifests_dir = manifests_dir

    def deploy_all(self):
        files = sorted(glob.glob(os.path.join(self.manifests_dir, "*.yaml")))
        print(f"[Deployer] Applying {len(files)} manifests from {self.manifests_dir}")
        for f in files:
            code, out = kubectl(["apply", "-f", f])
            print(out.strip())
        return True
