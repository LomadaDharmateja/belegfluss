# ADR-0029: Finish the build milestones first; the pilot is paused and recruited publicly later

- **Status:** Accepted (2026-12-07, decision by the owner). Amends the timeline of
  [ADR-0028](0028-pilot-onboarding-and-measurement.md); its tooling and measurement decisions stay as they are.
- **Date:** 2026-12-07
- **Milestone:** M5c → M6

## Context

- **ADR-0028 (2026-12-04)** started the pilot: the owner invites 3–5 people from their network, using the kit in
  `docs/pilot/`.
- **The tooling is live on prod:**
  - delete a document
  - sample invoices
  - the read-only pilot report (baseline: 0 pilot users)
- **The owner (2026-12-07):** there is no network to recruit from right now. Friends and former colleagues have no
  fitting contacts.
- **The way to reach people instead** is public posts (LinkedIn, communities) with an invitation to try it. The owner
  wants to do that once the product is complete.
- **The legal limit for any outreach:** § 7 (2) no. 2 UWG. Email advertising without prior express consent is an
  unreasonable nuisance, B2B included. Public posts are fine; cold emails and cold direct messages are not.

## Options

1. **Keep recruiting now through the network.** Not possible: the owner has no fitting contacts.
2. **Post publicly now,** while building the remaining milestones.
   - **Pros:** users and feedback sooner, and the posts also help the job search.
   - **Cons:** the owner prefers to show a finished product, and new features would land while early users try it.
3. **Finish the build milestones first (M6–M9), then post and recruit,** together with M10's public write-up.

## Decision

**Option 3, by the owner.**
- **M5c's status is "paused", not "done":** its acceptance (≥ 3 real users with real invoices) is not met.
- **What stays as it is:**
  - Prod stays live and open for sign-up, at about €0 a month (scale to zero).
  - The pilot kit, the report script and the alerts stay ready.
  - The weekly report runs only once someone has signed up.
- **What changes:**
  - Recruiting moves to M10, with public posts that Claude helps draft.
  - The invitation text in `docs/pilot/README.md` remains the starting point.

## Consequences

- **Risks U1 and U2 stay open for longer.** U1 is not enough users; U2 is a problem that isn't painful enough.
  - The weeks until M10 are built without user feedback. The risk is building features nobody asked for.
  - **Mitigation:** the remaining milestones follow the roadmap set in M0, which came from verified rules and
    competitor research, not from guesses about features. Every milestone keeps its tests and evidence.
- **The CV gap "products used by real users in production"** closes later.
  - Until then, the README shows a live production system with operations evidence (alerts, incidents, uptime),
    but no user numbers.
  - **No user numbers are claimed** before the report shows them.
- **A new risk, L7: the name.** `belegfluss.de`, `.eu` and `.app` are registered by someone else; they resolve, but
  no site loads (checked 2026-12-07).
  - **Before the public posts in M10:** check the DPMA trademark register for "Belegfluss", and rename if needed.
- **Reversible at any time.** If someone wants to try Belegfluss earlier, the kit works as it is.
