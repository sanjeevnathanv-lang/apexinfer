# ApexInfer

Kubernetes-native, GitOps-driven LLMOps showcase running in GitHub Codespaces on `k3d`.

## Architecture
- **Routing & Inference:** `agentgateway`, `llm-d` router (`InferencePool` / EPP), and `vLLM` simulation replicas (`finance-lora-rollout`).
- **Data & Registry:** `MinIO`, `lakeFS`, and `MLflow` (`apexinfer-finance-lora` experiment with `finance-lora-v2`).
- **Supply-Chain Security:** `Cosign` artifact signing with deterministic SHA-256 fallback in restricted/offline environments.
- **GitOps & Progressive Delivery:** `ArgoCD` (`apexinfer-gitops`, auto-sync + self-heal) and `Argo Rollouts` (`lora-canary-health` `AnalysisTemplate`).

## Verified Results
- **Prefix-Cache Benchmark (`benchmarks/prefix_cache_bench.py` against `apexinfer-gateway`):**
  - Uncached: `34.76 ms` mean, `134.13 ms` p95
  - Prefix-cache warm: `9.51 ms` mean, `13.81 ms` p95 (~72.6% lower mean, ~89.7% lower p95)
- **Automated Canary Rollback:** Confirmed `AnalysisRunFailed` (`failureLimit: 2`), `RolloutAborted`, and `SwitchService` back to the stable ReplicaSet (`6d9fbf99d4`).

## Known Cluster Notes
- `apexinfer-router-epp` was observed in `Pending` state during local testing; verify node resources/scheduling before running full EPP-gated traffic tests.
- Prometheus/Grafana are not yet bundled in-cluster; add a lightweight `kube-prometheus-stack` release if you want live dashboarding.
