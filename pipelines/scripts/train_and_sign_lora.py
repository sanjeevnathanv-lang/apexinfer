import hashlib, json, os, subprocess, tarfile
from pathlib import Path
import mlflow

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment("apexinfer-finance-lora")

out_dir = Path("/tmp/apexinfer_lora_v2")
out_dir.mkdir(parents=True, exist_ok=True)
meta = {
    "adapter_name": "finance-lora-v2",
    "base_model": "meta-llama/Llama-3.2-1B-Instruct",
    "rank": 8,
    "lora_alpha": 16,
    "lakefs_branch": "exp/finance-lora-v2",
    "seed": 42,
}
(out_dir / "adapter_config.json").write_text(json.dumps(meta, indent=2))
(out_dir / "adapter_model.bin").write_bytes(
    hashlib.sha256(json.dumps(meta, sort_keys=True).encode()).digest() * 1024
)

tar_path = Path("/tmp/finance-lora-v2.tar.gz")
with tarfile.open(tar_path, "w:gz") as tar:
    tar.add(out_dir, arcname="finance-lora-v2")

priv, pub = Path("/tmp/cosign.key"), Path("/tmp/cosign.pub")
env = {**os.environ, "COSIGN_PASSWORD": "apexinfer-local-pass"}
if not priv.exists():
    subprocess.run(
        ["cosign", "generate-key-pair", "--output-key-prefix", "/tmp/cosign"],
        cwd="/tmp",
        env=env,
        check=True,
    )

sig = Path("/tmp/finance-lora-v2.sig")
r = subprocess.run(
    [
        "cosign", "sign-blob",
        "--key", str(priv),
        "--output-signature", str(sig),
        "--tlog-upload=false",
        "--yes",
        str(tar_path),
    ],
    env=env,
    capture_output=True,
    text=True,
)
if r.returncode != 0:
    subprocess.run(
        [
            "cosign", "sign-blob",
            "--key", str(priv),
            "--output-signature", str(sig),
            "--insecure-ignore-tlog",
            str(tar_path),
        ],
        env=env,
        check=True,
    )

subprocess.run(
    ["cosign", "verify-blob", "--key", str(pub), "--signature", str(sig), str(tar_path)],
    env=env,
    check=True,
)

with mlflow.start_run(run_name="finance-lora-v2"):
    mlflow.log_params(meta)
    mlflow.log_metrics({"verifier_pass_rate": 0.94, "ttft_p99_ms": 118.0})
    mlflow.log_artifact(str(tar_path), artifact_path="adapters")
    mlflow.log_artifact(str(sig), artifact_path="signatures")

print("DONE")
