# Evaluation report: m7-unseen

- Runs: `2026-12-09-open-unseen-p0e12d6b5`, `2026-12-09-azure-unseen-p97843178`
- Extractor: open, model `belegfluss-invoice`, deployment `belegfluss-invoice`, reasoning effort `None`
- Prompt fingerprint: `0e12d6b5d7af`; dataset version `02b2cd809b35`; split `unseen`; date 2026-12-09
- Scored with the production mapping and checks (`eval/src/belegfluss_eval/scoring.py`).

## Headline

| | |
|---|---|
| Documents | 47 |
| **Document accuracy** (all export fields right) | **89.4 %** (95 % CI 77.4 % to 95.4 %) |
| Catch rate (wrong documents flagged) | 0.0 % |
| False alarms (correct documents flagged) | 0.0 % |
| Cost per document | $0.0057 |
| Seconds per document, p50 / p95 | 12.5 / 14.9 |

## Accuracy per field

| Field | `2026-12-09-open-unseen-p0e12d6b5` | `2026-12-09-azure-unseen-p97843178` |
|---|---:|---:|
| number | 100.0 % | 100.0 % |
| issue_date | 100.0 % | 100.0 % |
| due_date | 91.5 % | 100.0 % |
| currency | 100.0 % | 100.0 % |
| seller_name | 97.9 % | 97.9 % |
| seller_vat_id | 100.0 % | 100.0 % |
| buyer_name | 100.0 % | 100.0 % |
| iban | 100.0 % | 91.5 % |
| net | 100.0 % | 100.0 % |
| vat | 100.0 % | 100.0 % |
| gross | 100.0 % | 100.0 % |
| due | 100.0 % | 100.0 % |
| vat_breakdown | 100.0 % | 100.0 % |
| line_count | 100.0 % | 100.0 % |
| **document** | **89.4 %** | **89.4 %** |
| cost / document | $0.0057 | $0.0044 |
| seconds p50 | 12.5 | 2.8 |

## By source and variant (main run)

| Group | Documents | Document accuracy | 95 % CI | Catch rate | False alarms |
|---|---:|---:|---|---:|---:|
| synthetic/original | 35 | 94.3 % | 81.4 % to 98.4 % | 0.0 % | 0.0 % |
| synthetic/photo | 6 | 100.0 % | 61.0 % to 100.0 % | n/a | 0.0 % |
| synthetic/scan | 6 | 50.0 % | 18.8 % to 81.2 % | 0.0 % | 0.0 % |

## Same documents, run by run (`2026-12-09-open-unseen-p0e12d6b5` vs `2026-12-09-azure-unseen-p97843178`)

| | Documents |
|---|---:|
| right in both | 39 |
| wrong in both | 2 |
| right only in `2026-12-09-open-unseen-p0e12d6b5` | 3 |
| right only in `2026-12-09-azure-unseen-p97843178` | 3 |

Changed result: unseen-011, unseen-026-photo, unseen-031, unseen-033-photo, unseen-037-scan, unseen-042-scan.

## Wrong fields (main run, 5)

| Document | Field | Expected | Read |
|---|---|---|---|
| unseen-011 | due_date | - | 2026-07-02 |
| unseen-031 | due_date | - | 2026-03-24 |
| unseen-031-scan | due_date | - | 2026-03-24 |
| unseen-011-scan | due_date | - | 2026-06-26 |
| unseen-037-scan | seller_name | kensyehlertkg | kensyehlerkg |
