# ADR-0033: Fine-tune a small open model on Kaggle, publish it on Hugging Face, serve it with vLLM on a serverless GPU

- **Status:** Accepted (2026-12-07). Where to train, where the model lives and where it is served were decided by the
  owner. The choice of model is made by the spike.
  - **Decision 5 (serving on Azure) is superseded for M7 by
    [ADR-0034](0034-comparison-on-kaggle-no-azure-gpu-quota.md):** the subscription has no serverless T4 quota, so the
    comparison runs on Kaggle.
- **Date:** 2026-12-07
- **Milestone:** M7
- **Related:**
  - [ADR-0016](0016-ai-extraction-azure-openai-verified-by-code.md) (the extractor today)
  - [ADR-0018](0018-evaluation-dataset-metrics-and-gate.md) (the evaluation)
  - [ADR-0008](0008-test-data-sourcing-and-licensing.md) (test data)
  - [ADR-0034](0034-comparison-on-kaggle-no-azure-gpu-quota.md) (the comparison on Kaggle: no Azure GPU quota)
  - [ADR-0035](0035-open-model-not-in-prod.md) (not in prod: the comparison's verdict)

## Context

- **PLAN.md M7 asks for:**
  - a LoRA fine-tune of a small open vision-language model, on the dev split plus synthetic data (never the test
    split, never user data)
  - serving it with vLLM behind an OpenAI-compatible endpoint
  - a comparison with Azure OpenAI on accuracy, latency and cost per document
  - the GPU cost estimate first
- **Today:**
  - `gpt-5.4-mini` reads documents without structured data.
  - Test split: 71.7 % document accuracy, $0.0054 per document, 2.9 s at the median (`eval/reports/test-final.md`).
- **The budget:** the careful path is about €12–15 for the whole project, and about €3.11 is spent.

## Facts checked (2026-12-07)

**Azure serverless GPUs (Container Apps):**
- **Regions:** Sweden Central has T4 and A100; North Europe (our environment) is not listed
  ([overview](https://learn.microsoft.com/azure/container-apps/gpu-serverless-overview)).
- **Quota:** "pay-as-you-go customers have A100 and T4 quota enabled by default" (same page).
  - **Not for this subscription:** both were 0 on 2026-12-09 (ADR-0034).
- **Scaling and billing:**
  - Scale to zero is supported, and "Idle usage charges don't apply to serverless GPU apps"
    ([billing](https://learn.microsoft.com/azure/container-apps/billing)).
  - GPU prices come "in addition to the active usage vCPU and RAM prices"
    ([pricing](https://azure.microsoft.com/pricing/details/container-apps/)).
- **The T4 profile** (`az containerapp env workload-profile list-supported -l swedencentral`):
  - `Consumption-GPU-NC8as-T4`: 8 vCPU, 56 GiB, 1 T4 with 16 GB
- **Prices** ([Azure Retail Prices API](https://prices.azure.com/api/retail/prices), Sweden Central, USD):
  - T4 GPU: $0.000095/s
  - vCPU: $0.000024/s
  - memory: $0.000003/GiB-s
  - **A full T4 replica costs at most $1.64 an hour.**
- **GPU VMs and Azure ML:** they would need a compute quota request first; `Microsoft.Compute` isn't even registered
  on the subscription.

**Models:**

| Model | Licence | vLLM | Note |
|---|---|---|---|
| **Qwen3-VL-2B-Instruct** | apache-2.0 | documented (`vllm serve`) | `Qwen3VLForConditionalGeneration` |
| Qwen3-VL-4B-Instruct | apache-2.0 | documented | about 9 GB in 16-bit: tight on a 16 GB T4 |
| Qwen3.5-2B | apache-2.0 | its card asked for vLLM nightly (Feb 2026) | hybrid attention: Triton kernels unproven on a T4 |
| Gemma 4 E4B | apache-2.0 | not on its card | a reported vLLM failure on Turing GPUs |
| Gemma 3 4B | Gemma terms, gated | yes | rejected for its terms |

Sources: the Hugging Face model cards, read 2026-12-07.

**vLLM:**
- Needs "compute capability 7.5 or higher (e.g., T4…)"
  ([installation](https://docs.vllm.ai/en/latest/getting_started/installation/gpu.html)).
- JSON-schema structured outputs on the OpenAI-compatible server
  ([structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs.html)).
- Request logging is off by default.
- Version 0.34.0, image `vllm/vllm-openai:v0.34.0` (about 10 GB compressed), pinned by digest.

**Kaggle:** 30 GPU hours a week, as the owner's account shows (`kaggle quota`, 2026-12-08). The free GPU is two
T4s (the P100 is retired); each job uses one, like Azure. Its queue can hold a job for hours.

**Our data:**
- **All eight layouts of the test split** (four KoSIT looks, four synthetic templates) **also appear in the dev
  split.** A model trained on them is tested on layouts it has seen.
- **The data is licence-clean:** KoSIT suite Apache-2.0, plus our own generator (ADR-0008). So a model trained on it
  can be published.

## Options

| Question | Options | Chosen |
|---|---|---|
| **Where to train** | **Kaggle T4, free** · Azure Container Apps A100, about €4–8 (jobs on GPU unconfirmed) · Azure ML or a GPU VM (quota request first) | Kaggle (owner) |
| **Where the model lives** | **public on Hugging Face** · private in Azure Storage (a custom image that downloads with the managed identity) | Hugging Face (owner) |
| **Where it is served** | **Container Apps serverless T4, Sweden Central** · only inside a Kaggle notebook (€0, but no production serving) | serverless T4 (owner) |
| **How to train** | **Transformers + PEFT (LoRA), 16-bit base** · 4-bit base (QLoRA), if 16 GB is not enough · Unsloth | Transformers + PEFT |
| **How to serve** | **one merged model** · the base model plus a LoRA adapter (`--enable-lora`) | merged: no adapter flags, one artifact |

## Decision

1. **Training data** (`eval/src/belegfluss_eval/dataset/training.py`):
   - **What goes in:**
     - the 38 official files of the dev split, in all four looks
     - 800 new synthetic invoices from their own seed (none equal to a labelled one)
     - photos and scans of page 1 for about a quarter of them
   - **Never used:** the test split's files and invoices.
     - **Correction (2026-12-10):** true for files, not for invoices. The KoSIT suite has most invoices as UBL and
       as CII, and M3 split by file: 13 of the 35 test cases were in training in the other syntax (16 of 61 official
       test documents). The effect was small; see the overlap section of
       [m7-comparison.md](../../eval/reports/m7-comparison.md).
   - **Production code makes the inputs:** they come from the API's own code (`prepare`, `prompt`).
   - **Only what is visible:** a document longer than the 3 pages the model sees keeps only the lines printed on
     those pages, and is left out if its total isn't on them.
   - **Validation:** 15 % of whole groups (an official file with all its renderings).
   - **Result:** 991 training and 178 validation examples.
2. **Unseen layouts** (`dataset/unseen.py`, release asset `eval-unseen-v1`):
   - Two new templates (`shop-de`, `agency-en`), 47 documents, used only for scoring.
   - This is the honest number for invoices from real suppliers.
3. **The spike, on Kaggle and free:** zero-shot Qwen3-VL-2B vs 4B (and Qwen3.5-2B if it runs) on 60 validation
   documents, through vLLM's server in float16, exactly as Azure runs it. **2B, unless 4B is clearly better.**
   - **Result (2026-12-08, [spike report](../../eval/reports/m7/spike.md)): Qwen3-VL-2B.**
     - It serves on one Kaggle T4 (driver 580, CUDA 13.0, vLLM 0.34.0, attention `TRITON_ATTN`), the same GPU type
       as the Azure profile.
     - Zero-shot: 15.0 % document accuracy (95 % CI 8.1–26.1 %, n = 60), p50 21.5 s per document, server start 240 s.
     - The 4B doesn't fit a 16k-token request's KV cache on a T4 in 16-bit (2.03 GiB free, 2.25 GiB needed).
     - Qwen3.5-2B didn't start: FlashInfer's kernel build failed on the T4.
4. **Fine-tune:**
   - **Method:** LoRA (r 16, alpha 32) on the language model's linear layers, with the vision encoder frozen.
   - **Loss** on the answer only. The model computes logits only for the answer tokens (`logits_to_keep`): full
     logits for a 9k-token prompt over the ~152k vocabulary would need about 5.5 GB in float32, too much for a T4.
     The loss is the same either way (checked on CPU with a 2-layer model).
   - **Attention uses PyTorch's memory-efficient kernel.** The T4 has no FlashAttention, and the grouped-query path
     Transformers picks can fall back to a full float32 attention matrix: 3 GB for a 7k-token document, which ran the
     first full run out of memory. `train.py` repeats the key/value heads instead, allows only the efficient kernel,
     and runs the longest document once before training (same loss, checked on CPU).
   - **Settings:** 2 epochs, learning rate 2e-4, float16, `finetune/config.json`.
   - **Merged into the 16-bit base,** then pushed to Hugging Face pinned by revision, with the adapter and the
     training log.
   - **Result (2026-12-09, [validation report](../../eval/reports/m7/validate.md)):**
     - **Training:** 135 minutes on one T4, validation loss 0.0196 after epoch 1 and 0.0187 after epoch 2. The
       model is at revision `d10a3927` ([training.json](../../eval/reports/m7/training.json)).
     - **Served by vLLM,** on the spike's 60 documents: 15.0 % → 80.0 % document accuracy (95 % CI 68.2–88.2 %), p50
       21.5 s → 13.4 s.
     - **All 178 validation documents:** 91.0 % (95 % CI 85.9–94.4 %). Their layouts were all in training, so this
       is not the number for new layouts.
5. **Serving** (`infra/environment/gpu.tf`, dev only, `GPU_ENABLED`):
   - **The app:** a GPU environment in Sweden Central and the app `open-model` running vLLM.
   - **Scaling:** min 0, max 1 replica.
   - **Access:** the API key from Key Vault (`open-model-key.ps1`), with logs to the existing workspace.
   - **Nothing in the product calls it in M7.** The evaluation does, with `--extractor open`.
6. **The same prompt, schema and checks everywhere:**
   - `extraction/prompt.py` is shared by both extractors and the training data.
   - Scores use the production mapping and checks.

## Consequences

- **Cost:** about €2.5–5 for M7: Kaggle €0, Hugging Face €0, T4 time about 1.5–3 h, `gpt-5.4-mini` on the unseen
  set about €0.20. Idle, it costs €0.
- **Cold starts take minutes:** image pull, model download, load. That's acceptable for an inbox that works in the
  background, but it's measured and reported.
- **Kaggle is not in the EU.** Only public test data and synthetic data go there, never user data.
- **The model is public.** It is trained on public and synthetic data only, and its card says what it can and can't
  do.
- **The test split's layouts are all in training,** so its number is optimistic. The unseen set shows the gap.
- **Whether the product uses it is [ADR-0035](0035-open-model-not-in-prod.md):** it doesn't.
