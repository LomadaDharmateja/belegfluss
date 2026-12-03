/**
 * The date of the legal texts (terms with the AVV, privacy policy, research consent). It must equal
 * TERMS_VERSION in apps/api/src/belegfluss/legal.py (checked by version.test.ts): the API records
 * which version a user accepted, and asks again when it changes (ADR-0027).
 */
export const LEGAL_VERSION = "2026-12-04";
