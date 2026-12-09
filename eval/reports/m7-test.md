# Evaluation report: m7-test

- Runs: `2026-12-09-open-test-p0e12d6b5`, `2026-11-25-azure-test-p97843178`
- Extractor: open, model `belegfluss-invoice`, deployment `belegfluss-invoice`, reasoning effort `None`
- Prompt fingerprint: `0e12d6b5d7af`; dataset version `409a087cfd9b`; split `test`; date 2026-12-09
- Scored with the production mapping and checks (`eval/src/belegfluss_eval/scoring.py`).

## Headline

| | |
|---|---|
| Documents | 127 |
| **Document accuracy** (all export fields right) | **85.0 %** (95 % CI 77.8 % to 90.2 %) |
| Catch rate (wrong documents flagged) | 36.8 % |
| False alarms (correct documents flagged) | 0.9 % |
| Cost per document | $0.0085 |
| Seconds per document, p50 / p95 | 13.2 / 33.0 |

## Accuracy per field

| Field | `2026-12-09-open-test-p0e12d6b5` | `2026-11-25-azure-test-p97843178` |
|---|---:|---:|
| number | 99.2 % | 96.9 % |
| issue_date | 99.2 % | 99.2 % |
| due_date | 96.9 % | 93.7 % |
| currency | 99.2 % | 99.2 % |
| seller_name | 99.2 % | 98.4 % |
| seller_vat_id | 98.4 % | 83.5 % |
| buyer_name | 97.6 % | 99.2 % |
| iban | 92.1 % | 89.0 % |
| net | 96.9 % | 95.3 % |
| vat | 96.9 % | 96.1 % |
| gross | 96.9 % | 96.1 % |
| due | 95.3 % | 96.1 % |
| vat_breakdown | 96.1 % | 95.3 % |
| line_count | 81.9 % | 83.5 % |
| **document** | **85.0 %** | **71.7 %** |
| cost / document | $0.0085 | $0.0054 |
| seconds p50 | 13.2 | 2.9 |

## By source and variant (main run)

| Group | Documents | Document accuracy | 95 % CI | Catch rate | False alarms |
|---|---:|---:|---|---:|---:|
| official/original | 48 | 81.2 % | 68.1 % to 89.8 % | 33.3 % | 2.6 % |
| official/photo | 6 | 33.3 % | 9.7 % to 70.0 % | 50.0 % | 0.0 % |
| official/scan | 7 | 57.1 % | 25.0 % to 84.2 % | 33.3 % | 0.0 % |
| synthetic/original | 52 | 96.2 % | 87.0 % to 98.9 % | 50.0 % | 0.0 % |
| synthetic/photo | 7 | 100.0 % | 64.6 % to 100.0 % | n/a | 0.0 % |
| synthetic/scan | 7 | 85.7 % | 48.7 % to 97.4 % | 0.0 % | 0.0 % |

Documents with at most 2 pages (what Document Intelligence F0 can read): 98, document accuracy 89.8 %.

## Same documents, run by run (`2026-12-09-open-test-p0e12d6b5` vs `2026-11-25-azure-test-p97843178`)

| | Documents |
|---|---:|
| right in both | 88 |
| wrong in both | 16 |
| right only in `2026-12-09-open-test-p0e12d6b5` | 20 |
| right only in `2026-11-25-azure-test-p97843178` | 3 |

Changed result: official-007-scan, official-008-scan, official-023, official-023-scan, official-026, official-031, official-032, official-032-photo, official-033-scan, official-046, official-052, official-057-photo, official-071, official-073, official-074, official-082, synthetic-014, synthetic-040-scan, synthetic-041-photo, synthetic-057, synthetic-057-photo, synthetic-060-photo, synthetic-075-scan.

## Wrong fields (main run, first 25 of 69)

| Document | Field | Expected | Read |
|---|---|---|---|
| official-003 | due | 23044105.65 | 24108422.99 |
| official-003 | line_count | 1 | 38 |
| official-004 | buyer_name | bauauftraggeber | bauaufräger |
| official-004 | line_count | 1 | 7 |
| official-032 | line_count | 11 | 7 |
| official-052 | due | 0.00 | 12829.69 |
| official-053 | line_count | 2 | 0 |
| official-059 | iban | - | DE79000000001234567890 |
| official-060 | iban | - | DE79000000001234567890 |
| official-060 | line_count | 14 | 4 |
| official-073 | line_count | 2 | 0 |
| official-076 | line_count | 2 | 0 |
| official-077 | iban | - | DE79000000001234567890 |
| official-077 | line_count | 2 | 0 |
| official-079 | iban | - | DE79000000001234567890 |
| official-080 | iban | - | DE79000000001234567890 |
| official-080 | line_count | 2 | 0 |
| official-082 | seller_vat_id | - | DE123456789 |
| synthetic-037 | due_date | 2026-09-03 | 2026-09-10 |
| synthetic-080 | number | 2026-4217 | - |
| synthetic-080 | issue_date | 2026-09-13 | - |
| synthetic-080 | due_date | 2026-09-27 | - |
| synthetic-080 | currency | EUR | - |
| synthetic-080 | seller_name | noack | - |
| synthetic-080 | seller_vat_id | DE452850516 | - |
