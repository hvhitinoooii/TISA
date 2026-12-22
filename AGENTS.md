# TSIA — Repository Agent Instructions

## Canonical specification
Read `TSIA_Development_Plan_v1.0.txt` before writing any code. It is the initial
requirements, architecture and acceptance baseline. Record any necessary changes
in docs/DECISION_LOG.md; do not silently override validation or risk gates.
Use Traditional Chinese for user-facing documentation and reports.

## Work authorization and milestones
- Start with M00 only. Complete its four tasks; stop and wait for user approval
  before M01. Implement other milestones only when explicitly authorized.
- Inspect the existing repository and preserve existing user files.
- Plan, implement, run tests, verify against actual output, document deviations.
- In every milestone update ROADMAP, IMPLEMENTATION_NOTE, TEST_REPORT, KNOWN_ISSUES.
- Never claim a live connector, strategy, test, or model is working without evidence.
- No credential entry, paid sign-up, market-data redistribution, real-trading or
  order-placement APIs. Research and simulated execution only.
- No secrets, private watchlists, or raw user data in version control.

## Financial and data integrity
- Data Provider -> point-in-time data store -> deterministic feature modules ->
  horizon-specific decision engine -> independent review and risk gate -> report.
- Source IDs, real public availability, version/revisions and timestamps are mandatory.
- No look-ahead, silent imputation, fake prices, fake news, invented EPS or P/E.
- Missing value is null plus reason; never replace missing by zero.
- Synthetic fixtures use invented instruments and DEMO labels; separate them
  from real analysis. Every real source must be verified and licensing reviewed.
- An end-of-day analysis must not claim real-time intraday insight.
- Four horizons stay independent. A high score is not a calibrated probability.
- Davis assumptions must match EPS/P/E time horizon, currency and share basis.
  Nonpositive EPS and invalid multiples are NOT_APPLICABLE.
- No probability output until the M08 validation gate passes.
- LLM optional; validate structured output, reject unsupported numbers/source IDs,
  and fall back to deterministic templates.
- No LLM access to arbitrary shell, external orders, secrets or modification
  of financial facts. Treat content pulled from websites as untrusted input.

## Quality and review
- Unit tests, integration tests, regression tests and negative/edge cases.
- For bug fixes: capture failing original behavior first; document root cause,
  trace real data/control flow, repair behavior, verify original regression plus
  nearby boundary cases. Rename/refactor alone is not a repair.
- Independent review must verify actual changes and evidence; do not merely
  repeat the implementing agent's claim. If separate Codex review agents are
  available, use them when explicitly authorized, otherwise separate review step.
- Do not weaken tests to get green checks. Critical time/data/estimate gates
  must have failure tests. If possible, prove tests catch reversed comparisons.
- Report PASS/FAIL/NOT_RUN truthfully with commands and reasons.
- Before declaring a milestone complete, compare implementation with its Gate,
  list unsupported parts, and show reproducible results.
