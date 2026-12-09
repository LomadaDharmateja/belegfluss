# ADR-0035: The fine-tuned open model stays out of production; `gpt-5.4-mini` stays the extractor

- **Status:** Accepted (2026-12-10), from the measured comparison. Nothing in the product changes, and the owner can
  reopen it.
- **Date:** 2026-12-10
- **Milestone:** M7
- **Related:**
  - [ADR-0016](0016-ai-extraction-azure-openai-verified-by-code.md) (the extractor, and code checks every answer)
  - [ADR-0033](0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md) (the fine-tune)
  - [ADR-0034](0034-comparison-on-kaggle-no-azure-gpu-quota.md) (the comparison on Kaggle)

## Context

- **PLAN.md M7 ends with an ADR:** use the fine-tuned model in production or not.
- **The comparison** ([m7-comparison.md](../../eval/reports/m7-comparison.md)): the fine-tuned Qwen3-VL-2B on a T4
  against `gpt-5.4-mini`, same prompt, same schema, same checks.

| | Fine-tuned (T4) | `gpt-5.4-mini` |
|---|---:|---:|
| **Test split** (127, layouts seen in training) | **85.0 %** (95 % CI 77.8–90.2) | 71.7 % (63.3–78.8) |
| **Unseen layouts** (47) | 89.4 % (77.4–95.4) | 89.4 % (77.4–95.4) |
| Wrong documents caught by the checks, unseen | **0 of 5** | 4 of 5 |
| Seconds per document, p50 (test / unseen) | 13.2 / 12.5 | 2.9 / 2.8 |
| Cost per document, warm (test) | $0.0085 (calculated for an Azure T4) | $0.0054 (billed) |
| Cost of 1,000 documents a month | about $14 (with daily wake-ups) | $5.40 |

- **New suppliers are the normal case** for an inbox that receives invoices from anyone, so the unseen-layout row is
  the one that matters.
  - The test split's lead is real (p = 0.0005), but half of it is one data convention: placeholder VAT IDs in the KoSIT
    test files.
- **The subscription has no serverless GPU quota** (ADR-0034), and the request couldn't be filed.

## Options

| Option | For | Against |
|---|---|---|
| **Keep `gpt-5.4-mini`; the open model stays a measured experiment** | Same accuracy on new layouts, its mistakes mostly flagged; 4.5× faster; cheaper at every volume measured; no GPU to run | No self-hosted fallback |
| Switch to the open model | Better on known layouts; the weights are ours | Silent mistakes on new layouts; minutes-long cold starts; no quota; more expensive |
| Both, routed (open model for known suppliers, API for the rest) | Uses the open model where it's better | Needs per-supplier training data, which would be real user invoices (consent, GDPR); a second serving path to run |
| The open model as a fallback when Azure OpenAI is down | A second provider | A GPU replica waiting for rare outages; the queue already retries (ADR-0004, ADR-0016) |

## Decision

1. **`gpt-5.4-mini` stays the production extractor.** No per-organisation switch is built.
2. **The open model stays as M7 built it:**
   - the public model on Hugging Face, pinned by revision
   - `OpenModelExtractor` with its tests
   - `infra/environment/gpu.tf`, off (`GPU_ENABLED=false`)
   - the Kaggle jobs and the runbook
   - It costs nothing while off.
3. **Reopen when one of these holds:**
   - On a new unseen-layout set, the fine-tuned model is clearly better than the API model **and** its mistakes are
     caught as often.
   - Volume makes a warm GPU cheaper, for example with parallel requests measured at 1.6× or more of today's
     throughput.
   - A customer needs extraction that runs entirely on our own infrastructure.
   - In every case, a GPU quota must exist first.

## Consequences

- **The product is unchanged.** Extraction cost and speed stay as measured in M3: $0.0054 and 2.9 s per document.
- **M7's value is the evidence and the skills:**
  - a reproducible fine-tune and serving path, with numbers on both sides
  - an honest result: the small model wins on what it was trained on and doesn't beat the API on what it wasn't
- **Lessons recorded for a next attempt:**
  - **Split training data by invoice case,** not by file (the report's overlap section).
  - **Teach the model to leave a due date empty when only payment terms are printed,** or label the worked-out date
    and add a check that tells the two apart.
  - **Give long invoices a longer timeout,** or fewer lines per answer. The T4 writes about 23 tokens a second.
  - **Measure parallel requests** before calculating cost.
