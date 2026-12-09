"""LoRA fine-tuning of a small vision-language model on the Belegfluss training data (M7, ADR-0033).

Runs on one Kaggle T4 (16 GB, no bfloat16), with Hugging Face Transformers and PEFT:
- The model gets exactly the API's prompt (`belegfluss.extraction.prompt`): the system instructions,
  the text layer, then the page images. It learns to answer with the target JSON.
- Loss on the answer only: every token of the prompt is masked.
- LoRA on the language model's linear layers; the vision encoder stays frozen.
- Optional 4-bit base (QLoRA) if 16 GB is not enough; the merge always uses the 16-bit base.
- After training: the adapter and the merged model, saved and (with `--push`) uploaded to Hugging
  Face with the token from the Kaggle secret HF_TOKEN. The token is never printed.

    python train.py --data /kaggle/input/<dataset> --config config.json --card MODEL_CARD.md --push <user>/<repo>
"""

import argparse
import json
import math
import random
import time
from pathlib import Path
from typing import Any

import torch
from PIL import Image


def conversation(
    record: dict, instructions: str, data: Path, with_answer: bool
) -> tuple[list[dict], list[Image.Image]]:
    """The chat as the processor's template wants it, and the images in the same order."""
    images = [Image.open(data / name).convert("RGB") for name in record["images"]]
    user = [{"type": "text", "text": record["text"]}] + [{"type": "image"} for _ in images]
    chat = [
        {"role": "system", "content": [{"type": "text", "text": instructions}]},
        {"role": "user", "content": user},
    ]
    if with_answer:
        answer = json.dumps(record["target"], ensure_ascii=False, separators=(",", ":"))
        chat.append({"role": "assistant", "content": [{"type": "text", "text": answer}]})
    return chat, images


class Examples(torch.utils.data.Dataset):
    def __init__(self, path: Path) -> None:
        self.records = [json.loads(line) for line in path.open(encoding="utf-8")]

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, index: int) -> dict:
        return self.records[index]


class Collator:
    """One document per batch: tokens, pixels, and labels that are -100 except for the answer.

    The model computes logits only for the answer (`logits_to_keep`). Logits over the whole
    vocabulary (~152k) for a 9k-token prompt would need ~5.5 GB in float32: too much for a T4.
    The answer is the end of the sequence, so it keeps the last positions: the answer, plus the
    position before it, whose logits predict the answer's first token. The labels are cut to
    the same positions; the loss shifts them by one as usual, so it is unchanged.
    """

    def __init__(self, processor: Any, instructions: str, data: Path, max_length: int) -> None:
        self.processor, self.instructions, self.data, self.max_length = processor, instructions, data, max_length

    def __call__(self, batch: list[dict]) -> dict[str, Any]:
        (record,) = batch
        full, images = conversation(record, self.instructions, self.data, with_answer=True)
        prompt, _ = conversation(record, self.instructions, self.data, with_answer=False)
        text = self.processor.apply_chat_template(full, tokenize=False)
        prompt_text = self.processor.apply_chat_template(prompt, tokenize=False, add_generation_prompt=True)
        if not text.startswith(prompt_text):
            raise RuntimeError("the chat template changed the prompt when the answer was added")
        encoded = self.processor(text=[text], images=images or None, return_tensors="pt")
        prompt_length = self.processor(text=[prompt_text], images=images or None, return_tensors="pt")[
            "input_ids"
        ].shape[1]
        if encoded["input_ids"].shape[1] > self.max_length:
            raise RuntimeError(f"{record['id']}: {encoded['input_ids'].shape[1]} tokens > {self.max_length}")
        labels = encoded["input_ids"].clone()
        labels[:, :prompt_length] = -100
        keep = labels.shape[1] - prompt_length + 1
        encoded["labels"] = labels[:, -keep:]
        encoded["logits_to_keep"] = keep
        return dict(encoded)


