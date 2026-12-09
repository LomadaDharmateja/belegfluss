# ADR-0034: Run the M7 comparison on Kaggle; the subscription has no serverless GPU quota

- **Status:** Accepted (2026-12-09, decided by the owner). Supersedes decision 5 of
  [ADR-0033](0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md) ("serving on Azure") for M7.
- **Date:** 2026-12-09
- **Milestone:** M7
- **Related:**
  - [ADR-0033](0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md) (training, Hugging Face, the planned serving)
  - [ADR-0035](0035-open-model-not-in-prod.md) (the open model stays out of prod)

## Context

**The dev release with the GPU switched on failed** (PR #43, release run of 2026-12-09):
- Terraform created the GPU environment in Sweden Central, then Azure refused the app:
  `ContainerAppInvalidScaleExceedsQuota: … minReplicas exceeds the maxium quota value of '0' for:
  'ManagedEnvironmentConsumptionT4Gpus'`.
- **The quota really is zero:**
  - The environment's usages (`Microsoft.App/managedEnvironments/<env>/usages`) and the portal's Quota page both show
    "Managed Environment Consumption T4 Gpus: 0 of 0". The A100 quota is 0 as well.
  - ADR-0033 quoted the docs: "pay-as-you-go customers have A100 and T4 quota enabled by default"
    ([overview](https://learn.microsoft.com/azure/container-apps/gpu-serverless-overview), re-read 2026-12-09). That
    is not true for this subscription.
- **The quota request couldn't be filed:**
  - **Portal:** the Quota page's "Request quota" opens a support request whose "Quota details" pane answered
    "Response not found", twice. The docs describe this path
    ([quota requests](https://learn.microsoft.com/azure/container-apps/quota-requests)) and give no processing time.
  - **Support API:** refused with `InvalidSupportPlan`, because the free Basic plan can't create tickets through the
    API.
  - **The last quota request** (the environment count, November) took about 4 days.
- **What M7 still needs:**
  - accuracy, speed and cost of the fine-tuned model against `gpt-5.4-mini`
  - on the test split (127 documents) and the unseen layouts (47 documents)

## Options

| Option | For | Against |
|---|---|---|
| **Wait for Azure quota** | Measures the real Azure path: cold start, bill, scale to zero | Unknown wait; the request form doesn't work; dev releases fail while the switch is on |
| **Kaggle T4 for the comparison** | €0, the same GPU type and vLLM version, available now; the validation job already ran this way | No Azure cold start or real bill; Kaggle's CPU and network differ from the Azure profile |
| GPU VM or Azure ML | Azure | Also needs a GPU quota request; `Microsoft.Compute` isn't registered |
| Both (Kaggle now, Azure later) | No waiting, Azure numbers added later | The GPU environment must stay for the request, and Terraform needs a change so releases work meanwhile |

## Decision

1. **Kaggle (owner's choice).** The job `finetune/kaggle/compare/`:
   - **vLLM 0.34.0** starts with the same arguments as `infra/environment/gpu.tf` and an API key (made up in the job,
     never printed). It checks that `/v1/models` answers 401 without the key.
   - **The evaluation's own runner** (`belegfluss_eval run --extractor open`) reads every document of both splits.
     The code is the repository at a pinned commit, and the datasets are the GitHub releases, checked file by file
     against the manifests.
   - **The recordings** are committed and scored like every other run.
2. **`gpt-5.4-mini` on the unseen set** ran from the laptop against the dev Azure OpenAI account ($0.21).
3. **The GPU is off on dev** (`GPU_ENABLED=false`): the release removed the empty GPU environment, and releases work
   again.
   - `gpu.tf`, `open-model-key.ps1` and the runbook stay as the tested path for when a quota exists.
   - The API key stays in Key Vault; it costs nothing.

## Consequences

- **Measured:** accuracy on both splits, and seconds per document on a T4 (the vLLM request time).
- **Not measured:**
  - the Azure cold start, and a real Azure bill
  - scale to zero on Azure
- **The Azure cost per document is calculated:** the T4 replica's price per second
  (`scoring.OPEN_PRICE_PER_SECOND`, $1.64 an hour) times the seconds measured on Kaggle, plus cold starts as an
  estimate. The report says so.
- **M7 costs about €0.20 on Azure** instead of the planned €2.5–5.
- **If a quota appears later,** the runbook's Azure steps still apply. One short run would add the cold start and
  check that Azure's T4 gives the same seconds.
