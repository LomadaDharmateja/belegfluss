# The Belegfluss pilot (M5c)

The goal: **at least 3 real users process real invoices in Belegfluss, with consent.** Their use is measured from
the app's own data, not from opinions. Decisions: [ADR-0028](../decisions/0028-pilot-onboarding-and-measurement.md).

| | |
|---|---|
| **Who** | 3–5 people from the owner's network who **receive** invoices: freelancers, small businesses, a club treasurer. Ideally at least one who charges VAT (not a Kleinunternehmer) and one who prefers English |
| **How long** | until 4 weeks after the third user's start |
| **Cost to them** | nothing. The pilot is free |
| **Done when** | the pilot report shows "organisations · processed a real document" ≥ 3, and the 4 weeks are over |
| **Not part of it** | problem interviews (the owner's decision, 2026-12-04). The 2-week follow-up below is the substitute |

## 1. Invite (copy, fill in the name, send personally)

**Deutsch**

> Hallo [Name], ich habe Belegfluss gebaut: ein kostenloses Postfach für eingehende Rechnungen, für E-Rechnungen
> (XRechnung, ZUGFeRD), PDFs und Fotos. Es liest die Rechnungen, prüft sie gegen die offiziellen Regeln, erklärt
> Probleme in einfacher Sprache und gibt alles gesammelt für deinen Steuerberater aus. Ich suche 3–5 Leute, die es
> ein paar Wochen mit ihren echten Rechnungen ausprobieren. Die Daten bleiben in der EU, du kannst jederzeit alles
> herunterladen oder löschen, und die Anmeldung geht mit einem Code per E-Mail. Hättest du 15 Minuten, damit wir es
> zusammen einrichten?
> https://web.proudsmoke-e66602ef.northeurope.azurecontainerapps.io

**English**

> Hi [name], I've built Belegfluss: a free inbox for the invoices you receive, for e-invoices (XRechnung, ZUGFeRD),
> PDFs and photos. It reads them, checks them against the official rules, explains problems in plain language, and
> hands everything to your accountant in one go. I'm looking for 3–5 people to try it for a few weeks with their real
> invoices. The data stays in the EU, you can download or delete everything at any time, and you sign in with a code
> sent by email. Would you have 15 minutes to set it up together?
> https://web.proudsmoke-e66602ef.northeurope.azurecontainerapps.io

## 2. Onboarding (about 15 minutes, on **their** device)

They type everything themselves. You never sign in for them, and their invoices never go to you by email or chat.

1. **Sign up:** "Sign in with your email" → their address → the code from their inbox → a display name.
2. **The terms card:**
   - Let them read it. The terms include the data processing agreement (AVV) for the business partners' data in
     their invoices.
   - **The research box is optional:** "You can tick it if Belegfluss may use your documents and corrections to
     measure how well it reads. Leaving it empty changes nothing for you."
   - Don't push it either way.
3. **Try with sample invoices** (the button in the empty inbox): an official XRechnung, and a PDF the AI reads. They
   don't count in the pilot numbers.
4. **2–3 real invoices they received:** drag them in. E-invoices are best; PDFs and photos work too.
5. **A "Please check" document:** open it, look at the findings, correct a field if the AI got it wrong.
6. **Approve** one document.
7. **Export for the accountant:** a ZIP for a period, with the originals and a CSV.
8. **Show where to leave:**
   - **delete a document:** at the bottom of its page
   - **Settings → Your data:** download everything, or delete the account
   - **Feedback:** the link in the footer
9. **Note for yourself** (outside git): the date, and the participant code (P1, P2, …). No names in the repository.

## 3. After 2 weeks: five questions (message or a short call)

Ask about what they did, not what they think they would do:
1. Did you use Belegfluss again after the first day? For what?
2. What happened the last time an invoice arrived? Did it go into Belegfluss?
3. What annoyed you or didn't work?
4. What would make you keep using it after the pilot?
5. Did your accountant see the export? What did they say?

**Recording the answers:**
- Raw notes stay outside git.
- An anonymous summary per question, with the participant codes only, goes into
  [docs/research/pilot-feedback.md](../research/pilot-feedback.md).

## 4. Every week while the pilot runs

[Runbook: pilot week](../runbooks/pilot-weekly.md). It covers:
- the report
- the dashboard
- failed documents
- incidents
- cost
- every two weeks, the sign-in deletions

## 5. Ending the pilot

1. **A final report** in `docs/pilot/reports/`, plus workbook screenshots.
2. **`docs/milestones/M5c.md`** (three parts plus a claims audit). Every number in it comes from a report or the
   dashboard.
3. **Ask the users** whether they want to keep using Belegfluss.
   - The pilot is free. It can end with four weeks' notice, and until then users can download everything
     (terms § 2).
   - If someone leaves, Settings → Your data → Delete account.
