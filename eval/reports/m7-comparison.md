# M7 comparison: the fine-tuned Qwen3-VL-2B against `gpt-5.4-mini`

- **Date:** 2026-12-09 (runs) and 2026-12-10 (scoring).
- **What is compared:**
  - **The fine-tuned model:** [`bjorndharma/belegfluss-qwen3-vl-2b-invoice`](https://huggingface.co/bjorndharma/belegfluss-qwen3-vl-2b-invoice)
    at revision `d10a3927`, served by vLLM 0.34.0 on one T4 (ADR-0033).
  - **The production extractor:** `gpt-5.4-mini` on Azure OpenAI (EU Data Zone), the same prompt and JSON schema
    (`extraction/prompt.py`).
- **Where it ran:**
  - **The fine-tuned model ran on Kaggle's free T4,** not on Azure: the subscription has no serverless GPU quota
    ([ADR-0034](../../docs/decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)).
  - **The job:** [`finetune/kaggle/compare/compare.py`](../../finetune/kaggle/compare/compare.py). It starts vLLM with
    the arguments of `infra/environment/gpu.tf` and an API key; `/v1/models` answered 401 without the key and 200
    with it.
  - **The reading:** the evaluation's own runner, from the repository at commit `900c37a`, read every document.
- **Scoring:** every recording is scored the same way, with the production mapping and checks
  (`eval/src/belegfluss_eval/scoring.py`).
  - **The generated reports:** [m7-test.md](m7-test.md) and [m7-unseen.md](m7-unseen.md).
  - **The server facts:** [m7/compare-server.json](m7/compare-server.json).

| Run | Model | Split | Recording |
|---|---|---|---|
| fine-tuned, test | Qwen3-VL-2B + LoRA | test (127) | `eval/recordings/2026-12-09-open-test-p0e12d6b5` |
| `gpt-5.4-mini`, test | gpt-5.4-mini | test (127) | `eval/recordings/2026-11-25-azure-test-p97843178` (M3's final run) |
| fine-tuned, unseen | Qwen3-VL-2B + LoRA | unseen (47) | `eval/recordings/2026-12-09-open-unseen-p0e12d6b5` |
| `gpt-5.4-mini`, unseen | gpt-5.4-mini | unseen (47) | `eval/recordings/2026-12-09-azure-unseen-p97843178` |

## Headline

| | Test split: fine-tuned | Test split: `gpt-5.4-mini` | Unseen layouts: fine-tuned | Unseen layouts: `gpt-5.4-mini` |
|---|---:|---:|---:|---:|
| **Document accuracy** | **85.0 %** (108 of 127) | **71.7 %** (91) | **89.4 %** (42 of 47) | **89.4 %** (42) |
| 95 % CI | 77.8–90.2 % | 63.3–78.8 % | 77.4–95.4 % | 77.4–95.4 % |
| Right only in this model (same documents) | 20 | 3 | 3 | 3 |
| Catch rate (wrong documents flagged) | 36.8 % (7 of 19) | 16.7 % (6 of 36) | **0 % (0 of 5)** | **80.0 % (4 of 5)** |
| False alarms (right documents flagged) | 0.9 % (1) | 1.1 % (1) | 0 % | 0 % |
| Seconds per document, p50 / p95 | 13.2 / 33.0 | 2.9 / 5.5 | 12.5 / 14.9 | 2.8 / 3.8 |
| Cost per document, warm | $0.0085 (calculated) | $0.0054 (tokens) | $0.0057 (calculated) | $0.0044 (tokens) |

- **The paired test:**
  - **Test split:** 20 documents right only in the fine-tuned run, 3 only in `gpt-5.4-mini`'s. The exact McNemar test
    gives p = 0.0005, so the difference is real.
  - **Unseen layouts:** 3 against 3, p = 1.0. No difference can be shown.
- **The fine-tuned model's cost is calculated, not billed:** the seconds measured on Kaggle times the Azure T4
  replica's price (below). `gpt-5.4-mini`'s cost is the billed tokens.

## Seen and unseen layouts

- **The test split's eight layouts were all in training** (four KoSIT looks, four synthetic templates; ADR-0033).
  - Here the fine-tuned model is clearly better: 85.0 % against 71.7 %.
- **The unseen set is two new templates** (`shop-de`, `agency-en`), synthetic only, with photos and scans. It is the
  honest number for invoices from a new supplier.
  - Here the two models tie at 89.4 %, with wide intervals (n = 47).
- **`gpt-5.4-mini` does better on the unseen set than on the test split** (89.4 % against 71.7 %). The unseen set has
  no KoSIT files, and those are where it loses most (next section).
- **The fine-tuned model holds up on new originals and photos, but not on scans:**
  - synthetic originals: 96.2 % on the test split, 94.3 % on unseen
  - synthetic photos: 100 % on both (7 and 6 documents)
  - synthetic scans: 85.7 % on the test split, 50.0 % on unseen (3 of 6)

## An overlap found while scoring: the same invoice in the other syntax

- **What was found:**
  - The KoSIT suite has most invoices twice, as UBL (`…_ubl.xml`) and as CII (`…_uncefact.xml`), with the same
    content.
  - M3 split the files one by one, so a case can have one syntax in dev and the other in test: `official-051`
    (dev) and `official-052` (test) are both `02.03a-INVOICE`.
  - The training data took the dev files, apart from the held-out validation slice (ADR-0033).
- **How much:**
  - 13 of the 35 official test cases were in `train.jsonl`, in the other syntax and usually another look. Another
    6 were only in the validation slice.
  - That is 16 of the 61 official test documents.
  - ADR-0033's "never the test split's invoices" holds for files, not for cases.
- **What it changed: little.**

  | Official test documents | Fine-tuned | `gpt-5.4-mini` |
  |---|---:|---:|
  | invoice case in training (16) | 75.0 % (12) | 62.5 % (10) |
  | invoice case not in training (45) | 73.3 % (33) | 51.1 % (23) |
  | **The whole test split without the 16** (111 documents) | **86.5 % (96)** | **73.0 % (81)** |

- **The fine-tuned model does about as well on invoices it has not trained on,** and its lead stays the same without
  the 16 (13.5 points instead of 13.4).
  - `official-051` (validation, not trained) and `official-052` (test) give the same wrong amount due (12,829.69 for
    0.00). The model makes the same mistake on the same invoice in both syntaxes.
- **A next training set should split by case.** The released evaluation dataset stays as it is, because the M3 gate
  and every earlier number rest on it.

## Where the fine-tuned model wins on the test split

Of the 20 documents only the fine-tuned model reads right:
- **10 are the seller's VAT ID** (98.4 % against 83.5 %).
  - The KoSIT test files print placeholder IDs such as `DE123456789` and `ATU123456789`. `gpt-5.4-mini` often leaves
    them out (16 times).
  - The fine-tuned model learned to copy them from the 38 KoSIT files of the dev split, which come in the same four
    looks.
  - This is a convention of this test data more than a general skill.
- **The other 10:** invoice numbers, IBANs, totals, dates and a seller name, on originals as well as photos and
  scans.

## Where it goes wrong

**Test split (19 wrong documents, 7 flagged):**
- **SEPA direct debits (4 documents):** an IBAN where the labels have none.
  - The XML's payment means code is 59, and the IBAN printed is the buyer's account to be debited
    (`03.01a-INVOICE_ubl.xml`: `PaymentMandate/PayerFinancialAccount`).
  - `gpt-5.4-mini` makes the same mistake on 3 of them.
- **An invented IBAN (1):**
  - `official-077` is paid by card (code 48), but the model wrote the direct debits' IBAN, `DE79000000001234567890`.
  - That IBAN isn't on the document, so the training data taught it. The check for values not in the document
    flagged it.
- **Totals on photos and scans of KoSIT files (3):** 2 flagged by the sum checks.
- **IBAN, VAT breakdown or due date on photos and scans (4):** 1 flagged.
- **A wrong amount due:** `official-052` has an amount due of 0.00, and the model gave 12,829.69. This is the mistake
  validation found too.
- **`synthetic-080` got no answer (timeout, next section).** `gpt-5.4-mini` got it wrong too, differently (it read
  90 lines but the wrong totals).
- **The rest (5):** two buyer names, a due date, a placeholder VAT ID where the labels have none, and the amount due
  on a 4-page file.

**Unseen layouts (5 wrong documents, none flagged):**
- **4 are a due date where the document prints none.**
  - `unseen-011` says "Payable within 30 days of the invoice date". The model answered the issue date plus 30 days,
    and the same on `unseen-031` with 14 days (each in its original and its scan).
  - The labels leave the due date empty because no date is printed, and `gpt-5.4-mini` does the same.
  - The date may be useful, but it isn't on the document, and no check can tell a worked-out date from a read one.
- **1 is a seller name misread on a scan** (a "t" missing from "Kensy Ehlert KG").
- **`gpt-5.4-mini`'s 5 errors:**
  - 4 IBANs misread on photos and scans, all flagged by the IBAN checksum
  - 1 seller name on a scan
- **This matters more than the tie:**
  - The product's safety net is "an answer that fails a check goes to a person".
  - On new layouts, `gpt-5.4-mini`'s mistakes mostly land there. The fine-tuned model's don't.

## Speed

- **About 4.5 times slower** at the median: 13.2 s against 2.9 s on the test split, 12.5 s against 2.8 s on unseen.
- **The time is in writing the answer.**
  - The T4 writes about 23 tokens a second: `synthetic-077`'s 2,192 answer tokens took 93.4 s.
  - `gpt-5.4-mini` wrote 3,274 tokens for `synthetic-080` in 9.5 s.
- **Long invoices pass the request timeout.**
  - **The timeout:** the open-model extractor gives up after 120 s (`open_model.py`, the same as the Azure
    extractor). The client tries 3 times, and the runner repeats that 3 times.
  - **`synthetic-080`** (4 pages, 110 lines) ran past it on all 9 tries. It was recorded as "unavailable" and
    counted as wrong.
    - That cost about 18 minutes of GPU time: the test run took 58.8 minutes, and its answered documents add up to
      39.4.
  - **`official-003`** took 239.6 s: very likely one try past the timeout, then a retry just under it.
  - **In the product,** such a document would retry and then fail. Using this model would need a longer timeout or
    fewer lines per answer.
- **Server start:**
  - **On Kaggle:** 260 s from `vllm serve` to healthy. That covers the 4 GB model download from Hugging Face,
    loading, and compiling, the same as in validation (260.1 s).
  - **On Azure:** the 10 GB image pull comes on top. It wasn't measured (ADR-0034).

## Cost on Azure (calculated)

**The price:**
- One Azure Container Apps serverless T4 replica (8 vCPU, 56 GiB) costs **$0.000455 a second ($1.64 an hour)**
  (`scoring.OPEN_PRICE_PER_SECOND`, from the Retail Prices API, ADR-0033).
- **It is billed at the full rate whenever it runs:** "Idle usage charges don't apply to serverless GPU apps. They're
  always billed for active usage" ([billing](https://learn.microsoft.com/azure/container-apps/billing)).
- **After the last request it stays up** for the cool-down period, 300 s by default, before scaling to zero
  ([scaling](https://learn.microsoft.com/azure/container-apps/scale-app)).

**The model:**
- **Per document:** 18.8 s, the test split's mean, the more expensive of the two splits.
- **Per wake-up:** 560 s, the 260 s start measured on Kaggle plus the 300 s cool-down. This is a lower bound, because
  the image pull isn't in it.
- **A month is 21 working days.**
- **`gpt-5.4-mini`:** $0.0054 per document (M3's test run).

| Documents a month | How they arrive | Replica time | Fine-tuned on a T4 | Per document | `gpt-5.4-mini` |
|---:|---|---:|---:|---:|---:|
| 100 | each one wakes the replica | 16.1 h | $26.33 | $0.263 | $0.54 |
| 100 | in one batch a working day | 3.8 h | $6.20 | $0.062 | $0.54 |
| 1,000 | in one batch a working day | 8.5 h | $13.89 | $0.014 | $5.40 |
| 10,000 | in one batch a working day | 55.4 h | $90.71 | $0.0091 | $54.00 |

- **The fine-tuned model is never cheaper.** Even with the replica busy all the time, a document costs $0.0085
  against $0.0054.
- **At low volume, the wake-ups are most of the bill.**
- **Not measured: parallel requests.**
  - The runner sends one document at a time.
  - vLLM's KV cache holds 60,928 tokens (3.72 requests at the full 16,384). A mean test request uses about 4,100
    (3,683 in, 415 out), so several documents could share the GPU.
  - It would take about 1.6 times today's throughput just to match `gpt-5.4-mini` per document.
- **Not in the table:** the replica time lost to timeouts (`synthetic-080`: about 18 minutes, $0.49), and Azure
  Container Registry storage for the image.

## Zero-shot and fine-tuned

From [m7/validate.md](m7/validate.md), on the same 60 validation documents served the same way:
- **Accuracy:** 15.0 % → 80.0 %.
- **Speed:** p50 21.5 s → 13.4 s, because the answers got shorter.
- **The cost:** 135 minutes on a free Kaggle T4 ([m7/training.json](m7/training.json)).

## Verdict

- **On layouts it was trained on,** the 2B model fine-tuned in two hours on a free GPU beats the paid API clearly:
  85.0 % against 71.7 %.
- **On new layouts it ties,** but its mistakes get past the checks, and the paid API's mostly don't.
- **It is about 4.5 times slower,** costs more per document at every volume measured here, and needs a GPU quota
  this subscription doesn't have.

The decision is [ADR-0035](../../docs/decisions/0035-open-model-not-in-prod.md): `gpt-5.4-mini` stays the
extractor.

## Reproduce

- **On Kaggle:** `kaggle kernels push -p finetune/kaggle/compare`. It needs no secrets; the free T4 takes about
  80 minutes.
- **The pins:**
  - code commit `900c37a`
  - model revision `d10a3927c95f52a326055a5b514d0c5718ade0d8`
  - vLLM 0.34.0
  - datasets `eval-dataset-v1` (`409a087cfd9b`) and `eval-unseen-v1` (`02b2cd809b35`), checked file by file against
    the manifests
- **Scoring (free, from the recordings):**
  ```
  cd eval
  uv run python -m belegfluss_eval report m7-test 2026-12-09-open-test-p0e12d6b5 2026-11-25-azure-test-p97843178
  uv run python -m belegfluss_eval report m7-unseen 2026-12-09-open-unseen-p0e12d6b5 2026-12-09-azure-unseen-p97843178
  ```
