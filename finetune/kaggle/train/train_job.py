"""Kaggle job 2 (M7, free T4): LoRA fine-tuning, the merge, and the upload to Hugging Face.

Needs the Kaggle secret HF_TOKEN attached to this notebook (a Hugging Face write token, set by the
owner; never printed). Inputs: the datasets `belegfluss-finetune-v1` and `belegfluss-finetune-code`.
"""

import os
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
REPO = "bjorndharma/belegfluss-qwen3-vl-2b-invoice"
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one T4: no DataParallel over Kaggle's second GPU


def find(name: str) -> Path:
    return next(Path("/kaggle/input").rglob(name)).parent


ACCOUNT_CHECK = """
from huggingface_hub import HfApi
from kaggle_secrets import UserSecretsClient
me = HfApi(token=UserSecretsClient().get_secret("HF_TOKEN")).whoami()
role = me.get("auth", {}).get("accessToken", {}).get("role")
print("Hugging Face account", me["name"], "token role", role, flush=True)
assert me["name"] == REPO_OWNER, "HF_TOKEN belongs to another account"
assert role in ("write", "fineGrained"), "HF_TOKEN cannot write"
"""

subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", *PACKAGES], check=True)
# Kaggle's preinstalled `datasets` wants huggingface_hub < 2, Transformers 5.27 wants >= 2.4, and the
# Trainer imports `datasets` when it is there. The job doesn't use it (as in the CPU check): remove it.
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "datasets"], check=True)
subprocess.run(
    [sys.executable, "-c", "import torch, transformers, peft, huggingface_hub as h; print('torch', torch.__version__, "
     "'transformers', transformers.__version__, 'peft', peft.__version__, 'hub', h.__version__)"],
    check=True,
)  # fmt: skip
# Fail in a minute, not after hours of training, if the secret is missing or read-only.
check = ACCOUNT_CHECK.replace("REPO_OWNER", repr(REPO.split("/")[0]))
subprocess.run([sys.executable, "-c", check], check=True)
data, code = find("train.jsonl"), find("train.py")
subprocess.run(
    [sys.executable, str(code / "train.py"), "--data", str(data), "--config", str(code / "config.json"),
     "--card", str(code / "MODEL_CARD.md"), "--out", "/kaggle/working/out", "--push", REPO],
    check=True,
)  # fmt: skip
