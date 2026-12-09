# M7 validation: the fine-tuned model on every validation document (2026-12-09)

**Question:** after fine-tuning, how well does Qwen3-VL-2B read our documents, compared with the same model untrained
([spike](spike.md))? This is the first before-and-after number, measured before any Azure GPU time is spent
([ADR-0033](../../../docs/decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)).

**Setup:**
- **The model:** `bjorndharma/belegfluss-qwen3-vl-2b-invoice` at revision `d10a3927c95f52a326055a5b514d0c5718ade0d8`
  (training job version 7, [training.json](training.json)), pulled from Hugging Face exactly as Azure will pull it.
- **The job:** `finetune/kaggle/validate/`, Kaggle notebook version 1. It waited about 1 h 40 min in the free GPU queue.
- **Served like Azure,** the same as the spike: `finetune/predict.py` starts vLLM 0.34.0's OpenAI-compatible server on
  one T4 and sends each document as the API does, with the same instructions, text layer, page images, strict JSON
  schema and `temperature` 0.
- **The documents:** all 178 validation documents of `finetune-v1`.
  - They are held out by group: no official file, in any rendering, and no synthetic invoice of the validation set
    was trained on.
  - **But their layouts were.** The four KoSIT looks and four synthetic templates are all in training. So this
    measures reading new documents in known layouts. New layouts are measured by the unseen set, on Azure.
- **Scored on the laptop** with the production mapping and checks:
  `uv run python -m belegfluss_eval finetune-score <predictions> --records ../testdata/external/finetune-v1/validation.jsonl`.
  A document is correct when every field is right (the line count is reported but not part of it, as in M3).

**The machine (from the job log):** like the spike: driver 580.178.04, CUDA 13.0, attention `TRITON_ATTN`, weights
4.08 GiB, KV cache 8.41 GiB.

## Results

**Before and after, on the same 60 documents** (the spike's: the first 60 validation documents, 30 official and 30
synthetic):

| Measure | Untrained (spike) | **Fine-tuned** |
|---|---|---|
| **Document accuracy** | 15.0 % (95 % CI 8.1–26.1 %) | **80.0 %** (95 % CI 68.2–88.2 %) |
| Official, as rendered (24) | 0 % | 79.2 % |
| Official, photo and scan (6) | 0 % | 33.3 % (2 of 6) |
| Synthetic, as rendered (24) | 29.2 % | 100 % |
| Synthetic, photo and scan (6) | 33.3 % | 50.0 % (3 of 6) |
| Seconds per document, p50 / p95 | 21.5 / 40.8 | 13.4 / 27.4 |

**All 178 validation documents, fine-tuned:**

| Measure | Value |
|---|---|
| **Document accuracy** | **91.0 %** (95 % CI 85.9–94.4 %): 162 of 178 |
| By source | official 70.0 % of 30, synthetic 95.3 % of 148 |
| By kind | as rendered 94.4 % of 143, photo 69.2 % of 13, scan 81.8 % of 22 |
| Fields | number 100 %, issue date 99 %, due date 98 %, currency 100 %, seller name 99 %, seller VAT ID 99 %, buyer name 99 %, IBAN 99 %, net 99 %, VAT 99 %, gross 99 %, due 97 %, VAT breakdown 99 %, line count 98 % |
| Finished | 178 `stop`, none cut off (the spike had 2 runaway answers) |
| Answer length | median 390 tokens, max 533 (untrained: median 649) |
| Seconds per document | p50 11.9, p95 25.5, max 31.0 |
| Server start | 260 s, including the model download and graph capture |

The shorter answers are why it is faster: generation speed is about the same (median 33 vs 32 tokens a second), but
the fine-tuned model writes the JSON without detours.

## What is still wrong (read from the answers)

**16 documents are wrong;** the checks flagged 4 of them and no correct document (catch rate 25 %, no false alarms).

1. **One official file, wrong in all five renderings (`official-051`):** its amount due is 0.00, and the model gave
   12,829.69 instead. That's a systematic error on one invoice, so 5 of the 16 failures are one case (the scan also
   misread the VAT).
2. **Due dates on 3 synthetic invoices:** a different date than the labelled one.
3. **Photos and scans:** an IBAN where the labels have none (twice: photos of the same file in two languages, whose
   other renderings were read correctly), one digit misread (7,999.47 for 7,969.47), and single wrong names or
   amounts.
4. **Two more official renderings:** a seller VAT ID and an issue date (on a scan); both were flagged by the checks.

**The silent errors matter:** 12 of the 16 wrong documents pass every check. In production they would not go to
"needs your check".

## What this does and doesn't show

- **It shows that fine-tuning worked:** 15 % → 80 % on the same documents, and faster, on the same GPU type as Azure.
- **It doesn't show performance on new layouts:** every layout here was in training. The unseen set (47 documents,
  two new templates) measures that.
- **It doesn't compare with `gpt-5.4-mini` yet:** that comparison is on the test split and the unseen set, served from
  Azure (`eval/reports/m7-comparison.md`).
- **Photos and scans of official files are only 6 documents,** so their numbers are rough.
- **The fine-tuned model was trained to copy the test data's placeholder names** (like `[Seller name]`), which is
  why the official files went from 0 % to 79 %. Part of that gain is learning this convention, not reading better.

## Files

- `validate-predictions-finetuned.jsonl`: one answer per document, with seconds and tokens
- `validate-server-finetuned.json`: model, revision, vLLM version, start-up time
