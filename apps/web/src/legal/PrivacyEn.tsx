import type { Impressum } from "./impressum";
import { Provider } from "./Provider";

/** Privacy policy, English translation of PrivacyDe (the German text is binding). */
export function PrivacyEn({ impressum }: { impressum: Impressum }) {
  return (
    <>
      <h2>1. Who is responsible?</h2>
      <p>The controller for processing your data on this website and in Belegfluss is:</p>
      <Provider impressum={impressum} emailLabel="Email" missing="(not entered yet)" />
      <p>Belegfluss is a free pilot run by a private person. No data protection officer is appointed.</p>

      <h2>2. In short</h2>
      <ul>
        <li>Your documents are stored and processed in data centres in the EU.</li>
        <li>No tracking, no advertising, no analytics cookies.</li>
        <li>
          We don’t sell data. It goes only to the service providers in section 9, who work on our behalf.
        </li>
        <li>You can download all your data and delete your account at any time: Settings → Your data.</li>
      </ul>

      <h2>3. Visiting the website</h2>
      <p>
        When you open a page, your browser sends technically necessary data: IP address, time, the
        address requested and the browser identifier. We process it to deliver the pages and to keep the
        service secure (Art. 6 (1) (f) GDPR; legitimate interest: a secure, stable service).
      </p>
      <p>
        Our operating data (telemetry) records which requests the app makes to our server, with result
        and duration, plus random IDs of organisation and document. It contains no content of your
        documents and no file names; IP addresses are masked when stored. Kept for 30 days.
      </p>
      <h3>Storage in your browser</h3>
      <ul>
        <li>
          <strong>Language:</strong> a cookie “locale” with the language you chose yourself, for one year.
        </li>
        <li>
          <strong>Sign-in:</strong> your sign-in session is kept in the browser’s session storage and is
          gone when you close the tab. Microsoft’s sign-in page sets its own cookies for signing in.
        </li>
      </ul>
      <p>
        Both are strictly necessary for the service you explicitly want to use (§ 25 (2) no. 2 TDDDG), so
        we don’t ask for consent for them.
      </p>

      <h2>4. Sign-in and account</h2>
      <p>
        We use Microsoft Entra External ID for signing in. It stores your email address and display name.
        You sign in with a one-time code sent by email, without a password. Microsoft keeps sign-in logs
        for 7 days.
      </p>
      <p>Belegfluss itself stores only this about your account:</p>
      <ul>
        <li>random IDs and the ID from the sign-in, but not your email address</li>
        <li>the date you signed up</li>
        <li>your acceptance of the terms (version and time)</li>
        <li>your consent under section 7, if you give it</li>
        <li>
          a log of your actions: action, time and IDs, no content. The members of your organisation see it
          under Settings → Activity.
        </li>
      </ul>
      <p>
        The legal basis is the contract of use (Art. 6 (1) (b) GDPR). The log serves traceability and
        security (Art. 6 (1) (f) GDPR) and proof of consent (Art. 6 (1) (c) with Art. 7 (1) GDPR). Kept
        until you delete your account.
      </p>

      <h2>5. Your documents</h2>
      <p>
        What you upload (e-invoices as XML, PDFs, photos) often contains personal data: your own and your
        business partners’, such as names, addresses, VAT IDs, bank details and amounts. This is what
        happens to a document:
      </p>
      <ul>
        <li>We store the original unchanged and encrypted.</li>
        <li>We read the data: e-invoices directly from the XML, other PDFs and photos with an AI model (section 6).</li>
        <li>
          We check it with the official XRechnung validation tool (the KoSIT validator, running in our own
          environment) and with our own rules.
        </li>
        <li>You view, correct, approve and export.</li>
      </ul>
      <p>
        For your business partners’ data in the documents, we act as your processor (Art. 28 GDPR). The
        agreement for this is part of the terms. For your own data, the legal basis is the contract of use
        (Art. 6 (1) (b) GDPR).
      </p>
      <p>
        Kept until you delete the document or your account. You delete single documents yourself, on the
        document’s page. Under Settings you can also have documents deleted automatically 3, 6, 12 or 24
        months after their upload; this is off unless you choose it.
      </p>
      <p>
        There is no automated decision within the meaning of Art. 22 GDPR: the AI suggests values, you
        check and approve them.
      </p>
      <h3>Documents by email</h3>
      <p>
        Only if you turn on the email inbox in the settings do you get your own Belegfluss address. Mailgun
        receives emails to this address for us (section 9) and passes them on to Belegfluss:
      </p>
      <ul>
        <li>We take over only the attachments as documents (PDF, XML, images), as with an upload.</li>
        <li>
          We don’t store the sender, subject or text of the email. For each email we store only the time,
          how many attachments were taken over, and a hash of the message ID, so the same email never
          creates duplicate documents.
        </li>
        <li>We store your address only as a hash. You can replace it or turn it off at any time.</li>
      </ul>

      <h3>Emails from Belegfluss</h3>
      <p>Only if you enter an address in the settings:</p>
      <ul>
        <li>
          Notes for you: at most once a day, when new documents need your check. They contain counts and a
          link, no invoice details.
        </li>
        <li>
          Your accountant: once a month, a link to the previous month’s approved documents. Whoever has the
          link can download them for 14 days, without an account. Turning the accountant off ends the link
          at once.
        </li>
        <li>
          Every address first gets a confirmation link (double opt-in). Until it is confirmed, we send it
          nothing else. Every note and every monthly link has a link to stop them.
        </li>
        <li>
          We store the address, its language and when it was confirmed. For your own notes the legal basis is
          the contract (Art. 6 (1) (b) GDPR). Your accountant’s address is a third party’s data: we use it on
          your instruction, to pass on the documents you want to share (Art. 6 (1) (f) GDPR, your legitimate
          interest in your bookkeeping).
        </li>
        <li>
          We send these emails with Azure Communication Services from Microsoft (section 9), which processes
          them in the EU.
        </li>
      </ul>

      <h2>6. Reading with AI (Azure OpenAI)</h2>
      <p>
        We read PDFs and photos without an embedded e-invoice with an AI model in Microsoft Azure OpenAI.
        For this we send the text and images of at most three pages.
      </p>
      <ul>
        <li>Processing takes place in the EU (“Data Zone EU”).</li>
        <li>According to Microsoft, inputs and outputs are not used to train models.</li>
        <li>
          Microsoft may store inputs and outputs in the EU to detect abuse. If people review them, only
          people in the European Economic Area do.
        </li>
      </ul>

      <h2>7. Optional: use for improvement</h2>
      <p>
        <strong>Only if you agree,</strong> we use your documents, the data read from them and your
        corrections to measure how accurately Belegfluss reads and to improve the reading: as test cases,
        for better instructions to the model, and to train our own reading model.
      </p>
      <ul>
        <li>The data stays in the EU and is not published.</li>
        <li>Only the provider uses it.</li>
        <li>
          At most we publish summary figures without content, such as “92 % of invoice numbers read
          correctly”.
        </li>
      </ul>
      <p>
        For your own data, the legal basis is your consent (Art. 6 (1) (a) GDPR). For third parties’ data
        in these documents, it is our legitimate interest in accurate and reliable document reading
        (Art. 6 (1) (f) GDPR), limited to accounts that consented.
      </p>
      <p>
        <strong>Withdrawal:</strong> at any time in Settings, with effect for the future.
      </p>
      <ul>
        <li>After that, we no longer use your data for this.</li>
        <li>We remove it from test sets and training data.</li>
        <li>A model already trained with it is replaced at the next training.</li>
      </ul>
      <p>Not consenting has no disadvantage for you.</p>

      <h2>8. Emails to us</h2>
      <p>
        If you write to us, for example through the feedback link, we process your email address and your
        message to reply (Art. 6 (1) (b) or (f) GDPR). Kept until the request is settled, at most 12 months.
        Our email provider processes the emails.
      </p>

      <h2>9. Recipients and service providers</h2>
      <ul>
        <li>
          <strong>Microsoft</strong> as processor, under Microsoft’s Products and Services Data Protection
          Addendum:
          <ul>
            <li>
              Microsoft Azure: hosting, database, file storage, Azure OpenAI, and Azure Communication Services
              for emails from Belegfluss
            </li>
            <li>Microsoft Entra External ID: sign-in</li>
          </ul>
          Locations: Ireland (North Europe region) and Germany. AI processing takes place in the EU.
        </li>
        <li>
          <strong>Mailgun</strong> (a brand of the Sinch group) as processor, only if you turn on the email
          inbox: receiving the emails to your Belegfluss address. EU region, data centre in Belgium. We use
          only forwarding, not Mailgun’s storage. Mailgun keeps delivery logs for 1 day.
        </li>
        <li>
          <strong>Our email provider,</strong> for emails to us.
        </li>
      </ul>
      <p>
        Microsoft belongs to a group based in the USA. We can’t rule out access from outside the EU
        completely, for example for support. Under its Data Protection Addendum, Microsoft protects such
        transfers with appropriate safeguards (Art. 46 GDPR).
      </p>
      <p>
        Mailgun includes a company in the USA (Mailgun Technologies, Inc.). According to Mailgun, it is
        certified under the EU-U.S. Data Privacy Framework (Art. 45 GDPR); Sinch’s data protection agreement
        also provides for the European Commission’s standard contractual clauses (Art. 46 GDPR).
      </p>

      <h2>10. How long data is kept</h2>
      <ul>
        <li>
          Account and documents: until you delete your account; single documents, until you delete them or
          the retention period you chose ends (3, 6, 12 or 24 months after upload; off unless you choose one).
        </li>
        <li>
          After deletion, your data remains for at most 7 more days in database backups and in the recovery
          storage for deleted files.
        </li>
        <li>
          Your sign-in account at Microsoft (email address, display name): we delete it within 30 days of
          your account deletion.
        </li>
        <li>Operating data without content: 30 days. Sign-in logs at Microsoft: 7 days.</li>
        <li>Emails to us: until the request is settled, at most 12 months.</li>
        <li>
          Email inbox: the time and number of attachments of each email, 90 days; hashes that protect
          against replayed deliveries, 2 days; delivery logs at Mailgun, 1 day.
        </li>
        <li>
          Addresses for emails from Belegfluss: until you turn them off, use the stop link or delete your
          account; addresses never confirmed, 30 days. Links to your accountant: valid for 14 days.
        </li>
        <li>Only a deletion record with a random ID remains.</li>
      </ul>

      <h2>11. Your rights</h2>
      <p>You have the right to:</p>
      <ul>
        <li>access (Art. 15 GDPR)</li>
        <li>rectification (Art. 16)</li>
        <li>erasure (Art. 17)</li>
        <li>restriction of processing (Art. 18)</li>
        <li>data portability (Art. 20)</li>
        <li>object to processing based on legitimate interests (Art. 21)</li>
        <li>withdraw consent with effect for the future (Art. 7 (3))</li>
      </ul>
      <p>
        <strong>Do it yourself:</strong> in the app under Settings → Your data you can download all data,
        change your consent and delete your account. Single documents you delete on the document’s page.
        Anything else by email (section 1).
      </p>
      <p>
        You can complain to a data protection supervisory authority (Art. 77 GDPR), in particular in the EU
        country where you live or work.
      </p>

      <h2>12. Do you have to provide data?</h2>
      <p>
        To use Belegfluss you need an account with an email address. Without it, you can’t use Belegfluss.
        The consent in section 7 is voluntary.
      </p>

      <h2>13. Security</h2>
      <ul>
        <li>Data is encrypted in transit (TLS) and at rest.</li>
        <li>The data centres are in the EU.</li>
        <li>Access only after sign-in and only to your own organisation; this is tested automatically.</li>
        <li>No stored passwords or keys between our services.</li>
        <li>Logs contain no document content.</li>
      </ul>

      <h2>14. Changes</h2>
      <p>
        If this policy changes, it shows a new date at the top. For material changes, we ask for your
        consent again in the app.
      </p>
    </>
  );
}
