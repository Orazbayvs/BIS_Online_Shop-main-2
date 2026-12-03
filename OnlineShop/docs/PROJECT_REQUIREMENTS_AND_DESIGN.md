# OnlineShop requirements, design, and acceptance criteria

This document turns the project work areas into traceable requirements for the demonstration and future handover. It covers the secure e-commerce baseline plus the delivered account-control, feedback, PostgreSQL, support, wishlist, and waiting-list extensions.

## 1. Systems analysis and requirements

### Users and main use cases

| User | Problem to solve | Main use cases |
| --- | --- | --- |
| Buyer | Find products, save unavailable items, and buy without exceeding stock. | Browse/search/filter; manage cart; checkout; review/rate products; use wishlist/waitlist; view notifications; create own support tickets. |
| Seller | Maintain own listings while also using customer flows. | Create/update/deactivate owned listings; place orders; review/rate products; use saved lists and support. |
| Sales Manager | Operate customer orders and resolve service requests. | Apply valid order status transitions; view sales; triage/reply to support tickets. |
| Warehouse Staff | Prepare orders and reconcile physical inventory safely. | Adjust stock with a reason; view stock history; mark eligible orders as Preparing. |
| Head Manager | Assign ordinary work roles and understand business/support activity. | Create ordinary accounts; assign operational roles; see non-PII dashboard KPIs and support-ticket totals. |
| Accountant | Keep the books and reconcile payments. | View revenue, refunds, receivables, VAT, and the payment ledger for any period; export CSV. |
| Security Manager | Protect ordinary accounts without becoming an unrestricted administrator. | Change only ordinary operational roles with a mandatory reason; activate/disable ordinary accounts; review audit activity; securely handle support tickets. |
| Database Administrator | Recover and operate the system in exceptional situations. | Protected break-glass access through Django superuser/administrator controls. |

### Delivered business rules

1. Public registration may create only a Buyer or Seller account.
2. A product has a unique non-empty SKU, positive price, active category, and non-negative stock.
3. Cart quantity is an integer from 1 through current stock. A zero-stock product cannot be added or ordered.
4. Checkout requires an authenticated Buyer or Seller, delivery address, permitted payment metadata, and at least one distinct product. It reserves stock, creates order/items/payment, or rolls back everything.
5. Warehouse stock adjustments require a meaningful reason and create immutable stock history plus an audit event.
6. Head Managers create/reassign only ordinary roles. Security Managers may also reassign only ordinary Buyer, Seller, Sales Manager, and Warehouse roles, but must record a reason and cannot edit themselves or protected accounts/roles. Security Managers can activate/disable those same ordinary accounts with a reason.
7. A customer has at most one review per product. Rating is an integer from 1 to 5; only its owner can edit/delete it, and public review data never exposes email/address.
8. Top products are ranked deterministically by average rating, review volume, then completed-order demand.
9. A wishlist is private to its owner. Saving an active zero-stock product automatically starts an active waiting-list alert; a customer can also explicitly join or leave a waiting list only while the product is unavailable.
10. When controlled inventory changes from zero to positive, each active waiting-list entry receives one in-app notification, then becomes inactive. The transaction locks relevant records to prevent duplicate restock notices. Cancelling a customer’s new order restores stock and preserves its products in that customer’s wishlist.
11. Client Support tickets are private to their customer. Customer accounts create/list their own tickets; authorised management, head-management, security, and administrator accounts can assign themselves, reply, transition status, and trigger a customer notification. The Head Manager dashboard shows active tickets, all tickets without a response, and average first-response time for the last 30 days; existing answered tickets use `updated_at` as an approximate historical first-response timestamp.
12. Full card numbers, CVC, expiry, and cardholder name are never accepted or stored by the API; the demo stores only card brand and last four digits.
13. **Automatic review checks.** Reviews without detected risk signals are auto-approved. Links, email addresses, phone-like numbers, Luhn-valid card numbers, and a small explicit profanity lexicon keep a review `pending` for human review; no review text is sent to an external service. Only `approved` reviews are public and count toward average rating, review count, catalogue rating filters, and Top products. Sales Managers and Head Managers may approve or reject flagged reviews; rejection needs a reason of at least 3 characters, visible only to the author. Decisions and automatic flags are audited. Reviews that existed before moderation was introduced remain approved.
14. **Accounting.** Accountants, Head Managers, and administrators read period reports built from payments: collected (`Paid`), refunded, receivables (`Pending` on active orders), booked sales (non-cancelled orders), and the VAT included in collected revenue (prices are VAT-inclusive; default 12 %, `ACCOUNTING_VAT_RATE`). Reports show customer IDs only. CSV exports are audited and neutralise spreadsheet formulas.
15. **Backups.** Database administrators can create and download portable backups; restore is command-line only, requires explicit confirmation, and first writes a safety backup.
16. **Search and filters.** Requests can be filtered and searched: orders (status, payment method/status, period, total range, staff-only customer ID; search by order number, product, staff-only delivery address), support tickets (status, category, period, staff-only assignment; search by number, text, staff-only customer name), and wishlist/waiting list (category, availability, waiting/notified; search by product, SKU, category). Filters only narrow what the role may already see; warehouse staff cannot filter by payment or customer. Catalogue search matches name, description, exact SKU, and category name, with price, rating, and stock filters. Invalid filter values return a validation error instead of being ignored.
17. **Continuous integration.** Every push runs the backend suite on PostgreSQL 16 (primary) and SQLite (compatibility), migration and deployment checks, a backup/restore smoke test, and the Angular build and unit tests.

