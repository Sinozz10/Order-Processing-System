#!/usr/bin/env python3
"""
End-to-end test suite covering every requirement in DB - Project Fall2026.pdf.

Usage (from repo root, with Docker containers running and DB freshly seeded):
    ./scripts/reset-db.sh && python3 scripts/test-api.py
"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

passed = 0
failed = 0
failures: list[tuple[str, str]] = []


def req(method: str, path: str, body=None, token: str | None = None):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        f"{BASE_URL}{path}", data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        try:
            return err.code, json.loads(raw)
        except Exception:
            return err.code, raw


def check(section: str, name: str, condition: bool, detail=""):
    global passed, failed
    label = f"[{section}] {name}"
    if condition:
        print(f"  PASS  {label}")
        passed += 1
    else:
        print(f"  FAIL  {label} -> {detail}")
        failed += 1
        failures.append((label, str(detail)))


def main():
    print(f"Testing API at {BASE_URL}\n")

    # ------------------------------------------------------------------
    # Health & Demo Logins
    # ------------------------------------------------------------------
    st, data = req("GET", "/health")
    check("Health", "GET /health reports db=true", st == 200 and data == {"status": "ok", "db": True}, (st, data))

    st, admin_login = req("POST", "/auth/login", {"username": "admin", "password": "Admin123!"})
    check("Auth", "Admin login succeeds", st == 200 and admin_login.get("role") == "admin", (st, admin_login))
    admin_tok = admin_login["access_token"]

    st, sara_login = req("POST", "/auth/login", {"username": "sara", "password": "Customer123!"})
    check("Auth", "Customer sara login succeeds", st == 200 and sara_login.get("role") == "customer", (st, sara_login))
    sara_tok = sara_login["access_token"]

    st, omar_login = req("POST", "/auth/login", {"username": "omar", "password": "Customer123!"})
    check("Auth", "Customer omar login succeeds", st == 200 and omar_login.get("role") == "customer", (st, omar_login))
    omar_tok = omar_login["access_token"]

    # ------------------------------------------------------------------
    # Part 1.I — Database Relations & Integrity Constraints
    # ------------------------------------------------------------------
    print("\n--- Part 1.I: Database Relations & Integrity ---")
    st, cats = req("GET", "/books/categories")
    cat_names = {c["name"] for c in cats} if isinstance(cats, list) else set()
    check(
        "P1.I",
        "All 5 fixed categories exist",
        st == 200 and cat_names == {"Science", "Art", "Religion", "History", "Geography"},
        (st, cats),
    )

    st, bad_cat = req("POST", "/books/categories", {"category_id": 6, "name": "Cooking"}, token=admin_tok)
    check("P1.I", "Invalid category name rejected", st in (400, 422), (st, bad_cat))

    st, pub = req(
        "POST",
        "/books/publishers",
        {"name": "Alexandria Academic Press", "address": "10 El-Horreya Rd", "phone": "+20 3 592 0000"},
        token=admin_tok,
    )
    check("P1.I", "Create publisher with name, address, phone", st == 201 and pub.get("name") == "Alexandria Academic Press", (st, pub))

    st, dup_pub = req(
        "POST",
        "/books/publishers",
        {"name": "Alexandria Academic Press", "address": "Other St", "phone": "+20 3 592 1111"},
        token=admin_tok,
    )
    check("P1.I", "Duplicate publisher name rejected (409)", st == 409, (st, dup_pub))

    st, bad_phone = req(
        "POST",
        "/books/publishers",
        {"name": "Bad Phone Press", "address": "123 St", "phone": "-------"},
        token=admin_tok,
    )
    check("P1.I", "Publisher phone with zero digits rejected (400)", st == 400, (st, bad_phone))

    st, bad_addr = req(
        "POST",
        "/books/publishers",
        {"name": "Blank Addr Press", "address": "   ", "phone": "+20 100 222 3333"},
        token=admin_tok,
    )
    check("P1.I", "Publisher blank address rejected (400)", st == 400, (st, bad_addr))

    # Book must keep >= 1 author (9780345539434 'Cosmos' has sole author_id=6)
    st, del_last_author = req("DELETE", "/books/9780345539434/authors/6", token=admin_tok)
    check(
        "P1.I",
        "Deleting a book's sole remaining author is blocked (400)",
        st == 400,
        (st, del_last_author),
    )

    # ------------------------------------------------------------------
    # Part 1.II.1 — Add New Books (Admin Only)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.1: Add New Books (Admin Only) ---")
    new_book_payload = {
        "isbn": "9780134092669",
        "title": "Modern Operating Systems",
        "publisher_id": 1,
        "category_id": 1,
        "publication_year": 2022,
        "price": 79.50,
        "stock_qty": 15,
        "threshold": 5,
        "author_ids": [1, 2],
    }

    st, _ = req("POST", "/books", new_book_payload)
    check("P1.II.1", "Unauthenticated POST /books rejected", st in (401, 403), st)

    st, _ = req("POST", "/books", new_book_payload, token=sara_tok)
    check("P1.II.1", "Customer POST /books rejected (403)", st == 403, st)

    st, _ = req("POST", "/books", {**new_book_payload, "isbn": "12345"}, token=admin_tok)
    check("P1.II.1", "Invalid ISBN rejected", st in (400, 422), st)

    st, _ = req("POST", "/books", {**new_book_payload, "price": -5}, token=admin_tok)
    check("P1.II.1", "Negative/zero price rejected", st in (400, 422), st)

    st, _ = req("POST", "/books", {**new_book_payload, "author_ids": []}, token=admin_tok)
    check("P1.II.1", "Book with 0 authors rejected", st in (400, 422), st)

    st, _ = req("POST", "/books", {**new_book_payload, "isbn": "9780134092660", "author_ids": [9999]}, token=admin_tok)
    st_get, _ = req("GET", "/books/9780134092660")
    check("P1.II.1", "Invalid author_id fails (400) and rolls back book insert atomically", st == 400 and st_get == 404, (st, st_get))

    st, created = req("POST", "/books", new_book_payload, token=admin_tok)
    check(
        "P1.II.1",
        "Admin adds new book with threshold and multiple authors (201)",
        st == 201 and created.get("threshold") == 5 and len(created.get("authors", [])) == 2,
        (st, created),
    )

    st, dup_book = req("POST", "/books", new_book_payload, token=admin_tok)
    check("P1.II.1", "Duplicate ISBN rejected (409)", st == 409, (st, dup_book))

    # ------------------------------------------------------------------
    # Part 1.II.2 — Modify Existing Books (Admin Only)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.2: Modify Existing Books (Admin Only) ---")
    update_payload = {
        "title": "Modern Operating Systems (5th Ed)",
        "publisher_id": 1,
        "category_id": 1,
        "publication_year": 2023,
        "price": 84.00,
        "stock_qty": 15,
        "threshold": 6,
    }
    st, _ = req("PUT", "/books/9780134092669", update_payload, token=sara_tok)
    check("P1.II.2", "Customer PUT /books/{isbn} rejected (403)", st == 403, st)

    st, _ = req("PATCH", "/books/9780134092669/stock", {"delta": -1}, token=sara_tok)
    check("P1.II.2", "Customer PATCH /books/{isbn}/stock rejected (403)", st == 403, st)

    st, updated = req("PUT", "/books/9780134092669", update_payload, token=admin_tok)
    check(
        "P1.II.2a",
        "Admin updates existing book details",
        st == 200 and updated.get("title") == "Modern Operating Systems (5th Ed)" and updated.get("threshold") == 6,
        (st, updated),
    )

    st, dec = req("PATCH", "/books/9780134092669/stock", {"delta": -3}, token=admin_tok)
    check("P1.II.2b", "Admin decrements stock when copies sold (15 -> 12)", st == 200 and dec.get("stock_qty") == 12, (st, dec))

    st, neg_patch = req("PATCH", "/books/9780134092669/stock", {"delta": -50}, token=admin_tok)
    check(
        "P1.II.2c",
        "Negative stock via PATCH blocked by BEFORE UPDATE trigger (400)",
        st == 400 and "negative" in str(neg_patch).lower(),
        (st, neg_patch),
    )

    st, neg_put = req("PUT", "/books/9780134092669", {**update_payload, "stock_qty": -1}, token=admin_tok)
    check(
        "P1.II.2c",
        "Negative stock via PUT blocked by BEFORE UPDATE trigger (400)",
        st == 400 and "negative" in str(neg_put).lower(),
        (st, neg_put),
    )

    # ------------------------------------------------------------------
    # Part 1.II.3 — Place Orders on Books (AFTER UPDATE Trigger)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.3: Auto-Place Publisher Orders (AFTER UPDATE Trigger) ---")
    # 9780199299027 starts with stock_qty=11, threshold=10, and 0 seeded orders
    _, before_cnt = req("GET", "/reports/orders/book/9780199299027", token=admin_tok)
    orders_start = before_cnt["total_orders"]

    req("PATCH", "/books/9780199299027/stock", {"stock_qty": 10}, token=admin_tok)
    _, at_thresh_cnt = req("GET", "/reports/orders/book/9780199299027", token=admin_tok)
    check(
        "P1.II.3a",
        "Stock dropping 11 -> 10 (at threshold) does NOT trigger order",
        at_thresh_cnt["total_orders"] == orders_start,
        (orders_start, at_thresh_cnt),
    )

    req("PATCH", "/books/9780199299027/stock", {"stock_qty": 9}, token=admin_tok)
    _, below_thresh_cnt = req("GET", "/reports/orders/book/9780199299027", token=admin_tok)
    _, all_orders = req("GET", "/orders", token=admin_tok)
    new_auto_order = next((o for o in all_orders if o["isbn"] == "9780199299027"), None)
    check(
        "P1.II.3a-b",
        "Stock dropping 10 -> 9 (below threshold) auto-places constant-qty (50) Pending order",
        below_thresh_cnt["total_orders"] == orders_start + 1
        and new_auto_order is not None
        and new_auto_order["quantity"] == 50
        and new_auto_order["status"] == "Pending",
        (orders_start, below_thresh_cnt, new_auto_order),
    )

    req("PATCH", "/books/9780199299027/stock", {"stock_qty": 5}, token=admin_tok)
    _, still_below_cnt = req("GET", "/reports/orders/book/9780199299027", token=admin_tok)
    check(
        "P1.II.3a",
        "Stock dropping 9 -> 5 (already below threshold) does NOT spam duplicate order",
        still_below_cnt["total_orders"] == below_thresh_cnt["total_orders"],
        (below_thresh_cnt, still_below_cnt),
    )

    # 9780133970777 already has a seeded Pending order (#6): dropping 12 -> 9 must NOT duplicate it
    _, existing_before = req("GET", "/reports/orders/book/9780133970777", token=admin_tok)
    req("PATCH", "/books/9780133970777/stock", {"stock_qty": 9}, token=admin_tok)
    _, existing_after = req("GET", "/reports/orders/book/9780133970777", token=admin_tok)
    check(
        "P1.II.3a",
        "Crossing below threshold when a Pending order already exists does NOT create a duplicate",
        existing_after["total_orders"] == existing_before["total_orders"],
        (existing_before, existing_after),
    )

    # ------------------------------------------------------------------
    # Part 1.II.4 — Confirm Orders (Admin Only)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.4: Confirm Orders (Admin Only) ---")
    st, _ = req("GET", "/orders", token=sara_tok)
    check("P1.II.4", "Customer GET /orders rejected (403)", st == 403, st)

    st, _ = req("POST", "/orders/confirm/4", token=sara_tok)
    check("P1.II.4", "Customer POST /orders/confirm/{id} rejected (403)", st == 403, st)

    st, orders_list = req("GET", "/orders", token=admin_tok)
    check("P1.II.4", "Admin can list publisher orders", st == 200 and len(orders_list) >= 6, (st, len(orders_list)))

    # Order #4 is Pending for 9780553380163 (stock_qty=0, quantity=50)
    st, conf = req("POST", "/orders/confirm/4", token=admin_tok)
    _, b4 = req("GET", "/books/9780553380163")
    check(
        "P1.II.4a-b",
        "Admin confirms Pending order #4 and stock increases 0 -> 50",
        st == 200 and b4.get("stock_qty") == 50 and b4.get("available") is True,
        (st, conf, b4),
    )

    st, reconf = req("POST", "/orders/confirm/4", token=admin_tok)
    _, b4_again = req("GET", "/books/9780553380163")
    check(
        "P1.II.4",
        "Re-confirming order #4 rejected (400) and stock stays 50",
        st == 400 and b4_again.get("stock_qty") == 50,
        (st, reconf, b4_again),
    )

    st, missing_ord = req("POST", "/orders/confirm/9999", token=admin_tok)
    check("P1.II.4", "Confirming non-existent order returns 404", st == 404, (st, missing_ord))

    # ------------------------------------------------------------------
    # Part 1.II.5 & Part 2.2 — Search for Books (Admin & Customer)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.5 & Part 2.2: Book Search ---")
    st, res = req("GET", "/books?isbn=9780133970777", token=sara_tok)
    check("P1.II.5a", "Search by ISBN returns matching book", st == 200 and len(res) == 1 and res[0]["isbn"] == "9780133970777", (st, res))

    st, res = req("GET", "/books?title=Sapiens", token=sara_tok)
    check("P1.II.5a", "Search by title returns matching book", st == 200 and len(res) == 1 and "Sapiens" in res[0]["title"], (st, res))

    st, res = req("GET", "/books?category=History", token=sara_tok)
    check("P1.II.5b", "Search by category returns only History books", st == 200 and len(res) == 3 and all(b["category_name"] == "History" for b in res), (st, res))

    st, res = req("GET", "/books?author=Elmasri", token=sara_tok)
    check(
        "P1.II.5b",
        "Search by author matches & preserves all co-authors",
        st == 200 and len(res) >= 1 and "Shamkant B. Navathe" in res[0]["authors"],
        (st, res),
    )

    st, res = req("GET", "/books?publisher=Oxford", token=admin_tok)
    check("P1.II.5b", "Search by publisher returns Oxford books", st == 200 and len(res) == 3 and all("Oxford" in b["publisher_name"] for b in res), (st, res))

    required_fields = {"isbn", "title", "publisher_name", "category_name", "publication_year", "price", "stock_qty", "available", "authors"}
    check("P1.II.5c", "Search returns full book details & availability", required_fields.issubset(res[0].keys()), res[0].keys())

    # ------------------------------------------------------------------
    # Part 1.II.6 — System Reports (Admin Only)
    # ------------------------------------------------------------------
    print("\n--- Part 1.II.6: System Reports (Admin Only) ---")
    for rpath in [
        "/reports/sales?start=2026-01-01&end=2026-12-31",
        "/reports/sales/top_customers",
        "/reports/category/top_books/1",
        "/reports/orders/book/9780133970777",
        "/reports/orders/unconfirmed",
    ]:
        st, _ = req("GET", rpath, token=sara_tok)
        check("P1.II.6", f"Customer blocked from {rpath} (403)", st == 403, st)

    st, r6a = req("GET", "/reports/sales?start=2026-01-01&end=2026-12-31", token=admin_tok)
    check("P1.II.6a", "Sales report returns total_quantity & total_sales", st == 200 and r6a["total_quantity"] > 0 and float(r6a["total_sales"]) > 0, (st, r6a))

    st, r6a_bad = req("GET", "/reports/sales?start=2026-12-31&end=2026-01-01", token=admin_tok)
    check("P1.II.6a", "Sales report rejects end < start (400)", st == 400, (st, r6a_bad))

    st, r6b = req("GET", "/reports/sales/top_customers", token=admin_tok)
    spends = [float(c["total_spent"]) for c in r6b] if isinstance(r6b, list) else []
    check(
        "P1.II.6b",
        "Top 5 customers (last 3 months) returns 5 sorted DESC & excludes >3m-old leader Youssef",
        st == 200 and len(r6b) == 5 and spends == sorted(spends, reverse=True) and all(c["first_name"] != "Youssef" for c in r6b),
        (st, r6b),
    )

    st, r6c = req("GET", "/reports/category/top_books/1", token=admin_tok)
    copies = [int(b["total_sales"]) for b in r6c] if isinstance(r6c, list) else []
    check(
        "P1.II.6c",
        "Top 3 selling books in Science returns 3 sorted DESC",
        st == 200 and len(r6c) == 3 and copies == sorted(copies, reverse=True),
        (st, r6c),
    )

    st, r6d = req("GET", "/reports/orders/book/9780062316097", token=admin_tok)
    check("P1.II.6d", "Total times book 9780062316097 ordered == 1", st == 200 and r6d.get("total_orders") == 1, (st, r6d))

    st, r6e = req("GET", "/reports/orders/unconfirmed", token=admin_tok)
    unconf_ids = {o["order_id"] for o in r6e} if isinstance(r6e, list) else set()
    unconf_keys = {"order_id", "isbn", "quantity", "order_date"}
    check(
        "P1.II.6e",
        "Pending publisher orders lists unconfirmed orders with required fields (excludes confirmed #4)",
        st == 200 and 4 not in unconf_ids and {5, 6}.issubset(unconf_ids) and unconf_keys.issubset(r6e[0].keys()),
        (st, r6e),
    )

    # ------------------------------------------------------------------
    # Part 2 — Customer Signup, Login & Profile Edit (Part 2.1)
    # ------------------------------------------------------------------
    print("\n--- Part 2 & 2.1: Customer Signup, Login & Edit Profile ---")
    st, _ = req("POST", "/auth/login", {"username": "ghost_user", "password": "Password123!"})
    check("P2", "Unregistered user login rejected (401)", st == 401, st)

    st, _ = req("POST", "/auth/login", {"username": "sara", "password": "WrongPassword!"})
    check("P2", "Wrong password login rejected (401)", st == 401, st)

    new_cust = {
        "username": "test_student",
        "password": "OldPassword1!",
        "first_name": "Laila",
        "last_name": "Sami",
        "email": "laila.sami@example.com",
        "phone": "+20 109 888 7766",
        "shipping_address": "12 Cleopatra St, Alexandria",
    }
    st, signup_res = req("POST", "/auth/signup", new_cust)
    check("P2", "New customer signup succeeds & returns customer JWT", st == 200 and signup_res.get("role") == "customer", (st, signup_res))
    laila_tok = signup_res["access_token"]

    st, dup_user = req("POST", "/auth/signup", new_cust)
    check("P2", "Duplicate username/email signup rejected (409)", st == 409, (st, dup_user))

    st, bad_email = req("POST", "/auth/signup", {**new_cust, "username": "laila2", "email": "not-an-email"})
    check("P2", "Signup with invalid email rejected by DB CHECK (400)", st == 400, (st, bad_email))

    st, me_upd = req(
        "POST",
        "/auth/me",
        {"first_name": "Layla", "shipping_address": "99 Shatby St, Alexandria", "password": "NewPassword2!"},
        token=laila_tok,
    )
    check("P2.1", "Customer edits personal info & password", st == 200 and me_upd.get("first_name") == "Layla", (st, me_upd))

    st_old, _ = req("POST", "/auth/login", {"username": "test_student", "password": "OldPassword1!"})
    st_new, _ = req("POST", "/auth/login", {"username": "test_student", "password": "NewPassword2!"})
    check("P2.1", "Old password rejected (401) and new password accepted (200)", st_old == 401 and st_new == 200, (st_old, st_new))

    # ------------------------------------------------------------------
    # Part 2.3 — Manage Shopping Cart (Customer Only)
    # ------------------------------------------------------------------
    print("\n--- Part 2.3: Shopping Cart ---")
    st, _ = req("GET", "/cart", token=admin_tok)
    check("P2.3", "Admin blocked from GET /cart (403)", st == 403, st)

    st, _ = req("POST", "/cart/9780345539434?quantity=0", token=laila_tok)
    check("P2.3", "Adding quantity=0 rejected (422)", st == 422, st)

    st, _ = req("POST", "/cart/9780345539434?quantity=999", token=laila_tok)
    check("P2.3", "Adding quantity > stock rejected (400)", st == 400, st)

    st1, a1 = req("POST", "/cart/9780345539434?quantity=2", token=laila_tok)  # Cosmos: $18.00
    st2, a2 = req("POST", "/cart/9780345539434?quantity=1", token=laila_tok)  # increments to 3
    st3, a3 = req("POST", "/cart/9780714832470?quantity=1", token=laila_tok)  # Story of Art: $45.00
    check("P2.3", "Add books & increment existing cart item", st1 == 200 and st2 == 200 and a2["quantity"] == 3 and st3 == 200, (a1, a2, a3))

    st, cart = req("GET", "/cart", token=laila_tok)
    # 3 * 18.00 + 1 * 45.00 = 99.00
    check(
        "P2.3",
        "View cart shows individual unit_price, item_subtotal & total_price == 99.00",
        st == 200 and len(cart["items"]) == 2 and float(cart["total_price"]) == 99.0,
        (st, cart),
    )

    st, dec_c = req("DELETE", "/cart/decrease/9780345539434", token=laila_tok)
    check("P2.3", "Decrease cart item quantity (3 -> 2)", st == 200 and dec_c.get("new_quantity") == 2, (st, dec_c))

    st, rem_c = req("DELETE", "/cart/9780714832470", token=laila_tok)
    st_again, _ = req("DELETE", "/cart/9780714832470", token=laila_tok)
    check("P2.3", "Remove item from cart (200) and repeat remove returns 404", st == 200 and st_again == 404, (st, st_again))

    # ------------------------------------------------------------------
    # Part 2.4 — Checkout Shopping Cart
    # ------------------------------------------------------------------
    print("\n--- Part 2.4: Checkout Shopping Cart ---")
    st, _ = req("POST", "/checkout", {"card_number": "4242424242424242", "expiry_date": "12/28"}, token=admin_tok)
    check("P2.4", "Admin blocked from POST /checkout (403)", st == 403, st)

    st, _ = req("POST", "/checkout", {"card_number": "4242424242424242", "expiry_date": "12/28"}, token=sara_tok)
    check("P2.4", "Empty cart checkout rejected (400)", st == 400, st)

    st, _ = req("POST", "/checkout", {"card_number": "1234", "expiry_date": "12/28"}, token=laila_tok)
    check("P2.4", "Short credit card number rejected (422)", st == 422, st)

    st, _ = req("POST", "/checkout", {"card_number": "4242424242424243", "expiry_date": "12/28"}, token=laila_tok)
    check("P2.4", "Card failing Luhn check rejected (422)", st == 422, st)

    st, _ = req("POST", "/checkout", {"card_number": "4242424242424242", "expiry_date": "01/20"}, token=laila_tok)
    check("P2.4", "Expired credit card rejected (422)", st == 422, st)

    # Sara buys ALL 10 remaining copies of 9780078022159 (stock_qty=10, threshold=10 -> 0)
    # This must deduct stock, clear cart, AND trigger an automatic Pending reorder of 50!
    _, ord_before_chk = req("GET", "/reports/orders/book/9780078022159", token=admin_tok)
    req("POST", "/cart/9780078022159?quantity=10", token=sara_tok)
    st, chk_sara = req("POST", "/checkout", {"card_number": "4242-4242-4242-4242", "expiry_date": "12/28"}, token=sara_tok)
    _, book_after = req("GET", "/books/9780078022159")
    _, sara_cart_after = req("GET", "/cart", token=sara_tok)
    _, ord_after_chk = req("GET", "/reports/orders/book/9780078022159", token=admin_tok)
    check(
        "P2.4",
        "Valid checkout succeeds (buying last copy 10 -> 0), clears cart & auto-triggers publisher reorder",
        st == 200
        and isinstance(chk_sara.get("sale_id"), int)
        and book_after["stock_qty"] == 0
        and sara_cart_after["items"] == []
        and ord_after_chk["total_orders"] == ord_before_chk["total_orders"] + 1,
        (st, chk_sara, book_after, sara_cart_after, ord_before_chk, ord_after_chk),
    )

    # Atomic rollback test: Laila has 2 copies of Cosmos (stock=35), also adds 2 of 9781903682159 (stock=14).
    # Admin drops 9781903682159 stock to 1 before checkout -> checkout must fail AND Cosmos stock must stay 35!
    req("POST", "/cart/9781903682159?quantity=2", token=laila_tok)
    req("PATCH", "/books/9781903682159/stock", {"stock_qty": 1}, token=admin_tok)
    st_fail, fail_msg = req("POST", "/checkout", {"card_number": "4242424242424242", "expiry_date": "12/28"}, token=laila_tok)
    _, cosmos_after = req("GET", "/books/9780345539434")
    _, laila_cart_after = req("GET", "/cart", token=laila_tok)
    check(
        "P2.4",
        "Checkout with insufficient stock on 2nd item fails (400) and leaves 1st item stock & cart intact",
        st_fail == 400 and cosmos_after["stock_qty"] == 35 and len(laila_cart_after["items"]) == 2,
        (st_fail, fail_msg, cosmos_after, laila_cart_after),
    )

    # ------------------------------------------------------------------
    # Part 2.5 — View Past Orders
    # ------------------------------------------------------------------
    print("\n--- Part 2.5: View Past Orders ---")
    st, _ = req("GET", "/reports/sales/my", token=admin_tok)
    check("P2.5", "Admin blocked from GET /reports/sales/my (403)", st == 403, st)

    st, sara_orders = req("GET", "/reports/sales/my", token=sara_tok)
    new_sale = next((o for o in sara_orders if o["sale_id"] == chk_sara["sale_id"]), None)
    check(
        "P2.5",
        "Customer sees detailed past order (sale_id, date, card_last4, items with isbn/title, total_price)",
        st == 200
        and new_sale is not None
        and new_sale["card_last4"] == "4242"
        and float(new_sale["total_price"]) == 945.0
        and new_sale["items"][0]["isbn"] == "9780078022159"
        and "title" in new_sale["items"][0],
        (st, new_sale),
    )

    st, laila_orders = req("GET", "/reports/sales/my", token=laila_tok)
    check("P2.5", "Customer without completed sales sees empty list (no data leak)", st == 200 and laila_orders == [], (st, laila_orders))

    # ------------------------------------------------------------------
    # Part 2.6 — Logout Clears Shopping Cart
    # ------------------------------------------------------------------
    print("\n--- Part 2.6: Logout Clears Cart ---")
    _, omar_before = req("GET", "/cart", token=omar_tok)
    st, _ = req("POST", "/auth/logout", token=omar_tok)
    _, omar_after = req("GET", "/cart", token=omar_tok)
    check(
        "P2.6",
        "POST /auth/logout wipes all items in customer's cart",
        len(omar_before["items"]) == 2 and st == 200 and omar_after["items"] == [] and omar_after["total_price"] == 0,
        (omar_before, st, omar_after),
    )

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    print(f"\n====================================================")
    print(f"TOTAL: {passed} passed, {failed} failed")
    print(f"====================================================")
    if failures:
        print("\nFailed checks:")
        for lbl, det in failures:
            print(f"  - {lbl}: {det}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
