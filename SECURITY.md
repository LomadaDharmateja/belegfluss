# Security policy

Belegfluss handles invoices, which contain personal and business data. Reports about security problems are very
welcome.

## Reporting a vulnerability

- Please use GitHub's **private vulnerability reporting** ("Security" tab → "Report a vulnerability"), not a public
  issue.
- Describe what you found and how to reproduce it. Don't include real invoices, personal data or credentials. Test
  data from the official XRechnung test suite or invented data is enough.
- Please don't test against other people's data or run load tests against the live demo.
- You get an answer within a few days. A fix and its disclosure are agreed with you.

## What to expect in this repository

- **No credentials exist in this repository or its pipelines.**
  - Azure is reached with managed identities.
  - GitHub Actions signs in to Azure with OIDC.
  - Database passwords, storage keys and registry passwords are switched off
    ([ADR-0021](docs/decisions/0021-keyless-runtime-shared-free-tier-database.md)).
- **Every pull request is scanned for secrets (gitleaks).** Every release image is scanned for vulnerabilities
  (Trivy) and gets an SBOM ([ADR-0022](docs/decisions/0022-release-pipeline-build-once-deploy-dev.md)).
- **Supported version:** only the current `main` branch and the deployed version are supported.

## Keeping dependencies current (ASVS 5.0 V15.1.1)

| What | How it is found | Fixed within |
|---|---|---|
| A HIGH or CRITICAL vulnerability with a fix, in a release image | Trivy in the release pipeline; the release is blocked until it's fixed | before the next release, at the latest 7 days |
| A vulnerability in a dependency (any severity) | Dependabot security updates | 7 days for HIGH/CRITICAL, 30 days otherwise |
| Routine minor and patch updates | Dependabot, weekly, grouped per ecosystem | 30 days, after CI is green |
| Major versions | Dependabot, one pull request each | decided case by case, with the reason written in `.github/dependabot.yml` when one is held back |

- **Runtimes stay on supported LTS lines:** Node.js 24, Java 25 for the validator, Python 3.14.
- **Held back on purpose** (with the reasons in `.github/dependabot.yml`):
  - TypeScript 7, until the API client generator supports it
  - non-LTS Node.js majors
- **Third-party images we can't patch ourselves** (n8n) are scanned and reported, not blocking
  ([ADR-0030](docs/decisions/0030-n8n-headless-workflows-from-git-key-vault.md)).
