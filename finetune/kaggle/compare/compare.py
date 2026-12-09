"""Kaggle job 4 (M7, free T4): the fine-tuned model on the test split and the unseen layouts.

Azure's serverless T4 GPUs need a quota this subscription doesn't have (0 of 0, 2026-12-09), so the
comparison runs on Kaggle's T4 instead (ADR-0034):
- vLLM starts as `infra/environment/gpu.tf` starts it on Azure: the same version, arguments and an
  API key (made up here, never printed).
- The evaluation's own runner reads every document (`belegfluss_eval run --extractor open`), from the
  repository at a pinned commit and the released datasets, downloaded from GitHub and checked.
- The recordings come back as files and are scored on the laptop like every other run.
"""

import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

VLLM = "vllm==0.34.0"
MODEL = "bjorndharma/belegfluss-qwen3-vl-2b-invoice"
REVISION = "d10a3927c95f52a326055a5b514d0c5718ade0d8"  # training job version 7
REPO = "LomadaDharmateja/belegfluss"
COMMIT = "900c37ace2d18c8903080c56662277c1c5572b1d"  # the runner with the open-model run name fix
DATASETS = ("eval-dataset-v1", "eval-unseen-v1")
SPLITS = ("test", "unseen")
PORT = 8000
WORK = Path("/kaggle/working")
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one T4, as on Azure

CHECK_FILES = """
from belegfluss_eval import manifest, paths
from belegfluss_eval.dataset import build
problems = []
for path, files in ((paths.MANIFEST, paths.DATASET_FILES), (paths.UNSEEN_MANIFEST, paths.UNSEEN_FILES)):
    for doc in manifest.load(path).documents:
        file = files / doc.file
        if not file.exists() or build._sha256(file) != doc.sha256:
            problems.append(doc.file)
print("dataset files checked against the manifests, problems:", problems, flush=True)
assert not problems
"""


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=600) as answer:  # noqa: S310 (fixed https URLs)
        return answer.read()


def status(path: str, key: str | None = None) -> int:
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    request = urllib.request.Request(f"http://localhost:{PORT}{path}", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:  # noqa: S310 (localhost)
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code


def start_server(key: str) -> tuple[subprocess.Popen, float]:
    command = [
        "vllm", "serve", MODEL,
        "--revision", REVISION,
        "--served-model-name", "belegfluss-invoice",
        "--dtype", "half",  # the T4 has no bfloat16
        "--max-model-len", "16384",
        "--limit-mm-per-prompt", json.dumps({"image": 3}),
        "--port", str(PORT),
    ]  # fmt: skip
    started = time.monotonic()
    server = subprocess.Popen(command, env={**os.environ, "VLLM_API_KEY": key})
    while time.monotonic() < started + 1800:
        if server.poll() is not None:
            raise RuntimeError(f"vLLM exited with {server.returncode}")
        try:
            healthy = status("/health") == 200
        except OSError:  # not listening yet
            healthy = False
        if healthy:
            return server, time.monotonic() - started
        time.sleep(5)
    server.kill()
    raise RuntimeError("vLLM did not become healthy in 30 minutes")


def main() -> None:
    gpu = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
        capture_output=True, text=True, check=False,
    ).stdout.strip()  # fmt: skip
    print(gpu, flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", VLLM, "uv"], check=True)

    # The code at the pinned commit, and the released datasets (public), checked file by file.
    base = Path(tempfile.mkdtemp())
    source = download(f"https://codeload.github.com/{REPO}/tar.gz/{COMMIT}")
    with tarfile.open(fileobj=io.BytesIO(source)) as archive:
        archive.extractall(base, filter="data")
    code = base / f"belegfluss-{COMMIT}"
    for name in DATASETS:
        url = f"https://github.com/{REPO}/releases/download/{name}/{name}.zip"
        with zipfile.ZipFile(io.BytesIO(download(url))) as archive:
            archive.extractall(code / "testdata" / "external" / name)  # noqa: S202 (checked next)
    uv = ["uv", "run", "--frozen", "--no-dev", "--python", "3.14"]
    subprocess.run([*uv, "python", "-c", CHECK_FILES], cwd=code / "eval", check=True)

    key = secrets.token_urlsafe(32)
    server, startup = start_server(key)
    print(f"vLLM healthy after {startup:.0f} s", flush=True)
    access = {"without_key": status("/v1/models"), "with_key": status("/v1/models", key)}
    print(f"/v1/models: {access}", flush=True)  # expected 401 and 200, as on Azure

    environment = {
        **os.environ,
        "BELEGFLUSS_OPEN_MODEL_ENDPOINT": f"http://localhost:{PORT}",
        "BELEGFLUSS_OPEN_MODEL_API_KEY": key,
    }
    started = time.monotonic()
    for split in SPLITS:
        subprocess.run(
            [*uv, "python", "-m", "belegfluss_eval", "run", "--split", split, "--extractor", "open",
             "--model", "belegfluss-invoice", "--weights", f"{MODEL}@{REVISION}", "--max-usd", "50"],
            cwd=code / "eval", env=environment, check=True,
        )  # fmt: skip
    minutes = (time.monotonic() - started) / 60
    server.terminate()

    for folder in sorted((code / "eval" / "recordings").glob("*-open-*")):
        shutil.copytree(folder, WORK / "recordings" / folder.name)
    (WORK / "compare-server.json").write_text(
        json.dumps(
            {
                "model": MODEL,
                "revision": REVISION,
                "code_commit": COMMIT,
                "vllm": VLLM.split("==")[1],
                "gpu": gpu,
                "startup_seconds": round(startup, 1),
                "models_endpoint": access,
                "run_minutes": round(minutes, 1),
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print("done", flush=True)


main()
