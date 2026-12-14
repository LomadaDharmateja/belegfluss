# Demo script: Invoklar in two minutes

For a narrated screen recording on prod ([app.invoklar.de](https://app.invoklar.de)). The silent GIFs in
[`gifs/`](gifs/) show the same scenes.

## Before recording

1. **Test data only:**
   - [the official sample XRechnung](https://app.invoklar.de/samples/xrechnung.xml)
   - a copy of it with the total changed (`PayableAmount` and `TaxInclusiveAmount` 233.00 → 253.00, invoice number
     18384)
   - a synthetic PDF from the evaluation set (fictional companies)
2. **Hide personal details.** The email inbox address is a secret, and Settings shows it, so blur it or skip
   Settings. Don't show your own email address or any mailbox other than a test one.
3. **Warm the app first:** open it once a minute before recording, so the 30-second cold start isn't in the video.
4. **Window:** about 1280 × 800, browser zoom 100 %, no bookmarks bar.

## Shot list (English, about 2 minutes, about 250 words)

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:15 | The raw XML of the sample invoice in a browser tab, then the Invoklar start page | "Since 2025, every business in Germany must be able to receive e-invoices. Many of them arrive as XML files like this one, which nobody can read. Invoklar is an inbox that can." |
| 0:15–0:40 | Upload the wrong-total invoice → "Please check" → open it → the BR-CO-15 explanation | "E-invoices are read exactly from the XML, without AI, and the official KoSIT validator checks them. This one has a wrong total, and Invoklar says so in plain words, with the official rule underneath." |
| 0:40–1:05 | Upload the synthetic PDF → read by AI → open → compare the fields → Approve | "Plain PDFs and photos are read by AI, Azure OpenAI in the EU. Then code checks the maths and whether each value is really in the document. Nothing goes to the accountant until a person has compared it and approved it." |
| 1:05–1:20 | Forward an email with the sample invoice from a test mailbox → it appears in the inbox ("by email") | "Even simpler: forward the email. Each inbox has its own secret address." |
| 1:20–1:35 | The export box → Download ZIP → the ZIP's contents (originals and `summary.csv`) | "For the accountant there's one ZIP: the originals unchanged, plus a summary table. Or a monthly download link by email." |
| 1:35–1:50 | Switch to German in Settings (address blurred) → the help page "So funktioniert das Lesen mit KI" | "Invoklar speaks German and English. And the help page says openly how often the AI is wrong: on 127 test documents, 71.7 % were completely right." |
| 1:50–2:00 | The start page with the address | "It's built on Azure with Terraform, and every number is measured. The pilot is free: app.invoklar.de. I'd love your feedback." |

## Drehbuch (Deutsch, etwa 2 Minuten)

Dieselben Szenen wie oben, in einfachem Deutsch.

| Zeit | Bild | Text |
|---|---|---|
| 0:00–0:15 | Die XML-Datei der Beispielrechnung im Browser, dann die Startseite | „Seit 2025 muss jedes Unternehmen in Deutschland E-Rechnungen empfangen können. Viele kommen als XML-Datei, so wie diese. Lesen kann sie kaum jemand. Invoklar kann es.“ |
| 0:15–0:40 | Die Rechnung mit falscher Summe hochladen → „Bitte prüfen“ → öffnen → die Erklärung zu BR-CO-15 | „E-Rechnungen liest Invoklar genau aus dem XML, ohne KI. Der offizielle KoSIT-Validator prüft sie. Hier stimmt der Gesamtbetrag nicht, und Invoklar erklärt das in einfachen Worten, mit der offiziellen Regel darunter.“ |
| 0:40–1:05 | Das PDF hochladen → von der KI gelesen → öffnen → Felder vergleichen → Freigeben | „Einfache PDFs und Fotos liest eine KI, Azure OpenAI in der EU. Danach prüft Code die Beträge und ob jeder Wert wirklich im Dokument steht. Nichts geht an die Steuerberatung, bevor ein Mensch es verglichen und freigegeben hat.“ |
| 1:05–1:20 | Eine E-Mail mit der Beispielrechnung aus einem Testpostfach weiterleiten → sie erscheint („per E-Mail“) | „Noch einfacher: die E-Mail weiterleiten. Jeder Posteingang hat seine eigene, geheime Adresse.“ |
| 1:20–1:35 | Export → ZIP herunterladen → Inhalt (Originale und `summary.csv`) | „Für die Steuerberatung gibt es ein ZIP: die Originale unverändert und eine Übersichtstabelle. Oder jeden Monat einen Download-Link per E-Mail.“ |
| 1:35–1:50 | Englische Hilfeseite „How AI reading works“, dann zurück auf Deutsch | „Invoklar gibt es auf Deutsch und Englisch. Die Hilfeseite sagt offen, wie oft die KI falsch liegt: Von 127 Testdokumenten waren 71,7 % ganz richtig.“ |
| 1:50–2:00 | Die Startseite mit der Adresse | „Gebaut auf Azure mit Terraform, und jede Zahl ist gemessen. Im Pilotbetrieb ist Invoklar kostenlos: app.invoklar.de. Ich freue mich über Feedback.“ |

## Where the numbers come from

- **71.7 % of 127 test documents:** [the M3 report](../../eval/reports/test-final.md)
- **Read without AI, checked by KoSIT:** [M2a](../milestones/M2a.md)
- **Cold start about 30 seconds:** [M10](../milestones/M10.md#results-evidence)
