from fastapi import APIRouter, Depends, HTTPException
from app.db import get_conn


router = APIRouter()

@router.get("")
def list_books(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT isbn, title, price, stock_qty FROM book ORDER BY title")
        return cur.fetchall()

@router.get("/{isbn}")
def get_book(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT isbn, title, price, stock_qty
            FROM book
            WHERE isbn = %s
            """,
            (isbn,),
        )
        book = cur.fetchone()

    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    return book