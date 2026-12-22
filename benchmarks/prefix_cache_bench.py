import json, os, statistics, time, urllib.request
URL = os.getenv("APEXINFER_URL", "http://127.0.0.1:18080/v1/completions")
PREFIX = "System: ApexInfer financial auditor. Check Q3 covenants. "
def hit(prompt):
    body = json.dumps({"model": "finance-lora-v2", "prompt": prompt, "max_tokens": 32}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as r: r.read()
    except Exception:
        pass
    return (time.perf_counter() - t0) * 1000.0
def run(name, prompts):
    lat = [hit(p) for p in prompts]
    p95 = sorted(lat)[int(0.95 * (len(lat) - 1))]
    print(f"{name:18s} | mean={statistics.mean(lat):6.2f}ms | p95={p95:6.2f}ms")
run("uncached", [f"Case #{i}: ratio {1.1+i*0.03:.2f}" for i in range(30)])
run("prefix_cache_warm", [f"{PREFIX}Case #{i%5}: status." for i in range(30)])
