# OnlineShop (QuickMart)

| | |
|---|---|
| **Lecture time** | Thursday, 16:00–19:00 |
| **Group number and name** | [group number and name] |
| **Team number** | 2 |
| **Project name** | Online Shop |
| **Repository** | https://github.com/Orazbayvs/BIS_Online_Shop-main-2 |

## Team

| Student ID | GitHub username | My contribution |
|---|---|---|
| 24B031758 | Orazbayvs (team account) | **Design and accounting:** blue redesign of the whole site (header, cards, layout); accounting report — revenue, refunds, receivables, VAT, CSV export; GitHub security audit with CodeQL |
| 24B031779 | Orazbayvs (team account) | **Reviews:** review moderation (approve / reject with a reason); automatic review checks — links, e-mails, phone and card numbers, bad words stay hidden until a manager decides |
| 24B031670 | Orazbayvs (team account) | **Database and backups:** `backup_db` / `restore_db` commands and the Backups page; backups on a schedule at a chosen time (`--time`, `--keep`, `--status`) |
| 24B032151 | Orazbayvs | **Testing and integration:** CI in GitHub Actions (tests on PostgreSQL and SQLite, frontend build); support statistics — response and resolution time, charts, categories; test report |
| 24B032020 | Orazbayvs (team account) | **Search and languages:** search and filters for orders, support tickets, wishlist / waiting list and catalogue; full English, Russian and Kazakh interface |

All five members worked on the project equally, each on their own part. The code was pushed through one team account (`Orazbayvs`); the table shows who built which part.

## What the system does

OnlineShop is a web shop with separate workspaces for every role in a small retail company:

* **Buyers and sellers** search and filter the catalogue, use the cart and checkout, write reviews, keep a wishlist and a waiting list for out-of-stock items, receive notifications and contact client support.
* **Staff** have their own pages: Sales Manager (orders, review moderation, support), Warehouse Staff (stock with reasons and history), Head Manager (dashboard, roles, support statistics), Accountant (accounting report and CSV), Security Manager (audit log, blocking ordinary accounts), Database Administrator (backups, Django admin).
* The backend checks every rule and role again, so the interface cannot be used to bypass permissions.

Stack: Angular 20 (frontend) · Django 6 + Django REST Framework + JWT (backend) · PostgreSQL 16 (database) · GitHub Actions + CodeQL (CI and security scanning).

## How to run

Tools: Python 3.12+ (CI uses 3.13), Node.js 22 with npm (Angular 20 needs 20.19+), PostgreSQL 16 (for example Postgres.app on macOS), Git.

```bash
git clone https://github.com/Orazbayvs/BIS_Online_Shop-main-2.git
cd BIS_Online_Shop-main-2

# 1. Settings: copy the example and change the secret key
cp .env.example OnlineShop/configdrf/.env

# 2. Database (PostgreSQL must be running)
createdb onlineshop

# 3. Backend
cd OnlineShop
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python configdrf/manage.py migrate
python configdrf/seed_data.py                           # demo catalogue from seed/catalogue.json
python configdrf/manage.py bootstrap_demo_accounts      # asks for a demo password
python configdrf/manage.py runserver                    # http://127.0.0.1:8000

# 4. Frontend (second terminal)
cd OnlineShop/frontend
npm install
npm start                                               # http://localhost:4200
```

Demo accounts (all use the password you typed in `bootstrap_demo_accounts`): `buyer.demo@quickmart.test`, `seller.demo@quickmart.test`, `sales.manager@quickmart.test`, `warehouse.staff@quickmart.test`, `head.manager@quickmart.test`, `accountant@quickmart.test`, `security.manager@quickmart.test`, and the administrator `dba@quickmart.test` (Django admin: http://127.0.0.1:8000/admin/). See [seed/README.md](seed/README.md).

Run the tests: `cd OnlineShop && python configdrf/manage.py test core` (98 tests) and `cd OnlineShop/frontend && npm test`.

## Status of the 4 demo components

| Component | Status | Where in the code |
|---|---|---|
| **5+ functions**: catalogue + cart + checkout; reviews with automatic checks and moderation; wishlist and waiting list with restock notifications; support tickets with statistics; accounting report with CSV; backups on a schedule; roles and audit log | Works | [core/views.py](OnlineShop/configdrf/core/views.py), [review_moderation.py](OnlineShop/configdrf/core/review_moderation.py), [support_stats.py](OnlineShop/configdrf/core/support_stats.py), [accounting.py](OnlineShop/configdrf/core/accounting.py), [backup.py](OnlineShop/configdrf/core/backup.py) |
| **Multi-language**: English, Russian, Kazakh; the choice is saved in the browser | Works | [language.service.ts](OnlineShop/frontend/src/app/services/language.service.ts), [i18n/ru.ts](OnlineShop/frontend/src/app/i18n/ru.ts), [i18n/kk.ts](OnlineShop/frontend/src/app/i18n/kk.ts) |
| **Search**: catalogue (name, description, SKU, category, price, rating, stock) and requests (orders, support tickets, wishlist/waiting list) | Works | [core/filters.py](OnlineShop/configdrf/core/filters.py), [pages/products/products.ts](OnlineShop/frontend/src/app/pages/products/products.ts) |
| **Admin panel**: Django admin for the administrator plus in-app staff pages (dashboard, people and roles, security centre, backups) | Works | [core/admin.py](OnlineShop/configdrf/core/admin.py), [pages/dashboard](OnlineShop/frontend/src/app/pages/dashboard/dashboard.ts), [pages/user-management](OnlineShop/frontend/src/app/pages/user-management) |

Screenshots: [docs/screenshots](docs/screenshots).

## Repository structure

| Path | Contents |
|---|---|
| `OnlineShop/` | Source code: `configdrf/` (Django backend), `frontend/` (Angular), `scripts/`, technical docs in `OnlineShop/docs/` |
| `docs/` | Aim, objectives, competitor analysis, SWOT, use-case, ER and architecture diagrams, screenshots |
| `seed/` | Demo data (`catalogue.json`) and how to load demo accounts |
| `.env.example` | Example settings without real secrets |
| `AI_USAGE.md` | Which AI tools we used, for what, and what we checked |
| `.github/workflows/` | CI (`ci.yml`) and CodeQL security scan (`codeql.yml`) |

No passwords or API keys are stored in the repository: secrets go to `OnlineShop/configdrf/.env`, which is git-ignored.