### Acceptance criteria

- A customer completes catalogue → product detail → cart → validated checkout → order history in one session.
- Insufficient stock leaves both inventory and order records unchanged.
- Security Manager account changes require a reason, are audited, and cannot touch protected identities/roles.
- A customer can submit one 1–5 rating/review, see aggregate product rating, and see ranked top products.
- A zero-stock saved product appears in the customer’s waiting list; a zero-to-positive restock creates exactly one in-app notice per active waiter.
- A customer can create a support request, see only their own request, and receive an update after staff reply/triage.
- Catalogue searches, filters, sorting, and quantity controls respond on the first user action.
- A role cannot access protected UI routes or protected API endpoints outside its permission set.

## 2. Data and database design

### Entity relationship diagram

```mermaid
erDiagram
    USER ||--o{ ORDER : places
    USER o|--o{ PRODUCT : owns_as_seller
    CATEGORY ||--o{ PRODUCT : groups
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    ORDER ||--|| PAYMENT : has
    PRODUCT ||--o{ PRODUCT_STOCK_ADJUSTMENT : has_history
    USER o|--o{ PRODUCT_STOCK_ADJUSTMENT : performs
    USER ||--o{ PRODUCT_REVIEW : writes
    PRODUCT ||--o{ PRODUCT_REVIEW : receives
    USER ||--o{ WISHLIST_ITEM : saves
    PRODUCT ||--o{ WISHLIST_ITEM : is_saved
    USER ||--o{ WAITLIST_ITEM : waits_for
    PRODUCT ||--o{ WAITLIST_ITEM : is_waited_for
    USER ||--o{ CUSTOMER_NOTIFICATION : receives
    PRODUCT o|--o{ CUSTOMER_NOTIFICATION : concerns
    USER ||--o{ SUPPORT_TICKET : opens
    USER o|--o{ SUPPORT_TICKET : handles
    USER o|--o{ SECURITY_AUDIT_LOG : acts_in
    ORDER o|--o{ SECURITY_AUDIT_LOG : relates_to
    PRODUCT o|--o{ SECURITY_AUDIT_LOG : relates_to
```

Purchase-time price is held on `OrderItem`, so reports remain correct after a catalogue price changes. Database constraints enforce valid roles/statuses, positive prices/quantities, non-negative stock, review ratings from 1–5, one product row per order, and unique user/product pairs for reviews, wishlist entries, and waitlist entries.

