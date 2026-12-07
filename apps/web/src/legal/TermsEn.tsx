import Link from "next/link";

/** Terms of use with the data processing agreement: English translation of TermsDe (German binding). */
export function TermsEn() {
  return (
    <>
      <h2>1. Provider and scope</h2>
      <p>
        The provider is the person named in the <Link href="/impressum">Impressum</Link>. These terms
        apply to the use of Belegfluss during the pilot.
      </p>
      <p>
        Belegfluss is meant for self-employed people, freelancers and small businesses, that is,
        entrepreneurs within the meaning of § 14 BGB, for their business documents.
      </p>

      <h2>2. Service</h2>
      <ul>
        <li>Belegfluss collects incoming invoices, reads them, checks them and prepares them to be passed on.</li>
        <li>The pilot is free of charge.</li>
        <li>Features may change. We don’t promise any particular availability.</li>
        <li>We may end the pilot with four weeks’ notice. Until then, you can download all your data.</li>
      </ul>

      <h2>3. No tax or legal advice</h2>
      <ul>
        <li>
          Check results are hints (“please check”), not tax or legal advice, and say nothing about whether
          an invoice entitles you to deduct input VAT.
        </li>
        <li>You remain responsible for your bookkeeping and your tax returns.</li>
        <li>
          The same goes for keeping your invoices, usually for 8 years (§ 14b UStG, § 147 AO). Belegfluss
          is not an archive: keep the originals yourself.
        </li>
      </ul>

      <h2>4. Your account</h2>
      <p>
        You sign in with a one-time code sent by email. Protect access to your mailbox. An account is
        personal.
      </p>

      <h2>5. Your obligations</h2>
      <ul>
        <li>Upload only documents that you may process for your business.</li>
        <li>No unlawful content and no malware.</li>
        <li>No attempts to get around protective measures or to overload the service.</li>
      </ul>
      <p>If you break these rules, we may block your account.</p>

      <h2>6. Your data</h2>
      <ul>
        <li>Your documents belong to you.</li>
        <li>You can download all data and delete your account at any time: Settings → Your data.</li>
        <li>For third parties’ personal data in your documents, the data processing agreement below applies.</li>
        <li>
          Details are in the <Link href="/datenschutz">privacy policy</Link>.
        </li>
      </ul>

      <h2>7. Liability</h2>
      <p>The pilot is free of charge, so we are liable only for intent and gross negligence. This does not limit liability:</p>
      <ul>
        <li>for injury to life, body or health</li>
        <li>under the Product Liability Act</li>
        <li>for defects that were fraudulently concealed</li>
      </ul>

      <h2>8. Ending the use</h2>
      <p>You can stop using Belegfluss at any time by deleting your account.</p>

      <h2>9. Changes to these terms</h2>
      <p>
        We show new versions in the app. You can continue to use Belegfluss only after accepting them.
        Without accepting, you can still download your data and delete your account.
      </p>

      <h2>10. Law</h2>
      <p>German law applies.</p>

      <h2 id="avv">Annex: Data processing agreement (Art. 28 GDPR)</h2>
      <p>
        Between you as controller and the provider as processor. It is concluded electronically when you
        accept these terms (Art. 28 (9) GDPR) and applies for as long as you use Belegfluss.
      </p>

      <h3>1. Subject, nature and purpose</h3>
      <p>
        The processor processes the personal data in the documents you upload. It does so to provide the
        service: store, read, check, display, correct, export and delete.
      </p>

      <h3>2. Types of data and data subjects</h3>
      <ul>
        <li>
          <strong>Data:</strong> names, addresses, contact details, tax numbers and VAT IDs, bank details,
          invoice and payment details.
        </li>
        <li>
          <strong>Data subjects:</strong> your suppliers and other business partners and their contact
          persons; your employees where documents name them.
        </li>
      </ul>

      <h3>3. Instructions</h3>
      <ul>
        <li>The processor processes the data only on your documented instructions, unless a law requires it to.</li>
        <li>Using the features of Belegfluss counts as an instruction; further instructions by email.</li>
        <li>If the processor considers an instruction unlawful, it tells you without delay.</li>
        <li>
          It uses the data for its own purposes only if you consented to use for improvement (privacy
          policy, section 7).
        </li>
      </ul>

      <h3>4. Confidentiality</h3>
      <p>
        Everyone with access to the data is bound to confidentiality. Currently only the provider has
        access.
      </p>

      <h3>5. Security</h3>
      <p>The processor takes the measures under Art. 32 GDPR listed below.</p>

      <h3>6. Sub-processors</h3>
      <ul>
        <li>
          You authorise Microsoft as sub-processor: Microsoft Azure including Azure OpenAI, and Microsoft
          Entra External ID. Locations: EU.
        </li>
        <li>
          Only if you turn on the email inbox, also Mailgun (Sinch group) for receiving the emails to your
          Belegfluss address. Location: EU (Belgium).
        </li>
        <li>The processor informs you of planned changes in advance. You can object and delete your account.</li>
      </ul>

      <h3>7. Assistance</h3>
      <p>
        As far as possible and reasonable, the processor assists you with requests from data subjects
        (Art. 12–22 GDPR) and with your obligations under Art. 32–36 GDPR.
      </p>

      <h3>8. Personal data breaches</h3>
      <p>The processor notifies you of a personal data breach without undue delay after becoming aware of it.</p>

      <h3>9. Deletion and return</h3>
      <ul>
        <li>Before the end, you can download all data. That is the return.</li>
        <li>
          Deleting your account deletes all data. Backups still contain it for at most 7 days.
        </li>
      </ul>

      <h3>10. Evidence</h3>
      <p>
        The processor makes available the information needed to demonstrate these obligations and allows
        audits, primarily by documentation.
      </p>

      <h3 id="tom">Technical and organisational measures (Art. 32 GDPR)</h3>
      <ul>
        <li>
          <strong>Access:</strong>
          <ul>
            <li>Sign-in only with a one-time code by email (Microsoft Entra External ID).</li>
            <li>
              Every request is checked for membership of the organisation. Automated tests protect the
              separation between organisations.
            </li>
            <li>Administrative access only for the provider, with multi-factor sign-in.</li>
          </ul>
        </li>
        <li>
          <strong>Hardly any keys:</strong> the services sign in to each other with managed identities,
          without stored passwords. Each identity has only the rights it needs. The two keys for receiving
          email are kept in Azure Key Vault and read only through managed identities.
        </li>
        <li>
          <strong>Encryption:</strong> in transit with TLS 1.2 or higher; encrypted at rest.
        </li>
        <li>
          <strong>Integrity:</strong>
          <ul>
            <li>Originals are stored unchanged.</li>
            <li>Actions are logged without content.</li>
            <li>
              New versions go live only through a checked pipeline: with tests, security scans and the
              provider’s approval.
            </li>
          </ul>
        </li>
        <li>
          <strong>Availability:</strong>
          <ul>
            <li>Microsoft data centres in the EU.</li>
            <li>Automatic database backups, 7 days.</li>
            <li>Deleted files recoverable for 7 days.</li>
            <li>Monitoring with alerts.</li>
          </ul>
        </li>
        <li>
          <strong>Data minimisation:</strong> no document content and no file names in logs and operating
          data; operating data is deleted after 30 days.
        </li>
        <li>
          <strong>Review:</strong> dependencies are updated automatically, and every image is scanned for
          vulnerabilities before release.
        </li>
      </ul>
    </>
  );
}
