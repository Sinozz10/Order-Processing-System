from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.db import get_conn
from app.deps import require_admin

router = APIRouter()

BOOK_DETAIL_SELECT = """
    SELECT
        b.isbn,
        b.title,
        b.publisher_id,
        p.name AS publisher_name,
        b.category_id,
        c.name AS category_name,
        b.publication_year,
        b.price,
        b.stock_qty,
        b.threshold,
        (b.stock_qty > 0) AS available,
        GROUP_CONCAT(DISTINCT a.name ORDER BY a.name SEPARATOR '||') AS author_names
    FROM book b
    JOIN publisher p ON p.publisher_id = b.publisher_id
    JOIN category c ON c.category_id = b.category_id
    LEFT JOIN book_author ba ON ba.isbn = b.isbn
    LEFT JOIN author a ON a.author_id = ba.author_id
"""

BOOK_DETAIL_GROUP_BY = """
    GROUP BY
        b.isbn, b.title, b.publisher_id, p.name,
        b.category_id, c.name, b.publication_year,
        b.price, b.stock_qty, b.threshold
"""


def _format_book(row: dict | None) -> dict | None:
    if row is None:
        return None
    author_names = row.pop("author_names", None)
    row["available"] = bool(row["available"])
    row["authors"] = author_names.split("||") if author_names else []
    return row


def _fetch_book_detail(cur, isbn: str) -> dict | None:
    cur.execute(
        f"{BOOK_DETAIL_SELECT} WHERE b.isbn = %s {BOOK_DETAIL_GROUP_BY}",
        (isbn,),
    )
    return _format_book(cur.fetchone())


class BookCreate(BaseModel):
    isbn: str = Field(pattern=r"^\d{13}$")
    title: str = Field(min_length=1, max_length=255)
    publisher_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    publication_year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0)
    stock_qty: int = Field(default=0, ge=0)
    threshold: int = Field(default=0, ge=0)
    author_ids: list[int] = Field(min_length=1)


class BookUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    publisher_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    publication_year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0)
    stock_qty: int
    threshold: int = Field(ge=0)
    author_ids: list[int] | None = Field(default=None, min_length=1)


class BookStockUpdate(BaseModel):
    stock_qty: int | None = None
    delta: int | None = None


class CategoryCreate(BaseModel):
    category_id: int = Field(gt=0, le=255)
    name: Literal["Science", "Art", "Religion", "History", "Geography"]


class PublisherCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    address: str = Field(min_length=1, max_length=255)
    phone: str = Field(min_length=7, max_length=20)


class AuthorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)


@router.get("")
def list_books(
    search: str | None = Query(default=None),
    isbn: str | None = Query(default=None),
    title: str | None = Query(default=None),
    category: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    author: str | None = Query(default=None),
    author_id: int | None = Query(default=None),
    publisher: str | None = Query(default=None),
    publisher_id: int | None = Query(default=None),
    conn=Depends(get_conn),
):
    conditions: list[str] = []
    params: list = []

    if search:
        like = f"%{search}%"
        conditions.append(
            """(
                b.title LIKE %s
                OR b.isbn LIKE %s
                OR p.name LIKE %s
                OR c.name LIKE %s
                OR EXISTS (
                    SELECT 1
                    FROM book_author ba2
                    JOIN author a2 ON a2.author_id = ba2.author_id
                    WHERE ba2.isbn = b.isbn AND a2.name LIKE %s
                )
            )"""
        )
        params.extend([like, like, like, like, like])

    if isbn:
        conditions.append("b.isbn LIKE %s")
        params.append(f"%{isbn}%")

    if title:
        conditions.append("b.title LIKE %s")
        params.append(f"%{title}%")

    if category:
        conditions.append("c.name = %s")
        params.append(category)

    if category_id is not None:
        conditions.append("b.category_id = %s")
        params.append(category_id)

    if author:
        conditions.append(
            """EXISTS (
                SELECT 1
                FROM book_author ba2
                JOIN author a2 ON a2.author_id = ba2.author_id
                WHERE ba2.isbn = b.isbn AND a2.name LIKE %s
            )"""
        )
        params.append(f"%{author}%")

    if author_id is not None:
        conditions.append(
            """EXISTS (
                SELECT 1
                FROM book_author ba2
                WHERE ba2.isbn = b.isbn AND ba2.author_id = %s
            )"""
        )
        params.append(author_id)

    if publisher:
        conditions.append("p.name LIKE %s")
        params.append(f"%{publisher}%")

    if publisher_id is not None:
        conditions.append("b.publisher_id = %s")
        params.append(publisher_id)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"{BOOK_DETAIL_SELECT} {where_clause} {BOOK_DETAIL_GROUP_BY} ORDER BY b.title"

    with conn.cursor() as cur:
        cur.execute(query, tuple(params))
        return [_format_book(row) for row in cur.fetchall()]


