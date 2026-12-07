"""Kaggle job 3 (M7, free T4): the fine-tuned model on every validation document, served by vLLM
from its Hugging Face revision exactly as Azure will serve it.
"""

import subprocess
import sys
from pathlib import Path

VLLM = "vllm==0.34.0"
MODEL = "HF_USER/belegfluss-qwen3-vl-2b-invoice"  # replaced at push time
REVISION = "HF_REVISION"  # the commit printed by the training job, replaced at push time


def find(name: str) -> Path:
    return next(Path("/kaggle/input").rglob(name)).parent


subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", VLLM], check=True)
data, code = find("train.jsonl"), find("predict.py")
subprocess.run(
    [sys.executable, str(code / "predict.py"), "--model", MODEL, "--revision", REVISION,
     "--name", "finetuned", "--data", str(data)],
    check=True,
)  # fmt: skip
