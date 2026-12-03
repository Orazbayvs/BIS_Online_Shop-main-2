# Demo data

| File / command | What it creates |
|---|---|
| `catalogue.json` | 5 categories and 15 demo products (name, price, description, stock, image) |
| `python configdrf/seed_data.py` | Loads `catalogue.json` into the database. Safe to run again: products are updated, stock is not changed |
| `python configdrf/manage.py bootstrap_demo_accounts` | Creates one demo account per role. It asks for the password, so no password is stored in the repository |

Run both commands from the `OnlineShop/` folder after `migrate`.

Demo accounts created:

| Role | E-mail |
|---|---|
| Buyer | buyer.demo@quickmart.test |
| Seller | seller.demo@quickmart.test |
| Sales Manager | sales.manager@quickmart.test |
| Warehouse Staff | warehouse.staff@quickmart.test |
| Head Manager | head.manager@quickmart.test |
| Accountant | accountant@quickmart.test |
| Security Manager | security.manager@quickmart.test |
| Database Administrator (superuser, Django admin) | dba@quickmart.test |

These are demo accounts on the `.test` domain, for local use only.
