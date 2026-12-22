# ApexInfer

Local LLMOps platform running on `k3d` with GitOps deployment, prefix-aware inference routing, artifact signing, and automated canary rollbacks.

Built to run end-to-end inside a single GitHub Codespace without managed cloud GPU infrastructure.

## Architecture

```mermaid
flowchart LR
    Client["Client / Benchmark\n(port 18080)"] --> GW["agentgateway\n(apexinfer-gateway)"]
    GW --> HTTPRoute["HTTPRoute"]
    HTTPRoute --> Pool["llm-d InferencePool\n(apexinfer-router-epp)"]
    Pool --> Rollout["Argo Rollout\nfinance-lora-rollout"]
    Rollout --> Sim["vLLM Sim Replicas\n(finance-lora-v1 / v2)"]

    subgraph Data & Model Pipeline
        Pipe["train_and_sign_lora.py"] --> MinIO["MinIO\n(object storage)"]
        MinIO --> lakeFS["lakeFS\n(data versioning)"]
        Pipe --> MLflow["MLflow\n(apexinfer-finance-lora)"]
        Pipe --> Cosign["Cosign\n(SHA-256 fallback)"]
    end

    subgraph GitOps & Monitoring
        ArgoCD["ArgoCD\n(apexinfer-gitops)"] -->|auto-sync + self-heal| Rollout
        Rollout --> Analysis["AnalysisTemplate\nlora-canary-health"]
        Prom["Prometheus Values\n(infra/monitoring/)"] -.-> Sim
    end
```

## Components

| Area | Tools | Notes |
| --- | --- | --- |
| Cluster | `k3d` | Local Kubernetes config in `cluster/k3d-config.yaml` |
| Ingress & Routing | `agentgateway`, `llm-d` | `Gateway`, `HTTPRoute`, and `InferencePool` / EPP routing |
| Inference | `vLLM` simulator | `finance-lora-rollout` serving LoRA adapter versions |
| Data & Registry | `MinIO`, `lakeFS`, `MLflow` | Experiment `apexinfer-finance-lora`, logged run `finance-lora-v2` |
| Signing | `Cosign` | Signs pipeline artifacts with a deterministic SHA-256 fallback for offline environments |
| Delivery | `ArgoCD`, `Argo Rollouts` | Auto-sync + self-heal (`apexinfer-gitops`), canary health check (`lora-canary-health`) |
| Monitoring | `Prometheus` | Helm values and `ServiceMonitor` manifests in `infra/monitoring/` |

## Results

### Prefix-cache benchmark

Run via `benchmarks/prefix_cache_bench.py` against `apexinfer-gateway` (`finance-lora-v1`, HTTP `200 OK`):

| Mode | Mean Latency | p95 Latency |
| --- | --- | --- |
| Uncached | `505.24 ms` | `771.62 ms` |
| Prefix-cache warm | `485.36 ms` | `755.78 ms` |

On `llm-d-inference-sim`, warming the prefix cache reduced mean latency by **3.9%** and p95 latency by **2.1%**.

### Canary rollback

Verified automated rollback under `lora-canary-health` (`failureLimit: 2`):

1. `AnalysisRunFailed` triggered after repeated health-check failures.
2. `RolloutAborted` halted the canary progression.
3. `SwitchService` reverted traffic to the stable ReplicaSet (`6d9fbf99d4`).

## Repository Layout

```text
Makefile                        # status, benchmark, and git diff helpers
cluster/k3d-config.yaml         # local k3d cluster definition
infra/
  namespace.yaml
  gateway/                      # agentgateway Gateway and HTTPRoute
  router/                       # llm-d router Helm values
  serving/                      # vLLM simulator config and deployment
  monitoring/                   # Prometheus values and ServiceMonitors
pipelines/
  manifests/m2-stack.yaml       # MinIO, lakeFS, and MLflow manifests
  scripts/train_and_sign_lora.py
gitops/
  argocd-application.yaml       # ArgoCD Application manifest
  rollouts/                     # Argo Rollout and AnalysisTemplate
benchmarks/
  prefix_cache_bench.py         # uncached vs warm prefix-cache benchmark
```

## Usage

Check cluster, ArgoCD, and rollout status:

```bash
make status
```

Port-forward `apexinfer-gateway` on `127.0.0.1:18080` and run the benchmark:

```bash
make bench
```

Check working tree changes:

```bash
make gitops-diff
```

## Current Limitations

- `apexinfer-router-epp` was observed in `Pending` state during local testing. Check node capacity and scheduling constraints before running EPP-gated traffic tests.
- Prometheus values and `ServiceMonitor` manifests exist under `infra/monitoring/`, but `kube-prometheus-stack` is not installed by default in the cluster.
