# Runbook: the fine-tuned open model (M7)

The fine-tuned model ([ADR-0033](../decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)):
- trained on Kaggle (free)
- public on Hugging Face
- served by vLLM on a Container Apps serverless T4 GPU in Sweden Central

```
finetune-v1 (eval/) → Kaggle: spike, train, validate → Hugging Face (public, pinned revision)
                                                          ↓
belegfluss_eval run --extractor open → open-model (vLLM, T4, scale to zero, API key) → recordings → report
```

## 1. Data and training (Kaggle, €0)

1. **Build the data** (Docker for FOP, Playwright Chromium):
   `cd eval && uv run python -m belegfluss_eval build-training`
   - Writes `testdata/external/finetune-v1/`.
   - **Only dev-split official files and new synthetic invoices.** Tests check that no test file is used.
2. **The Kaggle CLI** runs through uv and needs nothing installed:
   - `kaggle` 2.2.5 forgets its own dependency `six`, so use `uvx --from kaggle==2.2.5 --with six kaggle …`.
   - The owner's legacy API key is in `%USERPROFILE%\.kaggle\kaggle.json`, readable only by that user. It was
     downloaded from Kaggle's settings ("Create Legacy API Key") and never shown.
3. **Upload two private datasets.** Copy each into a staging folder with its metadata as `dataset-metadata.json`:
   - **`belegfluss-finetune-v1`:** `testdata/external/finetune-v1/` plus `finetune/kaggle/dataset-data.json`.
     Upload with `datasets create -p <folder> --dir-mode zip`, so `images/` goes up as one zip.
   - **`belegfluss-finetune-code`:** `predict.py`, `train.py`, `config.json` and `MODEL_CARD.md` from `finetune/`,
     plus `finetune/kaggle/dataset-code.json`.
   - **A new version after a change:** `datasets version -p <folder> -m "<what changed>"`.
4. **Run the jobs.** Each folder in `finetune/kaggle/` is one private script notebook (T4, internet on, one GPU). Run
   it with `kernels push -p finetune/kaggle/<job>`, check it with `kernels status`, and fetch the files with
   `kernels output`:
   1. **`spike/`:** zero-shot candidates.
   2. **`train/`:** LoRA, merge, push to Hugging Face.
      - **It needs the Kaggle secret `HF_TOKEN`,** attached to that notebook: in the editor, Add-ons → Secrets.
      - **Start it from the editor, not with `kernels push`:** a version pushed from the command line can't read the
        secret (versions 2 and 4: `get_secret` answered HTTP 400), and a push, even with `--no-run`, removes the
        secret from the notebook (version 6). So once the secret is attached, don't push this notebook again:
        `train.py` lives in the code dataset, so a change is `datasets version`, then in the editor:
        Save Version → Save & Run All (Commit). The dataset isn't pinned, so the run uses its latest version.
      - **The check:** it confirms the token's account and write access before training starts.
   3. **`validate/`:** the fine-tuned model on all validation documents.
   4. **`compare/`:** the test split and the unseen set through the evaluation's own runner
      (`run --extractor open`), with vLLM started as on Azure
      ([ADR-0034](../decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)).
      - **Inputs:** the repository at a pinned commit and the dataset releases, both public. It needs no
        dataset and no secret.
      - **Results:** the recordings come back in `recordings/` (`kernels output`), go into `eval/recordings/`, and
        are scored with `belegfluss_eval report`.
5. **Score on the laptop:**
   `uv run python -m belegfluss_eval finetune-score predictions-*.jsonl --records ../testdata/external/finetune-v1/validation.jsonl`

## 2. Switch the GPU app on (dev)

**Needs a serverless T4 quota,** which this subscription doesn't have (0 of 0 on 2026-12-09, ADR-0034).
- **Check it:** the GPU environment's Quota page in the portal, or `az rest` on
  `…/managedEnvironments/<env>/usages`.
- **Ask for it:** "Request quota" on that page.
- **Without the quota,** the release fails at the app (`ContainerAppInvalidScaleExceedsQuota`). Set `GPU_ENABLED`
  back to false.

1. **The API key** goes into Key Vault, never printed:
   `scripts/azure/open-model-key.ps1 -Environment dev -NameSuffix <sfx>`
2. **Set the GitHub variables:**
   ```
   gh variable set OPEN_MODEL --env dev --body <hf-user>/belegfluss-qwen3-vl-2b-invoice
   gh variable set OPEN_MODEL_REVISION --env dev --body <commit>
   gh variable set GPU_ENABLED --env dev --body true
   ```
3. **Release.** Terraform creates the GPU environment and the app `open-model`, at 0 replicas. Nothing is paid until
   the first request.

## 3. Wake it, use it, let it sleep

- **Address:** `terraform output open_model_url`, or
  `az containerapp show -n open-model -g rg-belegfluss-dev --query properties.configuration.ingress.fqdn -o tsv`.
- **Wake it:** request `/health` until it answers 200. A cold start pulls the vLLM image (about 10 GB) and downloads
  the model. **Expect minutes.** The measured time is in M7.md.
- **The key for the evaluation,** read into the shell and never shown:
  ```powershell
  $env:BELEGFLUSS_OPEN_MODEL_API_KEY = az keyvault secret show --vault-name kv-belegfluss-dev-<sfx> --name open-model-api-key --query value -o tsv
  $env:BELEGFLUSS_OPEN_MODEL_ENDPOINT = "https://<open-model fqdn>"
  uv run python -m belegfluss_eval run --split test --extractor open --model belegfluss-invoice --weights <hf-user>/<repo>@<commit> --max-usd 3
  ```
- **Asleep:** after about 5 minutes without requests the replica stops, and the cost is €0 again.
  - **Check:** `az containerapp replica list -n open-model -g rg-belegfluss-dev -o table` shows nothing.

## 4. Cost and limits

- **Awake:** at most about $1.64 an hour (T4 GPU $0.34, 8 vCPU $0.69, 56 GiB $0.60; Retail Prices API, 2026-12-07).
  **Idle:** €0.
- **M7 cap: €5.**
  - **Check actual cost:** Cost Management, resource group `rg-belegfluss-dev`, service "Azure Container Apps".
- **Logs:**
  - vLLM's request logging is off by default, so prompts are not logged.
  - **Check:** search the workspace for a document number from the test set; it must not appear.
- **Not for user data.** The product doesn't call it: [ADR-0035](../decisions/0035-open-model-not-in-prod.md) keeps `gpt-5.4-mini`.

## 5. Switch it off

1. **Set the variable:** `gh variable set GPU_ENABLED --env dev --body false`.
2. **Release.** Terraform removes the app and the GPU environment.

The Key Vault secret can stay; it costs nothing.
