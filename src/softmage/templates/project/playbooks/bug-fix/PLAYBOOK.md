# Bug Fix Playbook

1. Restate the reported behavior and expected behavior.
2. Reproduce the problem where possible; record the command, input, and observed result.
3. Inspect the relevant code and trace the affected behavior to its cause.
4. Prepare the smallest fix that preserves unrelated behavior.
5. Add or update a test that demonstrates the defect.
6. Implement the fix and run the focused test, then relevant regression checks.
7. Inspect the final diff for unrelated changes.
8. Update `.softmage/state.md` after significant work.
9. Report the reproduction, actual test results, and any remaining uncertainty.

Do not claim a bug is fixed without verification. If it cannot be reproduced, say so and distinguish the hypothesis from an established root cause.
