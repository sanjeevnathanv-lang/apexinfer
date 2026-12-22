SHELL := /usr/bin/env bash
CLUSTER_NAME := apexinfer
NAMESPACE := apexinfer

GATEWAY_API_VERSION := v1.6.0
GAIE_VERSION := v1.5.0
AGENTGW_VERSION := v1.8.1

.PHONY: up cluster crds gateway sim router monitoring status smoke-test grafana down

up: cluster crds gateway sim router monitoring status
	@echo ""
	@echo "ApexInfer Milestone 1 is LIVE at http://localhost:8080"
	@echo "Run 'make smoke-test' to verify routing and 'make grafana' to open dashboards."

cluster:
	k3d cluster create --config cluster/k3d-config.yaml
	kubectl apply -f infra/namespace.yaml

crds:
	kubectl apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/$(GATEWAY_API_VERSION)/standard-install.yaml
	kubectl apply --server-side -f https://github.com/kubernetes-sigs/gateway-api-inference-extension/releases/download/$(GAIE_VERSION)/manifests.yaml

gateway:
	helm upgrade --install agentgateway-crds oci://cr.agentgateway.dev/charts/agentgateway-crds --version $(AGENTGW_VERSION) --namespace agentgateway-system --create-namespace
	helm upgrade --install agentgateway oci://cr.agentgateway.dev/charts/agentgateway --version $(AGENTGW_VERSION) --set inferenceExtension.enabled=true --namespace agentgateway-system --wait
	kubectl apply -f infra/gateway/gateway.yaml
	kubectl wait --for=condition=Programmed gateway/apexinfer-gateway -n $(NAMESPACE) --timeout=120s

sim:
	kubectl apply -f infra/serving/vllm-sim-config.yaml
	kubectl apply -f infra/serving/vllm-sim-deployment.yaml
	kubectl rollout status deployment/apexinfer-vllm-sim -n $(NAMESPACE) --timeout=180s

router:
	helm upgrade --install apexinfer-router oci://ghcr.io/llm-d/charts/llm-d-router-gateway --version v1.1.0 --namespace $(NAMESPACE) -f infra/router/llm-d-router-values.yaml --wait
	kubectl apply -f infra/gateway/httproute.yaml

monitoring:
	helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
	helm repo update
	helm upgrade --install kube-prom prometheus-community/kube-prometheus-stack --namespace monitoring --create-namespace -f infra/monitoring/prometheus-values.yaml --wait
	kubectl apply -f infra/monitoring/servicemonitors.yaml

status:
	kubectl get gateway,httproute,inferencepool,pods -n $(NAMESPACE)

smoke-test:
	@echo "--- 1. Base model request ---"
	curl -sS -X POST http://localhost:8080/v1/chat/completions -H "Content-Type: application/json" -d '{"model":"meta-llama/Llama-3.2-1B-Instruct","messages":[{"role":"user","content":"Explain KV-cache prefix routing in one sentence."}],"max_tokens":40}'
	@echo ""
	@echo "--- 2. Multi-LoRA adapter request (finance-lora-v1) ---"
	curl -sS -X POST http://localhost:8080/v1/chat/completions -H "Content-Type: application/json" -d '{"model":"finance-lora-v1","messages":[{"role":"user","content":"Summarize quarterly liquidity risk."}],"max_tokens":40}'
	@echo ""

grafana:
	@echo "Grafana forwarding on port 3000 (click Open in Browser popup, login: admin / admin)"
	kubectl port-forward -n monitoring svc/kube-prom-grafana 3000:80

down:
	k3d cluster delete $(CLUSTER_NAME)
