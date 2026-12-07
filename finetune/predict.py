"""Serve a model with vLLM on one GPU and answer the validation documents (M7, ADR-0033).

Runs on a Kaggle T4 (16 GB, no bfloat16). It starts vLLM's OpenAI-compatible server, exactly as
Azure will run it, and sends each document the way the API does (`belegfluss.extraction.open_model`):
the system instructions, the text layer, then the page images, with the strict JSON schema.

    python predict.py --model Qwen/Qwen3-VL-2B-Instruct --data /kaggle/input/<dataset> --limit 60

Writes `predictions-<name>.jsonl` (one answer per document, with seconds and tokens) and
`server-<name>.json` (start-up time, versions). Scoring happens on the laptop with the production
code (`belegfluss_eval finetune-score`), so this file needs no project code.
"""

import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

PORT = 8000
MAX_MODEL_LEN = 16384
MAX_OUTPUT_TOKENS = 4000  # the API's open_model.MAX_OUTPUT_TOKENS


def _media_type(name: str) -> str:
    return "image/png" if name.endswith(".png") else "image/jpeg"


def messages(record: dict, instructions: str, data: Path) -> list[dict]:
    """Like `belegfluss.extraction.prompt.chat_messages`: text layer first, then the images."""
    content: list[dict] = [{"type": "text", "text": record["text"]}]
    for name in record["images"]:
        encoded = base64.b64encode((data / name).read_bytes()).decode("ascii")
        url = f"data:{_media_type(name)};base64,{encoded}"
        content.append({"type": "image_url", "image_url": {"url": url}})
    return [{"role": "system", "content": instructions}, {"role": "user", "content": content}]


def start_server(model: str, revision: str | None, extra: list[str]) -> tuple[subprocess.Popen, float]:
    command = [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", model,
        "--served-model-name", "belegfluss-invoice",
        "--dtype", "half",  # the T4 has no bfloat16
        "--max-model-len", str(MAX_MODEL_LEN),
        "--limit-mm-per-prompt", json.dumps({"image": 3}),
        "--port", str(PORT),
        *(["--revision", revision] if revision else []),
        *extra,
    ]  # fmt: skip
    started = time.monotonic()
    server = subprocess.Popen(command)
    deadline = started + 1800
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"vLLM exited with {server.returncode}")
        try:
            with urllib.request.urlopen(f"http://localhost:{PORT}/health", timeout=5) as answer:
                if answer.status == 200:
                    return server, time.monotonic() - started
        except OSError:
            pass
        time.sleep(5)
    server.kill()
    raise RuntimeError("vLLM did not become healthy in 30 minutes")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Hugging Face repo or local folder")
    parser.add_argument("--revision")
    parser.add_argument("--name", required=True, help="short name for the output files")
    parser.add_argument("--data", required=True, type=Path, help="the finetune-v1 folder")
    parser.add_argument("--split", default="validation")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--vllm-arg", action="append", default=[], help="extra server argument")
    args = parser.parse_args()

    from openai import OpenAI  # installed with vLLM

    instructions = (args.data / "instructions.txt").read_text(encoding="utf-8")
    schema = json.loads((args.data / "schema.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for line in (args.data / f"{args.split}.jsonl").open(encoding="utf-8")]
    if args.limit:
        records = records[: args.limit]

    server, startup = start_server(args.model, args.revision, args.vllm_arg)
    client = OpenAI(base_url=f"http://localhost:{PORT}/v1", api_key="local", timeout=300)
    try:
        with Path(f"predictions-{args.name}.jsonl").open("w", encoding="utf-8") as out:
            answer_all(client, records, instructions, schema, args.data, out)
    finally:
        server.terminate()
    import vllm

    Path(f"server-{args.name}.json").write_text(
        json.dumps(
            {
                "model": args.model,
                "revision": args.revision,
                "startup_seconds": round(startup, 1),
                "vllm": vllm.__version__,
                "documents": len(records),
            },
            indent=1,
        ),
        encoding="utf-8",
    )


def answer_all(client: Any, records: list[dict], instructions: str, schema: dict, data: Path, out: Any) -> None:
    """One request per document, as the API sends it; a failure is recorded and the run goes on."""
    for number, record in enumerate(records, start=1):
        started = time.perf_counter()
        result: dict = {"id": record["id"]}
        try:
            response = client.chat.completions.create(
                model="belegfluss-invoice",
                messages=messages(record, instructions, data),
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "ExtractedInvoice", "schema": schema, "strict": True},
                },
                max_tokens=MAX_OUTPUT_TOKENS,
                temperature=0,
            )
            choice = response.choices[0]
            result |= {
                "answer": choice.message.content,
                "finish_reason": choice.finish_reason,
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
            }
        except Exception as exc:  # noqa: BLE001 (any server error is recorded)
            result["error"] = type(exc).__name__
        result["seconds"] = round(time.perf_counter() - started, 2)
        out.write(json.dumps(result) + "\n")
        out.flush()
        status = result.get("finish_reason") or result.get("error")
        print(f"{number:>4}/{len(records)} {record['id']:<40} {result['seconds']:>6.1f}s {status}", flush=True)


if __name__ == "__main__":
    main()
