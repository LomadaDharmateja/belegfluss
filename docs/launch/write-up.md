# Building Invoklar: an e-invoice inbox, measured end to end

*Written for the launch on 2026-12-14. **Live: [app.invoklar.de](https://app.invoklar.de)**, a free pilot. Every
number links to its evidence in this repository. Invoklar was called Belegfluss until 2026-12-12, so older documents
use that name.*

## The problem

Since 1 January 2025, every business in Germany must be able to receive structured e-invoices (XRechnung,
ZUGFeRD). For a freelancer that means XML files nobody can read, next to the usual PDFs and photos, all of which
end up with the accountant by hand ([research, with sources](../research/einvoicing.md)).

Invoklar is a bilingual (German and English) inbox for those invoices:
- it reads e-invoices exactly and checks them against the official rules
- AI reads plain PDFs and photos, code checks what the AI read, and a person approves every value
- approved documents go to the accountant as originals plus a summary table

## What it does, and how

1. **E-invoices are read without AI.** The standard publisher's own XSLT reads both XRechnung syntaxes and ZUGFeRD.
   A spike tried it on all 86 official test files, and every total matched an independent check
   ([M2a](../milestones/M2a.md)). The official KoSIT validator runs unchanged as an internal container.
2. **Plain PDFs and photos are read by `gpt-5.4-mini`** (Azure OpenAI, EU data zone, keyless).
   - **Code then checks the result:** the VAT maths, values that don't appear in the document's text, duplicates.
   - **A person confirms everything** before anything is exported.
   - **A help page** says plainly how often the AI is wrong ([EU AI Act, AI literacy](../legal/eu-ai-act.md)).
3. **Invoices by email:** each organisation gets a secret forwarding address. Mailgun (EU) posts the email to a
   headless n8n that scales to zero; n8n hands the attachments to the API.
   - **The workflows** live in git and go through CI.
   - **Every check that needs a secret** is in tested Python, not in the workflow ([M6a](../milestones/M6a.md)).
4. **Emails out:** a daily "needs your check" note, and a monthly download link for the accountant. They're sent by
   Azure Communication Services, keyless, each address confirmed first ([M6b](../milestones/M6b.md)).

## Measured, not assumed

- **AI reading on a held-out test set of 127 documents** (from 206 labelled):
  - 71.7 % fully right (95 % CI 63.3–78.8 %), at $0.0054 and 2.9 s per document
  - Azure Document Intelligence scored 47.2 % on the same set ([report](../../eval/reports/test-final.md))
  - The set is cleaner than real mail, so this is the best case.
- **A CI gate blocks regressions.** A deliberate parsing bug dropped accuracy to 3.1 %, and the pull request was
  blocked ([PR #10](https://github.com/LomadaDharmateja/belegfluss/pull/10)).
- **Fine-tuning a small open model** (Qwen3-VL-2B with LoRA, on a free Kaggle T4, served with vLLM):
  - **on layouts it trained on:** 85.0 %, against 71.7 % for the API
  - **on 47 documents with new layouts:** a tie at 89.4 %
  - **but the checks flagged 0 of its 5 mistakes** and 4 of the API's 5
  - **Result:** the product keeps the API ([comparison](../../eval/reports/m7-comparison.md),
    [ADR-0035](../decisions/0035-open-model-not-in-prod.md))
- **Kubernetes, rehearsed on AKS:** one Helm chart with 50 tests.
  - 0 failed of 9,602 requests during a rolling release ([k6 summary](../milestones/m8/rollout-k6-summary.json))
  - a second node joined under load in about 70 s ([scaling log](../milestones/m8/hpa-scaling.log))
  - the worker went from 0 to 3 copies in 13 s ([M8](../milestones/M8.md))
- **Security:**
  - row-level security in PostgreSQL that fails closed: a session without a scope sees nothing
    ([ADR-0038](../decisions/0038-row-level-security-fail-closed.md))
  - a test that calls every organisation route as a stranger
  - an [OWASP ASVS 5.0 Level 1 review](../security/asvs-l1.md) of all 70 items, and weekly ZAP scans
- **A restore drill:** the database came back to a chosen moment in 8.1 minutes, with every count matching
  ([checks](../milestones/m9/azure-checks.md)).
- **The whole project cost about €10.2:** Azure €4.26 until 2026-12-12 (€3.28 of it AI tokens) and the domain
  €5.97 for its first year ([costs](../COSTS.md)). Everything scales to zero.

## How it runs

- **Azure Container Apps in North Europe,** dev and prod, every resource in Terraform.
- **No secrets anywhere:**
  - the apps use a managed identity for the database, storage, the queue, the registry and Azure OpenAI
  - GitHub Actions signs in with OIDC
- **Each release:**
  - every image is built once, scanned with Trivy and pinned by digest, with an SBOM
  - migrations run as a job
  - a smoke test checks each environment
  - prod gets the images dev tested, after an approval ([M4a](../milestones/M4a.md))
- **Monitoring:** OpenTelemetry carries one trace from upload to validator, model and database. The worker's spans
  carry IDs and counts, never invoice content ([M5a](../milestones/M5a.md)).

## The plan changed, and that was the job

1. **Users first, then building, then users again.**
   - **The plan:** interview users before building the pilot.
   - **What happened:** with no network to recruit from, I built first and recruit now, at the launch
     ([ADR-0029](../decisions/0029-build-before-recruiting-pilot-paused.md)).
   - **The cost:** the problem is still unvalidated by real users. The pilot starts with this launch.
2. **The first real telemetry showed my monitoring was wrong in six places.** The worst: the instrumentation never
   wrapped the app, and the default sampler dropped whole jobs. Each got a failing test first
   ([M5a](../milestones/M5a.md)).
3. **The better model stayed out.** The fine-tuned model won on layouts it had trained on, but it only tied on new
   ones, its mistakes slipped past the checks, the API was 4.5× faster, and the API was cheaper at every volume
   measured. It's published, not deployed
   ([ADR-0035](../decisions/0035-open-model-not-in-prod.md)).
4. **Kubernetes was rehearsed, then deleted.** One idle AKS node costs about €160 a month against €0 on Container
   Apps. The chart, Terraform and workflows rebuild it in about 12 minutes
   ([ADR-0037](../decisions/0037-aks-torn-down-container-apps-stay.md)).
5. **My fix made it worse.** A load test showed slow pages from a cold start. My first fix, a readiness check that
   loaded the home page, made it worse. A cheaper check (is the port open?) replaced it, and the miss from a cold
   start is documented, not hidden ([M9b](../milestones/M9b.md)).
6. **A release failed though the app was fine.** The smoke test ran before traffic had moved to the new version.
   Now the deploy waits until each app serves its new revision.
7. **The name.** The check before the launch found another company preparing a product called "Belegfluss" in the
   same field. There was no registered trademark, but the risk wasn't worth it, so the product became Invoklar
   before anyone outside saw it ([ADR-0040](../decisions/0040-renamed-to-invoklar-before-launch.md)).

8. **The first real email found a bug the tests couldn't.** Every simulated email passed, but the first one
   forwarded from Gmail on prod arrived as "no new invoice". Gmail gives every attachment a `Content-ID`, and the
   workflow read that as "a logo shown inside the email". A regression test failed on exactly that case, the fix
   counts an attachment as inline only if the email's HTML shows it, and the same email then arrived, was read and
   was checked ([M10](../milestones/M10.md), [PR #68](https://github.com/LomadaDharmateja/belegfluss/pull/68)).

## What's next

- **The pilot:** free, for freelancers and small businesses in Germany, at
  [app.invoklar.de](https://app.invoklar.de). The measure is whether people come back in week 2 and process real
  invoices ([ADR-0028](../decisions/0028-pilot-onboarding-and-measurement.md)).
- **Honest limits:**
  - photos and scans are much weaker than PDFs (0 of 13 photographed or scanned official test invoices fully right)
  - the checks catch only some AI mistakes
  - a first visit after a quiet period waits about 30 seconds while the app starts from zero
