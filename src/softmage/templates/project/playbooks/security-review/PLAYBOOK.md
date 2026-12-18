# Security Review Playbook

1. State the review scope and what is not included.
2. Trace sensitive data and trust boundaries through the relevant code.
3. Review authentication, authorization, input validation, and output handling.
4. Inspect secret storage, logging, error paths, and dependency risks.
5. Run appropriate available security checks without exposing real credentials.
6. Record each finding with evidence, impact, affected location, and a practical recommendation.
7. Assign severity: Critical, High, Medium, Low, or Informational.
8. Recheck findings after fixes and report remaining uncertainty.

Do not call a limited code review a complete security audit. Do not place real secret values in reports, tests, logs, or project state.
