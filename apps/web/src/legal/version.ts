/**
 * The date of the terms (with the AVV and the research consent text). It must equal TERMS_VERSION
 * in apps/api/src/belegfluss/legal.py (checked by version.test.ts): the API records which version a
 * user accepted, and asks again when it changes (ADR-0027).
 */
export const TERMS_VERSION = "2026-12-07";

/**
 * The date of the privacy policy. It informs (Art. 13 GDPR) and isn't accepted, so it can change
 * without asking every user to accept the terms again (ADR-0028).
 */
export const PRIVACY_VERSION = "2026-12-07";
