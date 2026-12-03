"""The version of the legal texts users accept (M5b, ADR-0027).

One date covers the terms (with the data processing agreement), the privacy policy and the text of
the research consent. A new date asks every user to accept again; until then, only their own data
routes (/me: export, delete, accept) work. The web app's texts carry the same date
(apps/web/src/legal/version.ts, checked by a test there).
"""

TERMS_VERSION = "2026-12-04"
