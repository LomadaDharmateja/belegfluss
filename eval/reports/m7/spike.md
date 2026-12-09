# M7 spike: untrained candidates on a Kaggle T4 (2026-12-08)

**Question:** can vLLM serve Qwen3-VL in float16 on a T4, and how well do the untrained models read our documents? This
gives the "before fine-tuning" numbers ([ADR-0033](../../../docs/decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)).

**Setup:**
- **The job:** `finetune/kaggle/spike/`, Kaggle notebook version 2 (version 1 sat in the free GPU queue for 2 h and was
  cancelled).
- **The documents:** the first 60 validation documents of `finetune-v1`: 30 official and 30 synthetic, including photo
  and scan variants.
- **Served like Azure:** `finetune/predict.py` starts vLLM's OpenAI-compatible server on one GPU and sends each document
  exactly as the API does: the same instructions, text layer, page images and strict JSON schema.
- **Scored on the laptop** with the production mapping and checks (`belegfluss_eval finetune-score`).

**The machine (from the job log):**
- 1 of 2 Tesla T4 (`CUDA_VISIBLE_DEVICES=0`)
- driver 580.178.04, CUDA 13.0
- torch 2.14.0+cu130, vLLM 0.34.0
- attention backend `TRITON_ATTN`

## Results

| Candidate | Served? | Why not | Weights on GPU |
|---|---|---|---|
| **Qwen3-VL-2B-Instruct** | **yes**: 60 of 60 answered | n/a | 4.08 GiB, KV cache 8.41 GiB (60,928 tokens, 3.7× a 16k request) |
| Qwen3-VL-4B-Instruct | no | KV cache 2.03 GiB < 2.25 GiB needed for a 16,384-token request (max about 14,784) | 8.44 GiB |
| Qwen3.5-2B | no | FlashInfer's JIT build of a norm kernel failed for the T4 (`ld returned 1`) | n/a |

**Qwen3-VL-2B, zero-shot** (`spike-predictions-qwen3-vl-2b.jsonl`, `spike-server-qwen3-vl-2b.json`):

| Measure | Value |
|---|---|
| **Document accuracy** | **15.0 %** (95 % CI 8.1–26.1 %), n = 60 |
| By source | official 0 % of 30, synthetic 30 % of 30 |
| Fields | number 95 %, issue date 88 %, due date 70 %, currency 97 %, seller name 48 %, seller VAT ID 62 %, buyer name 48 %, IBAN 92 %, net 87 %, VAT 93 %, gross 88 %, due 90 %, VAT breakdown 78 %, line count 85 % |
| Finished | 58 `stop`, 2 `length` (ran into the 4,000-token output limit) |
| Seconds per document | p50 21.5, p95 40.6, max 208.7 (the runaway answers) |
| Tokens | prompt median 2,505 (max 7,776); answer median 649 |
| Server start | 240 s, including the model download (3.96 GiB) and graph capture |

## What goes wrong (read from the answers)

1. **Placeholder names.** The KoSIT test files use placeholders like `[Seller name]`. The model "cleans" them to
   `Seller name`, so every official document fails on the names. That is a convention of the test data, not a reading
   error, and the fine-tune learns it.
2. **Tax number vs VAT ID.** It puts the German tax number (`12/345/67890`) into the VAT-ID field.
3. **A due date** where the invoice has none: it copies the issue date.
4. **Two runaway answers** that hit the output limit.

## Decision

- **Qwen3-VL-2B** is the model for the fine-tune.
- **The plan's rule** was "2B unless 4B is clearly better". The 4B can't serve our 16k context on a T4 in 16-bit, and
  its accuracy was not measured.
- **4B would need one of these:** a shorter context (about 12k still fits the longest prompt, 7,776 tokens, plus the
  4,000-token output limit), an 8-bit KV cache, or a bigger GPU.
- **Speed:** generation runs at about 30 tokens/s, so the 2B already takes about 21 s per document. A 4B reads about
  twice the weights per token, so expect it to be roughly twice as slow. This is an estimate, not measured.
