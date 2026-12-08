---
license: apache-2.0
base_model: Qwen/Qwen3-VL-2B-Instruct
library_name: transformers
pipeline_tag: image-text-to-text
language:
  - de
  - en
tags:
  - invoice
  - document-extraction
  - xrechnung
  - lora
---

# belegfluss-qwen3-vl-2b-invoice

A LoRA fine-tune of [Qwen/Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) (revision
`89644892e4d85e24eaac8bacfd4f463576704203`), merged into the 16-bit base. It reads German and English invoices (up to
3 page images plus the PDF's text layer) and answers with one JSON object: the supplier, the invoice number and dates,
the totals and VAT, and the line items.

It was trained for **Belegfluss**, an open-source e-invoice inbox
([github.com/LomadaDharmateja/belegfluss](https://github.com/LomadaDharmateja/belegfluss)), as milestone M7: a
measured comparison between a small self-hosted model and a paid API.

## How it is used

- **The prompt:** the system instructions and the JSON schema are the API's own, in
  `apps/api/src/belegfluss/extraction/prompt.py` and `open_model.py`. The model was trained on exactly that prompt.
  Other prompts will work worse.
- **Serving:** vLLM's OpenAI-compatible server, with JSON-schema structured outputs:
  ```
  vllm serve <this repo> --revision <commit> --dtype half --max-model-len 16384 --limit-mm-per-prompt '{"image":3}'
  ```
- **Every answer is checked by code** in Belegfluss: the VAT maths, the totals and the required fields. An answer that
  fails a check goes to a person. The model is never trusted on its own.

## Training data

- **Synthetic invoices** from the Belegfluss generator, in four layouts, with photo and scan variants.
- **Rendered invoices from the KoSIT XRechnung test suite** (Apache-2.0), in four looks. Only the development split,
  never the files used for testing.
- **No real invoices and no personal data.**
- 991 training and 178 validation examples. The answer is the labelled invoice, limited to what is visible on the first
  3 pages.

**Method:** LoRA (r 16, alpha 32, dropout 0.05) on the language model's linear layers, with the vision encoder frozen,
and the loss on the answer only. 2 epochs, learning rate 2e-4, float16, on one Kaggle T4. The full config and the
training log are in `training.json`; the adapter alone is in `adapter/`.

## Results

The scores, compared with the API model, are in the Belegfluss repository: `eval/reports/m7-comparison.md`. They come
in two parts:
- **The test split:** its layouts are also in the training data, so this number is optimistic.
- **The unseen-layout set:** two layouts the model never saw. This is the honest number for invoices from new
  suppliers.

## Limits

- **The training data is small and mostly synthetic.** Real invoices from real suppliers will look different, and the
  model will be worse on them.
- German and English only, at most 3 pages, no handwriting.
- **Not for tax, legal or accounting decisions without a person checking.** It is a research and portfolio model.

## Licence

Apache-2.0, the same as the base model.
