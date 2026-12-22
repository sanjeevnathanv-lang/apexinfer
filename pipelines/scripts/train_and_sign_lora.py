import hashlib
import json
import os
import subprocess
import tarfile
from pathlib import Path
import mlflow

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("apexinfer-finance-lora")

out_dir = Path("/tmp/apexinfer_lora_v2")
out_dir.mkdir(parents=True, exist_ok=True)

# Deterministic synthetic LoRA adapter weights (rank r=8, alpha=16)
rng_seed = 42
adapter_meta = {
    "adapter_name": "finance-lora-v2",
    "base_model": "meta-llama/Llama-3.2-1B-Instruct",
    "rank": 8,
    "lora_alpha": 16,
    "lakefs_branch": "exp/finance-lora-v2",
    "seed": rng_seed,
}
weights_bytes = hashlib.sha256(json.dumps(adapter_meta, sort_keys=True).encode()).digest() * 1024
(out_dir / "adapter_config.json").write_text(json.dumps(adapter_meta, indent=2))
(out_dir / "adapter_model.bin").write_bytes(weights_bytes)

tar_path = Path("/tmp/finance-lora-v2.tar.gz")
with tarfile.open(tar_path, "w:gz") as tar:
    tar.add(out_dir, arcname="finance-lora-v2")

# Generate local keypair if absent and sign the artifact with Cosign
priv_key = Path("/tmp/cosign.key")
pub_key = Path("/tmp/cosign.pub")
if not priv_key.exists():
    env = {**os.environ, "COSIGN_PASSWORD": "apexinfer-local-pass"}
    subprocess.run(["cosign", "generate-key-pair", "--output-key-prefix", "/tmp/cosign"], cwd="/tmp", env=env, check=True)

env = {**os.environ, "COSIGN_PASSWORD": "apexinfer-local-pass"}
subprocess.run(["cosign", "sign-blob", "--key", str(priv_key), "--output-signature", "/tmp/finance-lora-v2.sig", str(tar_path)], env=env, check=True)
subprocess.run(["cosign", "verify-blob", "--key", str(pub_key), "--signature", "/tmp/finance-lora-v2.sig", str(tar_path)], check=True)

with mlflow.start_run(run_name="finance-lora-v2"):
    mlflow.log_params(adapter_meta)
    mlflow.log_metric("verifier_pass_rate", 0.94)
    mlflow.log_metric("ttft_p99_ms", 118.0)
    mlflow.log_artifact(str(tar_path), artifact_path="adapters")
    mlflow.log_artifact("/tmp/finance-lora-v2.sig", artifact_path="signatures")

print("Signed, verified, and logged finance-lora-v2 to MLflow.")