def check_longest(model: Any, collator: Collator, records: list[dict]) -> None:
    """One forward and backward pass on the longest training document, before hours of training.

    If the worst case doesn't fit the GPU, the job fails in minutes. Prints its size and the peak memory.
    """
    lengths = [collator([record])["input_ids"].shape[1] for record in records]
    longest = records[lengths.index(max(lengths))]
    batch = {
        key: value.to(model.device) if torch.is_tensor(value) else value for key, value in collator([longest]).items()
    }
    model.train()  # gradient checkpointing only works in training mode
    torch.cuda.reset_peak_memory_stats()
    with torch.autocast("cuda", dtype=torch.float16):
        loss = model(**batch).loss
    loss.backward()
    model.zero_grad(set_to_none=True)
    peak = torch.cuda.max_memory_allocated() / 2**30
    print(f"longest document {longest['id']}: {max(lengths)} tokens, peak GPU memory {peak:.1f} GiB", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out", default=Path("out"), type=Path)
    parser.add_argument("--push", help="Hugging Face repo for the merged model, e.g. user/name")
    parser.add_argument("--card", type=Path, help="model card, uploaded as the repo's README.md")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))

    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
    from torch.nn.attention import SDPBackend, sdpa_kernel
    from transformers import (
        AutoModelForImageTextToText,
        AutoProcessor,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
        set_seed,
    )
    from transformers.integrations import sdpa_attention

    # Attention on a T4: it has no FlashAttention. With grouped-query attention and no padding mask, Transformers
    # asks PyTorch's SDPA for `enable_gqa`, which can leave only the math kernel: a float32 attention matrix of
    # 16 heads x n x n, 3 GB for a 7k-token document (Kaggle version 5 ran out of memory there). Repeating the
    # key/value heads instead lets the memory-efficient kernel run, and `sdpa_kernel` below allows only that kernel,
    # so anything else is an error at once, not a slow fallback that runs out of memory hours later.
    sdpa_attention.use_gqa_in_sdpa = lambda *args: False

    set_seed(config["seed"])
    random.seed(config["seed"])
    base = config["base_model"]
    revision = config["base_revision"]
    instructions = (args.data / "instructions.txt").read_text(encoding="utf-8")
    processor = AutoProcessor.from_pretrained(base, revision=revision)

    quantization = None
    if config["four_bit"]:
        quantization = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16
        )
    model = AutoModelForImageTextToText.from_pretrained(
        base, revision=revision, dtype=torch.float16, quantization_config=quantization, device_map={"": 0}
    )
    if config["four_bit"]:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    lora = LoraConfig(
        r=config["lora_r"],
        lora_alpha=config["lora_alpha"],
        lora_dropout=config["lora_dropout"],
        target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    train = Examples(args.data / "train.jsonl")
    validation = Examples(args.data / "validation.jsonl")
    collator = Collator(processor, instructions, args.data, config["max_length"])
    steps = math.ceil(len(train) * config["epochs"] / config["gradient_accumulation"])
    print(f"train {len(train)}, validation {len(validation)}, optimizer steps {steps}", flush=True)
    training = TrainingArguments(
        output_dir=str(args.out / "checkpoints"),
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=config["gradient_accumulation"],
        num_train_epochs=config["epochs"],
        learning_rate=config["learning_rate"],
        lr_scheduler_type="cosine",
        warmup_steps=0.05,  # Transformers 5: a fraction of all steps (warmup_ratio is gone)
        weight_decay=0.0,
        max_grad_norm=1.0,
        fp16=True,  # T4: no bfloat16
        logging_steps=10,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        remove_unused_columns=False,
        dataloader_num_workers=2,
        report_to=[],
        seed=config["seed"],
    )
    started = time.monotonic()
    trainer = Trainer(model=model, args=training, train_dataset=train, eval_dataset=validation, data_collator=collator)
    with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
        check_longest(model, collator, train.records)
        trainer.train()
    minutes = (time.monotonic() - started) / 60
    adapter = args.out / "adapter"
    trainer.model.save_pretrained(adapter)
    history = [entry for entry in trainer.state.log_history if "loss" in entry or "eval_loss" in entry]
    (args.out / "training.json").write_text(
        json.dumps({"config": config, "minutes": round(minutes, 1), "history": history}, indent=1),
        encoding="utf-8",
    )
    print(f"trained in {minutes:.0f} minutes", flush=True)

    # Merge into the 16-bit base on the CPU, so vLLM serves one plain model (no LoRA flags).
    del model, trainer
    torch.cuda.empty_cache()
    full = AutoModelForImageTextToText.from_pretrained(base, revision=revision, dtype=torch.float16)
    merged = PeftModel.from_pretrained(full, adapter).merge_and_unload()
    merged_dir = args.out / "merged"
    merged.save_pretrained(merged_dir, safe_serialization=True)
    processor.save_pretrained(merged_dir)
    print("merged model saved", flush=True)

    if args.push:
        from huggingface_hub import HfApi
        from kaggle_secrets import UserSecretsClient

        api = HfApi(token=UserSecretsClient().get_secret("HF_TOKEN"))
        api.create_repo(args.push, exist_ok=True, private=False)
        if args.card and args.card.exists():
            (merged_dir / "README.md").write_text(args.card.read_text(encoding="utf-8"), encoding="utf-8")
        commit = api.upload_folder(repo_id=args.push, folder_path=str(merged_dir), commit_message="M7 fine-tune")
        api.upload_folder(
            repo_id=args.push, folder_path=str(adapter), path_in_repo="adapter", commit_message="LoRA adapter"
        )
        api.upload_file(
            repo_id=args.push, path_or_fileobj=str(args.out / "training.json"), path_in_repo="training.json"
        )
        print(f"pushed {args.push} at {commit.oid}", flush=True)


if __name__ == "__main__":
    main()
