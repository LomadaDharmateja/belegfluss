-- Belegfluss pilot report (M5c, ADR-0028). One read-only query; aggregates only.
--
-- Never in the output: names, email addresses, file names, amounts, or a row about one organisation.
-- Left out of every count:
--   - the sample invoices ("Try with sample invoices"), recognised by SHA-256
--     (tests/test_pilot_report.py checks these hashes against apps/web/public/samples/)
--   - the accounts listed in the psql variable exclude_oids: comma-separated sign-in object IDs,
--     e.g. the owner's own accounts, or '' for none
-- Run by scripts/azure/pilot-report.ps1 in a read-only session.
--
-- Columns: section, item, value, of_total (only for "x of n" rows).
--
-- Row-level security (ADR-0038): the report counts across every organisation, so it says so. Without
-- this every count would be 0. The session stays read-only.
SET app.scope = 'system';

WITH
samples (sha256) AS (
    VALUES
        ('8f8d485e3a6b2cf3c7839f6ab6d6acbdc57fb966e66c50fc510e14a39ed51bc3'), -- xrechnung.xml
        ('d40641f2f645d7ed647553f8b330ce7c782dbe240b146eb2c7f9c29d3c84d52a')  -- rechnung.pdf
),
pilot_users AS (
    SELECT u.*
    FROM users AS u
    WHERE u.idp_object_id <> ALL (string_to_array(:'exclude_oids', ','))
),
pilot_orgs AS (
    SELECT DISTINCT m.org_id
    FROM memberships AS m
    WHERE m.user_id IN (SELECT id FROM pilot_users)
      AND m.org_id NOT IN (
          SELECT m2.org_id FROM memberships AS m2
          WHERE m2.user_id NOT IN (SELECT id FROM pilot_users)
      )
),
consenting_orgs AS (
    SELECT DISTINCT m.org_id
    FROM memberships AS m
    JOIN pilot_users AS u ON u.id = m.user_id
    WHERE u.research_consent_version IS NOT NULL
      AND m.org_id IN (SELECT org_id FROM pilot_orgs)
),
real_documents AS (
    SELECT d.id, d.org_id, d.status, d.failure_reason, d.created_at, i.source AS read_as
    FROM documents AS d
    LEFT JOIN invoices AS i ON i.document_id = d.id
    WHERE d.org_id IN (SELECT org_id FROM pilot_orgs)
      AND d.sha256 NOT IN (SELECT sha256 FROM samples)
),
first_upload AS (
    SELECT org_id, min(created_at) AS first_at FROM real_documents GROUP BY org_id
),
approved_ai AS (
    SELECT id
    FROM real_documents
    WHERE status = 'approved' AND read_as = 'ai' AND org_id IN (SELECT org_id FROM consenting_orgs)
),
corrections AS (
    SELECT DISTINCT r.document_id, r.field
    FROM field_reviews AS r
    WHERE r.document_id IN (SELECT id FROM approved_ai)
),
report (sort, section, item, value, of_total) AS (
    -- 1. Accounts
    SELECT 10, 'accounts', 'signed up', count(*), NULL::bigint FROM pilot_users
    UNION ALL
    SELECT 11, 'accounts', 'accepted the terms', count(*), NULL FROM pilot_users
    WHERE terms_version IS NOT NULL
    UNION ALL
    SELECT 12, 'accounts', 'research consent', count(*), NULL FROM pilot_users
    WHERE research_consent_version IS NOT NULL

    -- 2. Real documents (samples left out)
    UNION ALL
    SELECT 20, 'real documents', 'total', count(*), NULL FROM real_documents
    UNION ALL
    SELECT 21, 'real documents by kind', coalesce(read_as, 'not read'), count(*), NULL
    FROM real_documents GROUP BY coalesce(read_as, 'not read')
    UNION ALL
    SELECT 22, 'real documents by status', status, count(*), NULL
    FROM real_documents GROUP BY status

    -- 3. Organisations (the acceptance criterion is the first row)
    UNION ALL
    SELECT 30, 'organisations', 'processed a real document', count(DISTINCT org_id), NULL
    FROM real_documents WHERE status IN ('ready', 'needs_review', 'approved')
    UNION ALL
    SELECT 31, 'organisations', 'approved a real document', count(DISTINCT org_id), NULL
    FROM real_documents WHERE status = 'approved'
    UNION ALL
    SELECT 32, 'organisations', 'uploaded again 7+ days after their first upload',
        count(DISTINCT d.org_id), (SELECT count(*) FROM first_upload)
    FROM real_documents AS d
    JOIN first_upload AS f ON f.org_id = d.org_id
    WHERE d.created_at >= f.first_at + interval '7 days'

    -- 4. Activity per ISO week
    UNION ALL
    SELECT 40, 'organisations uploading, per week', to_char(created_at, 'IYYY-"W"IW'),
        count(DISTINCT org_id), NULL
    FROM real_documents GROUP BY to_char(created_at, 'IYYY-"W"IW')

    -- 5. Hand-offs
    UNION ALL
    SELECT 50, 'hand-offs', 'accountant exports', count(*), NULL
    FROM audit_events WHERE action = 'export.created' AND org_id IN (SELECT org_id FROM pilot_orgs)
    UNION ALL
    SELECT 51, 'hand-offs', 'data downloads (Settings)', count(*), NULL
    FROM audit_events
    WHERE action = 'account.exported' AND actor_user_id IN (SELECT id FROM pilot_users)

    -- 6. Failures, by reason code
    UNION ALL
    SELECT 60, 'failed documents', coalesce(failure_reason, 'no reason'), count(*), NULL
    FROM real_documents WHERE status = 'failed' GROUP BY coalesce(failure_reason, 'no reason')

    -- 7. AI reading on real invoices, accounts with research consent only: approved AI-read
    --    documents where a person changed the field before approving. An upper bound: a field
    --    approved without checking counts as right.
    UNION ALL
    SELECT 70, 'AI fields corrected (consenting accounts)', 'any field',
        count(DISTINCT document_id), (SELECT count(*) FROM approved_ai)
    FROM corrections
    UNION ALL
    SELECT 71, 'AI fields corrected (consenting accounts)', field,
        count(*), (SELECT count(*) FROM approved_ai)
    FROM corrections GROUP BY field
)
SELECT section, item, value, of_total
FROM report
ORDER BY sort, item;
