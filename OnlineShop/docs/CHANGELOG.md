# Changelog — stage 4

| Student ID | Work item | What was added |
| --- | --- | --- |
| 24B031758 | GitHub audit | **CodeQL** security scanning (`.github/workflows/codeql.yml`) for Python and TypeScript on every push, pull request, and weekly; findings appear in the repository's **Security → Code scanning** tab. Code-review guidance for automated GitHub reviews (`.github/copilot-instructions.md`). |
| 24B031779 | Automatic review | Local, deterministic checks (`core/review_moderation.py`) publish routine reviews immediately; links, e-mail addresses, phone numbers, Luhn-valid card numbers, and profanity (English, Russian, Kazakh) keep a review private and send it to the moderation queue with the reason. Edits are checked again. |
| 24B031670 | Backup time | `scripts/install-macos-backup-schedule.sh --time HH:MM[,HH:MM] --keep N` schedules daily backups at any chosen time(s); `--status` shows and `--remove` turns off the schedule. Times are validated; the Backups page shows how to schedule. |
| 24B032151 | Support statistics | `/api/support-tickets/stats/?days=7|30|90` and a **Support statistics** panel on the Support desk: average and median first-response time, average resolution time, % replied and % resolved within 24 hours, resolution rate, requests waiting for a reply now, requests per day (chart), breakdown by category and by staff member. First-response time is stored per ticket (migration 0019). Dashboard shows the current unanswered queue (open / in progress only). |
| 24B032020 | Languages | English, Russian, and Kazakh interface with a language switcher in the header; the choice is remembered. All visible texts, including statistics and payment notices, are translated. |

# Changelog — stage 3

## New features (one per team member, stage 3 column)

| Student ID | Work item | What was added |
| --- | --- | --- |
| 24B031758 | Site design / accounting (бухгалтерия) | New **Accountant** role; `/accounting` workspace with period presets, KPI cards (net revenue, booked sales, receivables, refunds, VAT 12 %, average order), income statement, breakdowns by payment method, month and category, payment ledger, CSV export (Excel-ready, formula-injection safe), and print view. Redesigned header: compact main navigation, account menu grouping each role's workspace links, notifications bell, search suggestions, mobile menu. Cleaner leadership dashboard with formatted money and status breakdowns. New modern blue visual theme (Inter font, blue accents, light slate background) across the whole site. |
| 24B031779 | Review checking (модерация отзывов) | Deterministic local checks auto-publish routine reviews; links, contact/payment details, and obvious profanity remain private and enter the moderator queue. Managers can approve or reject flagged reviews; decisions and automated flags are audited. `/reviews/moderation` queue with Waiting / Approved / Rejected / All tabs. |
| 24B031670 | Backup | `backup_db` (portable gzip JSON, optional SQLite snapshot, `--keep` rotation) and `restore_db` (confirmation flag + automatic safety backup) commands; Database Administrator `/backups` page and API to create, list, and download backups; audit events; [backup guide](BACKUP_AND_RESTORE.md). |
| 24B032151 | CI | GitHub Actions pipeline: Django tests on **PostgreSQL 16** (primary job: engine check, migration check, `check --deploy`, migrate/seed/backup/restore smoke test) and on SQLite for compatibility, plus Angular production build and unit tests. 31 new backend tests and 5 new frontend tests. |
| 24B032020 | Filter / search (requests) | **Request filters**: orders (status, payment method and status, period, total range, customer ID for staff; search by order number, product, delivery address), support tickets (status, category, period, "handled by me / nobody yet"; search by number, text, customer name), wishlist and waiting list (category, availability, waiting/notified; search by product, SKU, category), each with sorting, result count, and Clear. Filters respect permissions (customers only search their own records; warehouse cannot filter by payment or customer). Also catalogue filters for price range, minimum rating, and in-stock; new sorts (best rated, most popular, newest); search also matches exact SKU and category names; real pagination with result count and removable filter chips; type-ahead suggestions in the header and catalogue (`/api/products/suggest/`); `page_size` API parameter. |

## Database: PostgreSQL by default

PostgreSQL is now the default database (previously SQLite unless `DATABASE_URL` was set). Django connects to a local PostgreSQL server with `POSTGRES_*` settings whose defaults match Homebrew/Postgres.app, and loads them from the git-ignored `configdrf/.env` automatically. To move existing SQLite data: run `backup_db` with `DATABASE_URL=sqlite:///…/db.sqlite3`, then `migrate` and `restore_db` against PostgreSQL (see [backup guide](BACKUP_AND_RESTORE.md)).

## Bugs fixed (existing behaviour kept the same)

1. **Session broke after 15 minutes.** The token-refresh retry sent a header named `X-Online Shop-Retry`. Browsers reject header names with a space, so every request after the access token expired failed. The retry marker is now an Angular `HttpContext` flag that is never sent over the network, so it cannot break CORS either.
2. **"Please sign in" while signed in.** Orders, Store operations, and Checkout treated an expired 15-minute access token as signed-out even though the refresh token was valid. They now count the session as active while it can be refreshed.
3. **Crashes on PostgreSQL.** Changing an order status, customer cancellation, warehouse "Prepare", and replying to a support ticket all returned HTTP 500 on PostgreSQL (`FOR UPDATE cannot be applied to the nullable side of an outer join`). Row locks now apply only to the main table (`select_for_update(of=('self',))`).
4. **Error messages showed one letter.** Store operations displayed `err.error.status[0]`, i.e. the first *character* of messages like "Cannot change Delivered to Paid." Order, stock, prepare, cancel, and product-publishing errors now show the server's full message.
5. **Only 50 products visible.** The API paginates at 50, but the catalogue, warehouse stock list, and seller listings read only the first page. The catalogue now pages properly; staff screens load every page.
6. **Login was case-sensitive.** `Buyer.Demo@…` failed although accounts are stored in lower case. The server and the browser now normalise the e-mail.
7. **Could not clear a review comment.** Editing a review with an empty comment kept the old text.
8. **Wishlist button forgot its state.** After a reload the product page offered "Add to wishlist" for items already saved; it now shows "Saved" / "Restock alert enabled".
9. **"Deleted" listings stayed in My listings with no explanation.** Removal is a soft delete; listings now show a "Removed from catalogue" status and no longer offer edit/delete.
10. **Sales figures ignored "Preparing" orders.** The sales report and dashboard revenue skipped paid orders that were being prepared, while Top products counted them. All reports now use the same confirmed-order statuses.
11. **Removed waiting-list alerts came back.** An alert the customer stopped reappeared after a page reload; the list now hides alerts the customer removed.
12. **Production build failed without access to Google Fonts.** The font was imported twice (in `styles.css` and `index.html`); the duplicate CSS import is removed.
13. Small fixes: confirmation before a customer cancels an order, readable role names on the profile page, header/footer logo letter, review notification icon.

## Upgrade steps

```powershell
python -m pip install -r requirements.txt
python configdrf/manage.py migrate          # adds migration 0019 (support first-response time)
python configdrf/manage.py bootstrap_demo_accounts --password 'QuickMartDemo2026!'   # creates accountant@ and the dba@ superuser; existing accounts untouched
```

Existing reviews remain **approved**, so current ratings do not change. New and edited reviews are automatically checked; only flagged items require a manager decision.