@router.get("/categories")
def list_categories(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT category_id, name FROM category ORDER BY name")
        return cur.fetchall()


@router.get("/publishers")
def list_publishers(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT publisher_id, name, address, phone FROM publisher ORDER BY name")
        return cur.fetchall()


@router.get("/authors")
def list_authors(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT author_id, name FROM author ORDER BY name")
        return cur.fetchall()


@router.get("/low-stock", dependencies=[Depends(require_admin)])
def list_low_stock_books(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT isbn, title, stock_qty, threshold
            FROM book
            WHERE stock_qty <= threshold
            ORDER BY stock_qty, title
            """
        )
        return cur.fetchall()


@router.post("", status_code=201, dependencies=[Depends(require_admin)])
def create_book(book: BookCreate, conn=Depends(get_conn)):
    unique_author_ids = list(dict.fromkeys(book.author_ids))

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO book
                (isbn, title, publisher_id, category_id, publication_year,
                 price, stock_qty, threshold)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                book.isbn,
                book.title,
                book.publisher_id,
                book.category_id,
                book.publication_year,
                book.price,
                book.stock_qty,
                book.threshold,
            ),
        )
        cur.executemany(
            "INSERT INTO book_author (isbn, author_id) VALUES (%s, %s)",
            [(book.isbn, aid) for aid in unique_author_ids],
        )
        return _fetch_book_detail(cur, book.isbn)


@router.post("/categories", status_code=201, dependencies=[Depends(require_admin)])
def create_category(category: CategoryCreate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO category (category_id, name) VALUES (%s, %s)",
            (category.category_id, category.name),
        )
        cur.execute(
            "SELECT category_id, name FROM category WHERE category_id = %s",
            (category.category_id,),
        )
        return cur.fetchone()


@router.post("/publishers", status_code=201, dependencies=[Depends(require_admin)])
def create_publisher(publisher: PublisherCreate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO publisher (name, address, phone) VALUES (%s, %s, %s)",
            (publisher.name, publisher.address, publisher.phone),
        )
        publisher_id = cur.lastrowid
        cur.execute(
            """
            SELECT publisher_id, name, address, phone
            FROM publisher
            WHERE publisher_id = %s
            """,
            (publisher_id,),
        )
        return cur.fetchone()


@router.post("/authors", status_code=201, dependencies=[Depends(require_admin)])
def create_author(author: AuthorCreate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO author (name) VALUES (%s)", (author.name,))
        author_id = cur.lastrowid
        cur.execute(
            "SELECT author_id, name FROM author WHERE author_id = %s",
            (author_id,),
        )
        return cur.fetchone()


@router.post("/{isbn}/authors/{author_id}", status_code=201, dependencies=[Depends(require_admin)])
def add_author_to_book(isbn: str, author_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO book_author (isbn, author_id) VALUES (%s, %s)",
            (isbn, author_id),
        )

    return {
        "message": "Author linked to book",
        "isbn": isbn,
        "author_id": author_id,
    }


@router.get("/{isbn}/authors")
def get_book_authors(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT a.author_id, a.name
            FROM author a
            JOIN book_author ba ON ba.author_id = a.author_id
            WHERE ba.isbn = %s
            ORDER BY a.name
            """,
            (isbn,),
        )
        return cur.fetchall()


@router.delete("/{isbn}/authors/{author_id}", dependencies=[Depends(require_admin)])
def remove_author_from_book(isbn: str, author_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT author_id FROM book_author WHERE isbn = %s FOR UPDATE",
            (isbn,),
        )
        linked_ids = [row["author_id"] for row in cur.fetchall()]
        if author_id not in linked_ids:
            raise HTTPException(status_code=404, detail="Author link not found")
        if len(linked_ids) <= 1:
            raise HTTPException(
                status_code=400,
                detail="A book must have at least one author",
            )

        cur.execute(
            "DELETE FROM book_author WHERE isbn = %s AND author_id = %s",
            (isbn, author_id),
        )

    return {"message": "Author unlinked from book"}


@router.put("/{isbn}", dependencies=[Depends(require_admin)])
def update_book(isbn: str, book: BookUpdate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT isbn FROM book WHERE isbn = %s FOR UPDATE", (isbn,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Book not found")

        cur.execute(
            """
            UPDATE book
            SET title = %s, publisher_id = %s, category_id = %s,
                publication_year = %s, price = %s, stock_qty = %s,
                threshold = %s
            WHERE isbn = %s
            """,
            (
                book.title,
                book.publisher_id,
                book.category_id,
                book.publication_year,
                book.price,
                book.stock_qty,
                book.threshold,
                isbn,
            ),
        )

        if book.author_ids is not None:
            new_ids = list(dict.fromkeys(book.author_ids))
            # Insert new links before deleting removed ones so a book never hits 0 authors.
            # ON DUPLICATE KEY UPDATE preserves existing links without suppressing FK errors.
            cur.executemany(
                """
                INSERT INTO book_author (isbn, author_id)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE author_id = VALUES(author_id)
                """,
                [(isbn, aid) for aid in new_ids],
            )
            placeholders = ", ".join(["%s"] * len(new_ids))
            cur.execute(
                f"DELETE FROM book_author WHERE isbn = %s AND author_id NOT IN ({placeholders})",
                (isbn, *new_ids),
            )

        return _fetch_book_detail(cur, isbn)


@router.patch("/{isbn}/stock", dependencies=[Depends(require_admin)])
def update_book_stock(isbn: str, body: BookStockUpdate, conn=Depends(get_conn)):
    if (body.stock_qty is None) == (body.delta is None):
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of 'stock_qty' or 'delta'",
        )

    with conn.cursor() as cur:
        cur.execute("SELECT isbn FROM book WHERE isbn = %s FOR UPDATE", (isbn,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Book not found")

        if body.delta is not None:
            cur.execute(
                "UPDATE book SET stock_qty = stock_qty + %s WHERE isbn = %s",
                (body.delta, isbn),
            )
        else:
            cur.execute(
                "UPDATE book SET stock_qty = %s WHERE isbn = %s",
                (body.stock_qty, isbn),
            )

        return _fetch_book_detail(cur, isbn)


@router.delete("/{isbn}", dependencies=[Depends(require_admin)])
def delete_book(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT isbn FROM book WHERE isbn = %s", (isbn,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Book not found")

        cur.execute("DELETE FROM book WHERE isbn = %s", (isbn,))

    return {"message": "Book deleted", "isbn": isbn}


@router.get("/{isbn}")
def get_book(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        book = _fetch_book_detail(cur, isbn)

    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    return book
