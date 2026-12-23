# Order Processing System

An online bookstore built around its database. Customers search the catalogue, fill a cart and check out by card; administrators manage books, confirm publisher orders and read sales reports. When a sale takes a book below its stock threshold, a MySQL trigger orders 50 more copies from the publisher.

Final project for the Database Systems course, Alexandria University, Fall 2026, supervised by Prof. Dr. Yousry Taha.

**Stack:** MySQL 8.0, FastAPI, PyMySQL, HTML/CSS/JavaScript, nginx, Docker Compose

## Contents

- [Quick start](#quick-start)
- [Try the main flow](#try-the-main-flow)
- [Features](#features)
- [Architecture](#architecture)
- [Database](#database)
- [API](#api)
- [Testing](#testing)
- [Configuration](#configuration)
- [Running without Docker](#running-without-docker)
- [Troubleshooting](#troubleshooting)
- [Known limits](#known-limits)
- [Team](#team)

## Quick start

You need Docker with Compose 2.24 or later.

```bash
git clone https://github.com/sinozz10/Order-Processing-System.git
cd Order-Processing-System
docker compose up -d --build
```

The first start takes longer because MySQL creates the tables, installs the triggers and loads the sample data. Check that everything is up with `docker compose ps`.

| Service | Address |
|---|---|
| Store | http://localhost:5173 |
| API documentation (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Sample accounts:

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `Admin123!` |
| Customer | `omar` | `Customer123!` |

These accounts are for local use only. Customers can also sign up from the store; administrators cannot.

## Try the main flow

This shows checkout and automatic restocking together. It assumes freshly loaded sample data.

1. Sign in as `omar`. The cart already holds two titles.
2. Add one copy of *Database System Concepts*. It has 10 in stock and a threshold of 10.
3. Check out with card number `4111 1111 1111 1111` and any future expiry date. No payment is taken.
4. Sign out, then sign in as `admin` and open the publisher orders. A Pending order for 50 copies is there; nobody created it by hand.
5. Confirm the order. Stock goes from 9 to 59, and the order can no longer be changed.

## Features

**Customers**

- Browse and search the catalogue by title, ISBN, author, category or publisher
- Add, reduce and remove cart items, with individual and total prices
- Check out by card, checked for length, check digit (Luhn) and expiry date
- View past orders and edit their account details
- Signing out empties the cart

**Administrators**

- Add and edit books, and add new authors and publishers
- Set the stock and threshold of each book
- See low-stock books, and view and confirm publisher orders
- Run five reports: sales for a day or a period, top five customers in the last three months, top three books in a category, pending orders, and how many times a book has been reordered

## Architecture

```mermaid
flowchart TD
    U([Customer or administrator]) --> F["Frontend<br/>nginx, port 5173"]
    F -->|JSON over HTTP| A["API<br/>FastAPI, port 8000"]
    A -->|SQL, one transaction per request| T[("MySQL 8.0<br/>tables and constraints")]
    T -->|stock and order changes| G["Triggers"]
    G -->|new orders, updated stock| T
```

```text
.
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py          # app setup and database error messages
│       ├── db.py            # connection; commit or rollback per request
│       ├── deps.py          # sign-in and role checks
│       ├── security.py      # password hashing and tokens
│       ├── config.py        # environment settings
│       └── routers/         # accounts, books, cart, checkout, orders, reports
├── database/
│   ├── schema.sql           # tables, keys and checks
│   ├── triggers.sql         # stock rules and automatic ordering
│   ├── seed.sql             # sample data
│   └── trigger_tests.sql    # trigger checks with expected values
├── frontend/                # index.html, app.js, styles.css
├── scripts/
│   ├── reset-db.sh          # rebuild the database
│   └── test-api.py          # API test suite
└── docker-compose.yml
```

## Database

```mermaid
erDiagram
    PUBLISHER ||--o{ BOOK : publishes
    CATEGORY ||--o{ BOOK : classifies
    BOOK ||--|{ BOOK_AUTHOR : "written by"
    AUTHOR ||--o{ BOOK_AUTHOR : writes
    BOOK ||--o{ PUBLISHER_ORDER : "restocked by"
    ACCOUNT ||--o{ CART_ITEM : holds
    BOOK ||--o{ CART_ITEM : "added to"
    ACCOUNT ||--o{ SALE : places
    SALE ||--|{ SALE_ITEM : contains
    BOOK ||--o{ SALE_ITEM : "sold in"

    BOOK {
        char isbn PK
        varchar title
        int publisher_id FK
        tinyint category_id FK
        smallint publication_year
        decimal price
        int stock_qty
        int threshold
    }
    PUBLISHER {
        int publisher_id PK
        varchar name
        varchar address
        varchar phone
    }
    CATEGORY {
        tinyint category_id PK
        varchar name
    }
    AUTHOR {
        int author_id PK
        varchar name
    }
    BOOK_AUTHOR {
        char isbn PK, FK
        int author_id PK, FK
    }
    ACCOUNT {
        int account_id PK
        varchar username
        varchar password_hash
        varchar first_name
        varchar last_name
        varchar email
        varchar phone
        varchar shipping_address
        enum role
    }
    CART_ITEM {
        int account_id PK, FK
        char isbn PK, FK
        int quantity
    }
    SALE {
        int sale_id PK
        int account_id FK
        datetime sale_date
        char card_last4
    }
    SALE_ITEM {
        int sale_id PK, FK
        char isbn PK, FK
        int quantity
        decimal unit_price
    }
    PUBLISHER_ORDER {
        int order_id PK
        char isbn FK
        int quantity
        datetime order_date
        enum status
    }
```

### Triggers

| Trigger | What it does |
|---|---|
| `trg_book_before_insert` | Rejects a new book with negative stock or a negative threshold |
| `trg_book_before_update` | Rejects any change that would make stock or the threshold negative |
| `trg_book_after_update` | Orders 50 copies when stock falls from at or above the threshold to below it |
| `trg_publisher_order_before_update` | Rejects changes to an order that is already Confirmed |
| `trg_publisher_order_after_update` | Adds the ordered copies to stock when an order is confirmed |

A book with a Pending order is not ordered again, and a threshold of 0 turns automatic ordering off for that book.

### Design decisions

- **Checkout is one transaction.** It locks the cart lines and their books, records the sale, deducts the stock and empties the cart. If any step fails, everything is rolled back.
- **Sales keep their own price.** `sale_item.unit_price` stores what the customer paid, so later price changes do not alter past orders or reports.
- **Rules live in the database.** Keys, checks and triggers apply even to changes made outside the API.
- **Sensitive data is limited.** Passwords are hashed with Argon2, and only the last four digits of a card are stored.

## API

Full request and response details are at `/docs`. Protected routes need the token from `/auth/login` in an `Authorization: Bearer <token>` header; it lasts 120 minutes by default.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | Public | Create a customer account |
| POST | `/auth/login` | Public | Get a token |
| GET, POST | `/auth/me` | Signed in | View or update your details |
| POST | `/auth/logout` | Signed in | Empty the cart |
| GET | `/books` | Public | List and search books |
| GET | `/books/{isbn}` | Public | View one book |
| GET | `/books/{isbn}/authors` | Public | List a book's authors |
| GET | `/books/categories`, `/books/publishers`, `/books/authors` | Public | Lists used by the forms |
| POST | `/books` | Admin | Add a book |
| PUT | `/books/{isbn}` | Admin | Edit a book |
| PATCH | `/books/{isbn}/stock` | Admin | Set or adjust stock |
| GET | `/books/low-stock` | Admin | List low-stock books |
| POST | `/books/categories`, `/books/publishers`, `/books/authors` | Admin | Add a category, publisher or author |
| POST, DELETE | `/books/{isbn}/authors/{author_id}` | Admin | Link or unlink an author |
| GET | `/cart` | Customer | View the cart |
| POST, DELETE | `/cart/{isbn}` | Customer | Add or remove a book |
| DELETE | `/cart/decrease/{isbn}` | Customer | Reduce the quantity by one |
| POST | `/checkout` | Customer | Place the order |
| GET | `/orders` | Admin | List publisher orders |
| POST | `/orders/confirm/{order_id}` | Admin | Confirm a publisher order |
| GET | `/reports/sales?start=YYYY-MM-DD&end=YYYY-MM-DD` | Admin | Sales for a day or a period |
| GET | `/reports/sales/top_customers` | Admin | Top five customers, last three months |
| GET | `/reports/category/top_books/{category_id}` | Admin | Top three books in a category |
| GET | `/reports/orders/unconfirmed` | Admin | Pending publisher orders |
| GET | `/reports/orders/book/{isbn}` | Admin | Times a book has been reordered |
| GET | `/reports/sales/my` | Customer | Your past orders |

`/books` accepts `search`, `title`, `isbn`, `author`, `category` and `publisher`, alone or combined:

```bash
curl "http://localhost:8000/books?category=Science&author=Sagan"
```

## Testing

The tests change data, so reset the database before each run. **The reset deletes everything in it** and reloads the sample data. On Windows, run these commands in Git Bash or WSL.

**API:** 77 checks covering accounts, the catalogue, cart, checkout, publisher orders and reports. Needs Python 3.10 or later and no extra packages.

```bash
./scripts/reset-db.sh
python3 scripts/test-api.py
```

**Triggers:** prints each result; compare it with the expected value beside the query in the file. The cases that must be refused are commented out there and are run one at a time.

```bash
./scripts/reset-db.sh
docker compose exec -T db sh -c 'mysql --table -uroot -p"$MYSQL_ROOT_PASSWORD" order_processing' < database/trigger_tests.sql
```

## Configuration

The defaults work as they are. To change them, copy `.env.example` to `.env` in the project root and edit it.

| Variable | Default | Purpose |
|---|---|---|
| `DB_NAME` | `order_processing` | Database name |
| `DB_USER`, `DB_PASSWORD` | `bookstore_user`, `bookstore_dev_password` | Account the API uses |
| `DB_ROOT_PASSWORD` | `root_dev_password` | MySQL root password |
| `DB_PORT` | `3306` | MySQL port on your computer |
| `APP_PORT` | `8000` | API port on your computer |
| `FRONTEND_PORT` | `5173` | Store port on your computer |
| `JWT_SECRET` | development value | Signs the tokens; use a random value of at least 32 characters outside local use |

- If you change `APP_PORT`, also change `API_BASE` at the top of `frontend/app.js`.
- If you change `FRONTEND_PORT`, also add the new address to `allow_origins` in `backend/app/main.py`.
- MySQL reads the database name, user and passwords only when it first creates its data. To apply a change to them, run `docker compose down -v` and start again; this deletes the current data.

## Running without Docker

You need Python 3.10 or later and MySQL 8.0.

1. Create the database, its user and the sample data. This works where `sudo mysql` signs you in as root, as on Ubuntu:

   ```bash
   ./scripts/reset-db.sh
   ```

2. Start the API:

   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

3. In a second terminal, from the project root, serve the store:

   ```bash
   python3 -m http.server 5173 --directory frontend
   ```

## Troubleshooting

| Problem | Fix |
|---|---|
| Port 3306 is already in use | Another MySQL is running. Put `DB_PORT=3307` in `.env`, then run `docker compose up -d` |
| Tables or sample data are missing or out of date | Run `./scripts/reset-db.sh`, or `docker compose down -v` followed by `docker compose up -d` |
| The store opens but shows no books | Open http://localhost:8000/health, then read `docker compose logs backend` |
| Tests fail on a second run | Reset the database first |
| "Connection reset by peer" right after a restart | The API is still starting; wait a few seconds and try again |

To stop the project, run `docker compose down`. Your data is kept.

## Known limits

- Card details are checked for format only. There is no payment provider, and no real card should be used.
- Signing out empties the cart, but the token itself stays valid until it expires.
- Books cannot be deleted, so past orders and reports stay complete.

## Team

| Name | GitHub |
|---|---|
| Yassin Khaled | [@Sinozz10](https://github.com/Sinozz10) |
| Ahmed Rabea | [@Rabea25](https://github.com/Rabea25) |
| Mamdouh Moustafa | [@MNafee](https://github.com/MNafee) |
| Seif Diaa | [@Seif-Diaa](https://github.com/Seif-Diaa) |

## License

[BSD 3-Clause](LICENSE)