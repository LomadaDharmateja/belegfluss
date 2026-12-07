# Runbook: invoices by email (M6a)

How the email inbox is switched on, tested and run. Decisions:
[ADR-0030](../decisions/0030-n8n-headless-workflows-from-git-key-vault.md) (n8n, Key Vault) and
[ADR-0031](../decisions/0031-inbound-email-forwarding-address.md) (addresses, checks).

```
mail → Mailgun EU (MX of the mail domain, one route) → n8n "automation" (/webhook/inbound-email)
     → API /automation/inbound/documents (automation key; Mailgun signature, replay binding, caps)
     → the same intake as an upload → worker
```

## 1. Switch it on for an environment (once)

1. **Deploy once with this code.** The vault `kv-belegfluss-<env>-<sfx>` exists after that; n8n doesn't yet.
2. **Prerequisites, applied by the owner** (ADR-0020):
   - **The shared stack:** the identity `id-belegfluss-automation-<env>`, its image pull, and the Key Vault role in
     the pipeline's allowlist.
   - **The bootstrap stack:** registers `Microsoft.KeyVault`.
3. **Write the keys:** `scripts/azure/automation-secrets.ps1 -Environment <env> -NameSuffix <sfx>`. It writes:
   - the automation key (generated)
   - a test signing key on dev, or a placeholder on prod
4. **`gh variable set AUTOMATION_ENABLED --env <env> --body true`**, then run the release (or wait for the next one).
   - Terraform creates the app `automation`.
   - The API gets both keys.
   - The smoke test checks n8n: `/healthz` answers 200, the editor is off, and an unsigned post answers 406.
5. **The mail domain** (`INBOUND_MAIL_DOMAIN`) is set only when the domain and Mailgun exist (§3).
   - **Until then:** Settings shows no email inbox, and the API refuses to issue addresses (`inbound.unavailable`).
   - **Dev uses a test domain** that receives no mail, e.g. `in.belegfluss.invalid`, so the feature can be tested with
     simulated emails.

## 2. Test with a simulated email (dev, or locally)

A simulated email is a post signed exactly like Mailgun's. It goes through n8n, then the API, then the worker.
1. In the web app (dev): **Settings → Email inbox → Turn on**, and copy the address. It is shown once.
2. Send:
   ```powershell
   $env:BELEGFLUSS_MAILGUN_SIGNING_KEY = az keyvault secret show --vault-name kv-belegfluss-dev-<sfx> --name mailgun-signing-key --query value -o tsv
   python scripts/automation/send-test-email.py --address <address> --url https://automation.<dev-domain>/webhook/inbound-email
   Remove-Item Env:\BELEGFLUSS_MAILGUN_SIGNING_KEY
   ```
3. **Expected:**
   - HTTP 200.
   - The XRechnung sample appears in the inbox with "· by email", and is checked.
   - **Sending again:** still HTTP 200, and no second document.
   - **A wrong key:** HTTP 406.
4. **Locally:**
   - Start `docker compose -f compose.yaml -f compose.automation.yaml up --build`.
   - Then send the same email with the URL `http://localhost:5678/webhook/inbound-email` and the local key from
     `compose.automation.yaml`.

## 3. The real mail domain (owner, about 15 minutes, prod)

1. **Buy the domain** (owner decision at the end of M6a; about €4.71 in the first year at INWX).
2. **Mailgun:**
   1. Create an account on the **Free** plan, in the **EU region**.
   2. Add the receiving domain, e.g. `in.<domain>`.
   3. Copy the DNS records Mailgun shows (MX, plus TXT for verification) into the registrar's DNS settings.
   4. Wait until Mailgun shows the domain as verified.
3. **Route (the free plan has one):**
   - **Expression:** `match_recipient(".*@in.<domain>")`
   - **Actions:** `forward("https://automation.<prod-domain>/webhook/inbound-email")` and `stop()`
   - **No `store()`:** Belegfluss doesn't let Mailgun keep messages (privacy policy, section 9).
4. **The signing key:** `scripts/azure/automation-secrets.ps1 -Environment prod -NameSuffix <sfx> -SetMailgunKey`.
   Paste Mailgun's "HTTP webhook signing key" when asked.
5. **Turn it on:** `gh variable set INBOUND_MAIL_DOMAIN --env prod --body in.<domain>`, then deploy.
6. **Real test:**
   1. Settings → Email inbox → Turn on.
   2. From your own mailbox, forward an email with the sample XRechnung attached.
   3. It appears processed. Forwarding it again creates no duplicate.

## 4. Running it

- **Keys:**
  - **Rotate the automation key:** run `automation-secrets.ps1 -RotateAutomationKey`. Both apps pick it up within
    30 minutes. During that window a delivery may get 401 → 406, and is lost.
    - **So rotate at a quiet time,** or restart both apps right after: `az containerapp revision restart`.
  - **Rotate the Mailgun key:** in Mailgun first, then `-SetMailgunKey` straight away. Mailgun retries for 8 hours,
    so a short gap loses nothing.
- **Nothing arrives:** go through each hop in order.
  1. **Mailgun → Logs:** was the email accepted, and what did the route's POST get back?
     - **406:** refused by Belegfluss. The likely causes are a bad signature, an unknown address, a cap or spam.
     - **5xx:** Mailgun retries.
  2. **App Insights → `AppRequests` for `POST /automation/inbound/documents`:**
     - **401:** the keys don't match. Re-run the script, or wait 30 minutes.
     - **403:** `inbound.bad_signature` or `inbound.replay`.
     - **404:** the address is unknown or switched off.
     - **429:** a daily cap was reached.
  3. **The user's Settings → Email inbox:** the email shows with counts only if the API was reached.
- **Logs never contain** addresses, tokens, senders, subjects or file names (tested in `test_inbound.py`).
- **Caps** (30 a day per organisation, 100 a day in total): `BELEGFLUSS_INBOUND_DAILY_LIMIT_PER_ORG` and
  `..._TOTAL` on the API, should the pilot need more.
- **Updating n8n:**
  1. Change the pinned tag and digest in `automation/n8n/Dockerfile`.
  2. Run the workflow tests (`BELEGFLUSS_WORKFLOW_TESTS=1 uv run pytest tests/test_inbound_workflow.py`).
  3. Release.
  - **Why it matters:** the release scan reports n8n's findings without blocking (ADR-0030), so updates are how they
    get fixed.
- **Changing a workflow:**
  1. Edit it in the local editor (`compose.automation.yaml`).
  2. Run `scripts/n8n/export-workflows.sh` and review the diff.
  3. Open a PR. The cloud image has no editor.
