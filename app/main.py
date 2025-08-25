import os
from agents.run_agents import main

if __name__ == "__main__":
    # allow running `python -m app.main`
    os.environ.setdefault("NAMESPACE", "agentic-demo")
    exit(main())
