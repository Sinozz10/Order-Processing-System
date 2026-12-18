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
    if path.startswith("/books"):
        return "A book with that ISBN already exists."
    return "That record already exists."

@app.exception_handler(pymysql.MySQLError)
async def mysql_error_handler(request: Request, exc: pymysql.MySQLError):
    code = exc.args[0] if exc.args else None
    msg = exc.args[1] if len(exc.args) > 1 else str(exc)

    if code == 1062:                               # UNIQUE / PK duplicate
        return JSONResponse(status_code=409, content={"detail": duplicate_message(msg, request.url.path)})
    if code in (1644, 3819, 1452, 1048, 1265):     # trigger SIGNAL / CHECK / FK / NOT NULL / ENUM
        return JSONResponse(status_code=400, content={"detail": msg})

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