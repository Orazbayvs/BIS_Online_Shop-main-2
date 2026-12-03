# Code review guidance

Review changes for correctness and regressions before style preferences. Prioritize:

- authorization, authentication, and exposure of sensitive data;
- data integrity, validation, and database migration safety;
- API compatibility between the Django backend and Angular frontend;
- error handling, concurrency, and edge cases;
- missing focused tests for changed behavior.

Report actionable findings with severity and file/line references. Do not report
speculative issues or style-only suggestions as defects. Follow the existing
patterns and run the narrowest relevant tests when possible.
