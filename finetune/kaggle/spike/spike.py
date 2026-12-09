"""Kaggle job 1 (M7 spike, free T4): can vLLM serve Qwen3-VL in float16 on a T4, and how well do the
untrained models read the validation documents? Gives the "before fine-tuning" numbers.

Kaggle runs this file as is (no arguments). Inputs: the datasets `belegfluss-finetune-v1` (data) and
`belegfluss-finetune-code` (predict.py, train.py, config.json). Outputs in /kaggle/working.
"""

import os
import subprocess
import sys
from pathlib import Path

VLLM = "vllm==0.34.0"
LIMIT = "60"
CANDIDATES = [
    ("qwen3-vl-2b", "Qwen/Qwen3-VL-2B-Instruct", "89644892e4d85e24eaac8bacfd4f463576704203"),
    ("qwen3-vl-4b", "Qwen/Qwen3-VL-4B-Instruct", "ebb281ec70b05090aa6165b016eac8ec08e71b17"),
    ("qwen3.5-2b", "Qwen/Qwen3.5-2B", "15852e8c16360a2fea060d615a32b45270f8a8fc"),
]
WORKING = "/kaggle/working"
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one T4, as on Azure (Kaggle gives two)


def find(name: str) -> Path:
    return next(Path("/kaggle/input").rglob(name)).parent


subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", VLLM], check=True)
subprocess.run(
    [sys.executable, "-c", "import torch, vllm; print('torch', torch.__version__, 'cuda', torch.version.cuda, "
     "'available', torch.cuda.is_available(), 'vllm', vllm.__version__)"],
    check=False,
)  # fmt: skip
data, code = find("train.jsonl"), find("predict.py")
print("data", data, "images", (data / "images").is_dir(), flush=True)
for name, model, revision in CANDIDATES:
    # Each model in its own server; a failure is recorded and the next one runs.
    result = subprocess.run(
        [sys.executable, str(code / "predict.py"), "--model", model, "--revision", revision,
         "--name", name, "--data", str(data), "--limit", LIMIT],
        check=False,
        cwd=WORKING,
    )  # fmt: skip
    print(f"{name}: exit {result.returncode}", flush=True)
