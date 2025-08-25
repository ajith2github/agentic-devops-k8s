# Agentic DevOps on Kubernetes (k3d + Ollama + CrewAI)

This demo shows AI agents that:
- deploy broken workloads to Kubernetes,
- monitor pod health,
- reason with an LLM (Ollama),
- generate dynamic fixes (patches or full YAML),
- apply fixes and verify until the workloads are healthy.

## Prerequisites
- macOS/Linux with Docker
- k3d, kubectl
- Python 3.10+
- Ollama (local LLM): https://ollama.com

## Setup

```bash
# 1) Python deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2) k3d cluster
k3d cluster create agentic-demo --servers 1 --agents 2 --port 8080:80@loadbalancer

# 3) Ollama
ollama serve
ollama pull llama3      # or mistral