### PostgreSQL and large catalogue search

PostgreSQL 16 is the project database for local development, CI, and deployment. Django connects to a local PostgreSQL server by default (`POSTGRES_*` settings or `DATABASE_URL`, optionally from the git-ignored `configdrf/.env`); `psycopg` is included in the dependency set, and `compose.postgres.yml` provisions PostgreSQL reproducibly with Docker. SQLite is kept only as an explicit, opt-in compatibility option that CI also checks.

PostgreSQL migrations enable `pg_trgm`, add GIN trigram indexes for product name/description, and add functional `UPPER(...)` GIN indexes matching Django's case-insensitive `icontains` catalogue lookup. Additional composite indexes cover catalogue, order, review, waiting-list, notification, and support-ticket workflows. See [PostgreSQL deployment](POSTGRESQL_DEPLOYMENT.md) for the required extension privilege, local setup, TLS, query-plan verification, backups, and scale guidance.

## 3. Application and development

The Angular application supplies catalogue search/filtering/sorting, product detail, ratings/reviews, top-products ranking, cart quantity controls, checkout validation, wishlist/waiting list, notification centre, client-support workspace, seller listing management, operational dashboards, secure account management, audit views, profile/password tools, and responsive loading/error feedback.

The Django REST API is the final authority for all business rules. It validates orders again at checkout, protects every role-specific endpoint, uses database transactions for checkout/restock/support-critical state, and records material operational/security actions. The first-click change-detection issue was fixed by restoring the Angular zone-based change-detection runtime.

## 4. Architecture and security

### Current architecture

```mermaid
flowchart LR
    U[Browser: Angular] -->|HTTPS or local proxy /api| API[Django REST API]
    API --> DB[(PostgreSQL 16)]
    API --> AUDIT[Audit, stock history, in-app notifications]
    U --> MAP[OpenStreetMap/Leaflet map view]
```

### Access and data protection

The UI hides irrelevant links and Angular guards reduce accidental navigation, while the backend independently checks every role. JWT access tokens are short lived; refresh tokens rotate and can be blacklisted on logout. Passwords are Django hashes and are write-only. Login/registration throttles, secure headers, active-account controls, reasoned and audited security actions, least-privilege permissions, and public-data minimisation reduce exposure.

Security Manager controls are deliberately bounded: the role can manage ordinary account roles/status but cannot edit its own account, Head Manager, Security Manager, or administrator accounts, and cannot grant protected roles. The Django administrator remains a separate protected recovery path.

## 5. Testing, analytics, and integration

- The automated Django system suite contains **59 passing tests**, including the previous core transaction/access coverage plus 39 new tests for security-role safeguards, reviews/ratings/top-products ranking, wishlist/waitlist ownership, restock notifications, cancellation preservation, client-support ownership/triage, and support dashboard KPIs. See [System test report](SYSTEM_TEST_REPORT.md).
- Angular build/unit checks and browser smoke checks validate the integrated screens and primary journeys.
- Angular and Django integrate through documented REST endpoints, JWT authorization, and a local development proxy. Leaflet/OpenStreetMap is limited to map presentation and does not receive application permissions.
- Head Managers receive business/support KPI counts; Sales Managers receive a 30-day product/revenue/units-sold report; Security Managers receive searchable audit activity; customers receive private in-app restock and support-update notifications.

## Future improvements

1. Replace demo card handling with a PCI-compliant provider using payment tokens and webhooks.
2. Add abuse reporting by customers, richer customer-feedback analytics, and recommendation features (review moderation is delivered).
3. Add email/SMS/push delivery in addition to the current in-app notification centre.
4. Add broader browser/UAT tests, load tests, support SLAs, and production monitoring/alerting (CI is delivered).
5. Deploy behind a managed HTTPS domain with managed PostgreSQL, connection pooling, backup/restore drills, query-plan evidence, and capacity planning.
