import re
import pymysql
from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.routers import auth, books, cart, checkout, orders, reports_sales, reports_catalog, reports_orders
from app.db import get_conn

app = FastAPI(title="Bookstore Order Processing API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://localhost:3000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

DUPLICATE_MESSAGES = {
    "username": "That username is already taken.",
    "email": "An account with that email already exists.",
}

CHECK_MESSAGES = {
    "chk_account_email": "Please enter a valid email address (for example, name@example.com).",
    "chk_account_phone": "Please enter a valid phone number (7–15 digits; spaces, +, -, and parentheses allowed).",
    "chk_account_customer_info": "Phone number and shipping address are required for customer accounts.",
    "chk_account_first_name": "First name cannot be blank.",
    "chk_account_last_name": "Last name cannot be blank.",
    "chk_account_username": "Username cannot be blank.",
    "chk_publisher_phone": "Please enter a valid publisher phone number (7–15 digits; spaces, +, -, and parentheses allowed).",
    "chk_publisher_name": "Publisher name cannot be blank.",
    "chk_publisher_address": "Publisher address cannot be blank.",
    "chk_category_name": "Category must be one of: Science, Art, Religion, History, or Geography.",
    "chk_author_name": "Author name cannot be blank.",
    "chk_book_isbn": "ISBN must be exactly 13 digits.",
    "chk_book_title": "Book title cannot be blank.",
    "chk_book_price": "Price must be greater than zero.",
    "chk_book_stock": "Stock quantity cannot be negative.",
    "chk_book_threshold": "Low stock threshold cannot be negative.",
    "chk_book_year": "Publication year must be between 1450 and 2100.",
    "chk_cart_qty": "Quantity must be at least 1.",
    "chk_sale_card": "Card last four digits must be 4 numeric digits.",
    "chk_si_qty": "Order quantity must be at least 1.",
    "chk_si_price": "Unit price must be greater than zero.",
    "chk_po_qty": "Replenishment order quantity must be at least 1.",
}

FK_MESSAGES = {
    "fk_book_publisher": "Selected publisher does not exist.",
    "fk_book_category": "Selected category does not exist.",
    "fk_ba_book": "Book not found.",
    "fk_ba_author": "One or more selected authors do not exist.",
    "fk_cart_account": "Account not found.",
    "fk_cart_book": "Book not found.",
    "fk_sale_account": "Account not found.",
    "fk_si_sale": "Sale not found.",
    "fk_si_book": "Book not found.",
    "fk_po_book": "Book not found.",
}


def _human_field(col: str) -> str:
    return col.replace("_", " ").capitalize()


def duplicate_message(msg: str, path: str) -> str:
    match = re.search(r"for key '([^']+)'", msg)
    key = match.group(1).split(".")[-1] if match else ""
    if key in DUPLICATE_MESSAGES:
        return DUPLICATE_MESSAGES[key]
    # Publisher and category names are both called 'name', so the path tells them apart.
    if path.startswith("/books/publishers"):
        return "A publisher with that name already exists."
    if path.startswith("/books/categories"):
        return "That category already exists."
    if "/authors/" in path:
        return "That author is already linked to this book."
    if path.startswith("/books"):
        return "A book with that ISBN already exists."
    return "That record already exists."


def check_message(msg: str) -> str:
    match = re.search(r"Check constraint '([^']+)'", msg)
    name = match.group(1) if match else ""
    return CHECK_MESSAGES.get(name, "One or more fields have an invalid value.")


def fk_message(msg: str) -> str:
    match = re.search(r"CONSTRAINT `([^`]+)`", msg)
    name = match.group(1) if match else ""
    return FK_MESSAGES.get(name, "Referenced record does not exist.")


def column_error_message(msg: str, suffix: str, fallback: str) -> str:
    match = re.search(r"(?:Column|column) '([^']+)'", msg)
    if match:
        return f"{_human_field(match.group(1))} {suffix}"
    return fallback


@app.exception_handler(pymysql.MySQLError)
async def mysql_error_handler(request: Request, exc: pymysql.MySQLError):
    code = exc.args[0] if exc.args else None
    msg = exc.args[1] if len(exc.args) > 1 else str(exc)

    if code == 1062:                               # UNIQUE / PK duplicate
        return JSONResponse(status_code=409, content={"detail": duplicate_message(msg, request.url.path)})
    if code == 1451:                               # FK parent delete/update blocked
        return JSONResponse(status_code=409, content={"detail": "Cannot delete this record because it is referenced by existing records."})
    if code == 1644:                               # trigger SIGNAL (already human-readable)
        return JSONResponse(status_code=400, content={"detail": msg})
    if code == 3819:                               # CHECK constraint
        return JSONResponse(status_code=400, content={"detail": check_message(msg)})
    if code == 1452:                               # FK missing parent
        return JSONResponse(status_code=400, content={"detail": fk_message(msg)})
    if code == 1048:                               # NOT NULL
        return JSONResponse(status_code=400, content={"detail": column_error_message(msg, "is required.", "A required field is missing.")})
    if code == 1406:                               # Data too long
        return JSONResponse(status_code=400, content={"detail": column_error_message(msg, "is too long.", "One of the fields is too long.")})
    if code == 1264:                               # Number too large for its column
        return JSONResponse(status_code=400, content={"detail": column_error_message(msg, "is out of range.", "One of the numbers is out of range.")})
    if code == 1265:                               # Invalid ENUM / truncated value
        return JSONResponse(status_code=400, content={"detail": "One or more fields have an invalid value."})

    return JSONResponse(status_code=500, content={"detail": f"Database error ({code})"})


@app.get("/health", tags=["Health"])
def health_check(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 AS ok")
        row = cur.fetchone()
    return {"status": "ok", "db": bool(row and row["ok"] == 1)}

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(books.router, prefix="/books", tags=["books"])
app.include_router(cart.router, prefix="/cart", tags=["user cart"])
app.include_router(orders.router, prefix="/orders", tags=["publisher orders"])
app.include_router(checkout.router, tags=["checkout"])
app.include_router(reports_sales.router,   prefix="/reports", tags=["Admin reports"])
app.include_router(reports_catalog.router, prefix="/reports", tags=["Admin reports"])
app.include_router(reports_orders.router,  prefix="/reports", tags=["Admin reports"])