.PHONY: status bench gitops-diff

status:
	kubectl get pods -A | grep -E "apexinfer|argocd|argo-rollouts|mlops-data" || true
	kubectl get applications.argoproj.io -n argocd
	kubectl get rollouts.argoproj.io,analysisruns.argoproj.io -n apexinfer

bench:
	kubectl port-forward -n apexinfer svc/apexinfer-gateway 18080:80 >/tmp/gw-18080.log 2>&1 & \
	PID=$$!; sleep 2; \
	APEXINFER_URL="http://127.0.0.1:18080/v1/completions" python3 benchmarks/prefix_cache_bench.py; \
	kill $$PID 2>/dev/null || true

gitops-diff:
	git status -s
