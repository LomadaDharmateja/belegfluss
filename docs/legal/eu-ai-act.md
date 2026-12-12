# EU AI Act: assessment for Belegfluss

- **Status:** written 2026-12-11 (M9b) by the owner's assistant. This is an engineering assessment, **not legal
  advice**. Before paying customers, a lawyer should confirm it.
- **Source:** Regulation (EU) 2024/1689 (the AI Act), OJ L, 12.7.2024. Official text from the EU Publications
  Office ([CELEX 32024R1689](http://publications.europa.eu/resource/celex/32024R1689), read 2026-12-11). EUR-Lex
  itself refuses automated reads.
- **Not checked:** whether amendments adopted after publication change the dates or duties below. The Commission
  proposed changes in its 2025 "digital omnibus"; check the consolidated text before M10.

## 1. Is there an AI system?

- **Yes, one part:** reading plain PDFs and photos with `gpt-5.4-mini` (Azure OpenAI, EU Data Zone; ADR-0016).
  - Art. 3(1): a machine-based system that "infers, from the input it receives, how to generate outputs such as
    predictions, content, recommendations, or decisions".
  - The model infers invoice fields from an image and its text.
- **Not AI:**
  - reading XRechnung/ZUGFeRD XML (deterministic parsing)
  - the official KoSIT validator
  - the business checks (VAT maths, IBAN checksum, duplicates)
- **The fine-tuned open model (M7)** is an experiment, not in the product
  ([ADR-0035](../decisions/0035-open-model-not-in-prod.md)).

## 2. Roles

| Who | Role (Art. 3) | Why |
|---|---|---|
| **Belegfluss (the owner)** | **Provider of an AI system** (Art. 3(3)) | Develops the AI reading and puts it into service under its own name, also free of charge |
| **Businesses using Belegfluss** | **Deployers** (Art. 3(4)) | They use the system under their authority, professionally |
| **OpenAI (via Microsoft Azure)** | Provider of the **general-purpose AI model** (Art. 3(63)) | Chapter V duties for general-purpose models are theirs, not Belegfluss's |

**The fine-tuned model on Hugging Face (M7)** is a LoRA adaptation of Qwen3-VL-2B on about a thousand examples.
- Whether such a small modification makes the modifier a provider of a general-purpose model is set out in the
  Commission's guidance on general-purpose AI models. It was not re-read here.
- The modification is very small, and the model isn't in the product.

## 3. Prohibited practices (Art. 5, applies since 2 February 2025)

None apply. Belegfluss doesn't do any of these:
- manipulate behaviour or exploit vulnerabilities
- score people socially
- predict crime
- scrape faces
- recognise emotions
- categorise people by biometrics

## 4. High-risk? No

- **Art. 6(1):** not a safety component of a product under the Union harmonisation law of Annex I, and not such a
  product itself.
- **Art. 6(2), Annex III:** none of its areas cover reading invoices. The areas are:
  1. biometrics
  2. critical infrastructure
  3. education
  4. employment
  5. access to essential services, including creditworthiness of natural persons and insurance pricing
  6. law enforcement
  7. migration
  8. justice and democratic processes
- **Belegfluss doesn't evaluate anyone's creditworthiness.** It reads amounts so that a person can approve them.
- **So none of the high-risk duties apply:** risk management, data governance, conformity assessment, registration
  and the like.

## 5. Transparency (Art. 50, applies from 2 August 2026)

| Paragraph | Applies? | Why, and what Belegfluss does anyway |
|---|---|---|
| 50(1): people must know they interact with AI | No | No chat or conversation: users upload documents and see fields |
| 50(2): generated content marked as artificial | No | The exemption covers systems that "do not substantially alter the input data provided by the deployer". Belegfluss copies values that are in the invoice |
| 50(3): emotion recognition, biometric categorisation | No | Not done |
| 50(4): deep fakes, published text on public interest | No | Not done |

**Transparency Belegfluss gives anyway:**
- **Every document read by AI is labelled** "Read by AI (plain PDF or photo)", together with the notice to compare
  each field before approving (finding `BF-AI-READ`).
- **Values that don't appear in the document's text** are flagged (`BF-AI-NOT-IN-DOCUMENT`).
- **Nothing read by AI is exported without a person's approval** (ADR-0017). There is no automated decision about
  anyone (GDPR Art. 22).

## 6. AI literacy (Art. 4, applies since 2 February 2025)

Art. 4 asks providers and deployers to "take measures to ensure, to their best extent, a sufficient level of AI
literacy" for the people who operate and use their AI systems.

- **Provider side:**
  - **The owner builds and runs the system.** The measured accuracy and its limits are documented (M3: 71.7 % of
    documents fully right on the test set; M7).
  - **The evaluation gate blocks changes that make it worse** (ADR-0018).
- **Deployer side:**
  - **In the product:** the labels and notices in section 5, and the review step.
  - **The help page `/hilfe`** (added in M10a, German and English): "How AI reading works and where it fails". It's
    linked from every page's footer and from the notice on every document read by AI. It gives:
    - **The measured accuracy:** 71.7 % of test documents fully right; the weakest fields (seller VAT ID 83.5 %,
      IBAN 89.0 %, due date 93.7 %); 0 of 13 photographed or scanned official invoices fully right; the checks
      flagged 16.7 % of wrong documents.
    - **The typical mistakes:** IBAN digits, due dates worked out from payment terms, a tax number taken for the
      VAT ID, line items.
    - **"Always compare",** and where the documents go.

## 7. Dates (Art. 113)

| From | What | Belegfluss |
|---|---|---|
| 2 February 2025 | Chapters I–II: definitions, AI literacy, prohibitions | Literacy measures (section 6); nothing prohibited |
| 2 August 2025 | General-purpose models (Chapter V), governance, penalties | The model provider's duties |
| 2 August 2026 | The rest, including Art. 50 | Nothing applies (section 5) |
| 2 August 2027 | Art. 6(1) high-risk via Annex I products | Not relevant |

## 8. When to assess again

A new assessment is needed **before** any of these:
- **A chat or assistant** that users talk to (Art. 50(1)).
- **Generated text that is published,** for example AI-written emails or summaries sent to third parties (Art. 50(2)
  and (4)).
- **Approving or exporting without a person's check.**
- **Anything about natural persons' creditworthiness, insurance or employment** (Annex III).
- **Putting the self-hosted model into the product.**

## 9. Result

| Question | Answer |
|---|---|
| AI system | Yes: the AI reading of plain PDFs and photos |
| Belegfluss's role | Provider of the AI system; customers are deployers |
| Risk class | Not prohibited, not high-risk, no Art. 50 duty |
| Duties now | AI literacy (Art. 4): documented, and the help page `/hilfe` (M10a) |
| Already in place beyond the law | AI output labelled, unsupported values flagged, a person approves everything |
