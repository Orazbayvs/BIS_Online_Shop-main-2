# OnlineShop — project documents

Team 2 · Thursday 16:00–19:00 · Online Shop

Contents: [problem](#problem-and-users) · [aim](#aim) · [objectives](#objectives) · [competitors](#competitor-analysis) · [SWOT](#swot) · [use-case diagram](#use-case-diagram) · [ER diagram](#er-diagram) · [architecture](#architecture) · [screenshots](#screenshots)

More technical detail (business rules, acceptance criteria, tests, PostgreSQL, backups): [OnlineShop/docs](../OnlineShop/docs).

## Problem and users

Small shops in Kazakhstan often run their online sales with several separate tools: a website or marketplace page for buyers, spreadsheets for stock and money, and chat messengers for customer questions. Because of this, stock goes wrong, nobody sees how fast customers get an answer, and it is unclear which employee may do what. Our users are the buyers and sellers of the shop and its staff: sales manager, warehouse staff, head manager, accountant, security manager and database administrator.

## Aim

To build a secure web shop where buyers can find and order products and every staff role has its own workspace with only the rights it needs.

## Objectives

1. A buyer can search and filter the catalogue, add products to the cart and place an order; the order is refused if stock is not enough (checked by automated tests).
2. Each of the 8 roles sees only its own pages and API endpoints; the backend checks every request (role-access tests in `core/tests.py`).
3. Staff can work with support tickets and see support statistics: first response time, resolution time, share answered within 24 hours.
4. The interface works in 3 languages (English, Russian, Kazakh) and keeps the user's choice.
5. Every push to GitHub runs the automated tests on PostgreSQL and SQLite and builds the frontend; all 98 backend tests pass.

## Competitor analysis

| Competitor | What they do well | Weak points | How we are different |
|---|---|---|---|
| **Kaspi.kz (Kaspi Магазин)** | Huge audience in Kazakhstan, fast payment and instalments inside the Kaspi app | A shop is one of many sellers inside Kaspi's platform; the shop cannot run its own staff workflow, stock reasons, audit or support statistics there | Our system is the shop's own: staff roles, stock history with reasons, audit log, support desk with statistics, own backups |
| **Wildberries** | Very large catalogue and delivery network, low prices | Seller pays commission and follows marketplace rules; little control over customer contact and data | Shop keeps its own customer data and support; review rules are transparent (automatic checks + moderation with reasons) |
| **Ozon** | Good search and filters, ratings and reviews, seller analytics | Analytics are about sales on Ozon only; no internal roles such as accountant or security manager for a small company | Built-in accounting report (VAT, refunds, receivables, CSV) and role-based security with audit |

## SWOT

| **Strengths** | **Weaknesses** |
|---|---|
| 8 separate roles with backend permission checks and audit log · automated tests (98) run in CI on PostgreSQL and SQLite · 3 languages · support statistics and accounting report · backups on a schedule | Payments are simulated (no real payment provider) · notifications are only inside the site (no e-mail/SMS) · not deployed to a public server yet · small team, one shared GitHub account until now |
| **Opportunities** | **Threats** |
| Connect a real payment provider (tokens, webhooks) · e-mail/Telegram notifications · mobile version · product recommendations from reviews and orders | Strong marketplaces (Kaspi, Wildberries, Ozon) already have the buyers · security attacks on a public shop · rules for personal data and payments |

## Use-case diagram

8 actors, 15 use cases. Source: [diagrams/use_case.dot](diagrams/use_case.dot).

![Use-case diagram](diagrams/use_case.png)

## ER diagram

9 main entities with primary keys (PK), foreign keys (FK) and unique keys (UK). Source: [diagrams/er_diagram.mmd](diagrams/er_diagram.mmd). The full model also has waiting list, notifications, stock adjustments and the audit log ([models.py](../OnlineShop/configdrf/core/models.py)).

![ER diagram](diagrams/er_diagram.png)

## Architecture

![Architecture](diagrams/architecture.png)

The browser runs the Angular app. It calls the Django REST API with a JWT token (in development through the `/api` proxy). Django checks the rules and roles and stores data in PostgreSQL 16 through the Django ORM. GitHub Actions runs the tests and the CodeQL security scan on every push.

## Screenshots

| | |
|---|---|
| ![Search](screenshots/01_search_catalogue.png) Catalogue search | ![Russian](screenshots/02_language_ru.png) Russian interface |
| ![Kazakh](screenshots/03_language_kk.png) Kazakh interface | ![Support statistics](screenshots/04_support_statistics.png) Support statistics |
| ![Dashboard](screenshots/05_dashboard.png) Head manager dashboard | ![Admin](screenshots/06_admin_panel.png) Django admin panel |
| ![Moderation](screenshots/07_review_moderation.png) Review moderation (automatic check) | ![Orders](screenshots/08_orders_filters.png) Order filters |
