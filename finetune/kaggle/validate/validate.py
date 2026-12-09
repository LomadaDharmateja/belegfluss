"""Kaggle job 3 (M7, free T4): the fine-tuned model on every validation document, served by vLLM
from its Hugging Face revision exactly as Azure will serve it.
"""

import os
import subprocess
import sys
from pathlib import Path

VLLM = "vllm==0.34.0"
MODEL = "bjorndharma/belegfluss-qwen3-vl-2b-invoice"
REVISION = "d10a3927c95f52a326055a5b514d0c5718ade0d8"  # training job v7: merged model, adapter, training.json
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one T4, as on Azure


def find(name: str) -> Path:
    return next(Path("/kaggle/input").rglob(name)).parent


subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", VLLM], check=True)
data, code = find("train.jsonl"), find("predict.py")
subprocess.run(
    [sys.executable, str(code / "predict.py"), "--model", MODEL, "--revision", REVISION,
     "--name", "finetuned", "--data", str(data)],
    check=True,
    cwd="/kaggle/working",
)  # fmt: skip
