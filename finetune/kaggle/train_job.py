"""Kaggle job 2 (M7, free T4): LoRA fine-tuning, the merge, and the upload to Hugging Face.

Needs the Kaggle secret HF_TOKEN attached to this notebook (a Hugging Face write token, set by the
owner; never printed). Inputs: the datasets `belegfluss-finetune-v1` and `belegfluss-finetune-code`.
"""

import subprocess
import sys
from pathlib import Path

PACKAGES = [
    "transformers==5.27.0",
    "peft==0.22.0",
    "accelerate==1.16.0",
    "bitsandbytes==0.50.2",
    "huggingface_hub==2.6.0",
]
REPO = "HF_USER/belegfluss-qwen3-vl-2b-invoice"  # replaced at push time with the owner's account


def find(name: str) -> Path:
    return next(Path("/kaggle/input").rglob(name)).parent


subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", *PACKAGES], check=True)
data, code = find("train.jsonl"), find("train.py")
subprocess.run(
    [sys.executable, str(code / "train.py"), "--data", str(data), "--config",
     str(code / "config.json"), "--out", "/kaggle/working/out", "--push", REPO],
    check=True,
)  # fmt: skip
