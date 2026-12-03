# AI usage

We used AI tools as assistants. Every change was run and checked by a person on the team before it was pushed. Below is what we used, for what, and what we checked or changed.

## Tools

| AI tool | Used for | What we checked or changed |
|---|---|---|
| **GitHub Copilot** (VS Code, rules in [.github/copilot-instructions.md](.github/copilot-instructions.md)) | First versions of the stage 4 features: automatic review checks, GitHub audit (CodeQL), backup schedule, support statistics, translations | Ran the site and the tests. Found gaps and fixed them: some texts were not translated, the "without reply" counter also counted closed tickets, and the backup time was fixed at 02:30 (now chosen with `--time`) |
| **Claude** (Anthropic) | Reviewing the project for bugs; stage 3 features (CI workflow, PostgreSQL by default, accounting, moderation, backups, filters); tests; documentation; diagrams; report drafts | Ran all 98 backend tests on PostgreSQL and SQLite and the frontend tests; checked pages in the browser in EN/RU/KK; read the code before committing. Real bugs we found while checking: a request header with a space broke the token refresh, `SELECT … FOR UPDATE` failed on PostgreSQL with an outer join, and a `.gitignore` rule hid the Backups page so the CI frontend build failed |
| **Claude** | Help with running the project (PostgreSQL, ports, git, GitHub Actions) | Followed the steps on our own computers; when something failed (for example PostgreSQL not started) we read the error and fixed the cause |

## Per member

Each member adds one or two lines about their own use of AI.

| Student ID | AI tool | Used for | What I checked or changed |
|---|---|---|---|
| 24B031758 | | | |
| 24B031779 | | | |
| 24B031670 | | | |
| 24B032151 | Claude, GitHub Copilot | CI workflow, support statistics (API + page + tests), test report | Ran the tests locally and in GitHub Actions; fixed the CI frontend failure caused by `.gitignore`; checked that statistics count only active unanswered tickets |
| 24B032020 | | | |

## Rules we followed

* No passwords, API keys or personal data were pasted into AI tools; demo data only.
* AI output was not pushed without running the tests.
* The automatic review check works locally; review texts are not sent to any AI or external service.
