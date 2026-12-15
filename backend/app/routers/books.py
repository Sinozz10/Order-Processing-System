from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter()


class BookCreate(BaseModel):
    isbn: str = Field(pattern=r"^\d{13}$")
    title: str = Field(min_length=1, max_length=255)
    publisher_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    publication_year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0)
    stock_qty: int = Field(default=0, ge=0)
    threshold: int = Field(default=0, ge=0)


class BookUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    publisher_id: int = Field(gt=0)
    category_id: int = Field(gt=0)
    publication_year: int = Field(ge=1450, le=2100)
    price: float = Field(gt=0)
    stock_qty: int = Field(ge=0)
    threshold: int = Field(ge=0)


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
def list_books(search: str = "", conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT isbn, title, price, stock_qty
            FROM book
            WHERE title LIKE %s OR isbn LIKE %s
            ORDER BY title
            """,
            (f"%{search}%", f"%{search}%"),
        )
        return cur.fetchall()


@router.get("/categories")
def list_categories(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT category_id, name FROM category ORDER BY name")
        return cur.fetchall()


@router.get("/publishers")
def list_publishers(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT publisher_id, name FROM publisher ORDER BY name")
        return cur.fetchall()


@router.get("/authors")
def list_authors(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT author_id, name FROM author ORDER BY name")
        return cur.fetchall()


@router.get("/low-stock")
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


@router.post("", status_code=201)
def create_book(book: BookCreate, conn=Depends(get_conn)):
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
        cur.execute(
            """
            SELECT isbn, title, publisher_id, category_id, publication_year,
                   price, stock_qty, threshold
            FROM book
            WHERE isbn = %s
            """,
            (book.isbn,),
        )
        created_book = cur.fetchone()

    conn.commit()
    return created_book


@router.post("/categories", status_code=201)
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
        created_category = cur.fetchone()

    conn.commit()
    return created_category


@router.post("/publishers", status_code=201)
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
        created_publisher = cur.fetchone()

    conn.commit()
    return created_publisher


@router.post("/authors", status_code=201)
def create_author(author: AuthorCreate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO author (name) VALUES (%s)", (author.name,))
        author_id = cur.lastrowid
        cur.execute(
            "SELECT author_id, name FROM author WHERE author_id = %s",
            (author_id,),
        )
        created_author = cur.fetchone()

    conn.commit()
    return created_author


@router.post("/{isbn}/authors/{author_id}", status_code=201)
def add_author_to_book(isbn: str, author_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO book_author (isbn, author_id) VALUES (%s, %s)",
            (isbn, author_id),
        )

    conn.commit()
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


@router.delete("/{isbn}/authors/{author_id}")
def remove_author_from_book(isbn: str, author_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM book_author WHERE isbn = %s AND author_id = %s",
            (isbn, author_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Author link not found")

    conn.commit()
    return {"message": "Author unlinked from book"}


@router.put("/{isbn}")
def update_book(isbn: str, book: BookUpdate, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT isbn FROM book WHERE isbn = %s", (isbn,))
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
        cur.execute("SELECT * FROM book WHERE isbn = %s", (isbn,))
        updated_book = cur.fetchone()

    conn.commit()
    return updated_book


@router.delete("/{isbn}")
def delete_book(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT isbn FROM book WHERE isbn = %s", (isbn,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Book not found")

        cur.execute("DELETE FROM book WHERE isbn = %s", (isbn,))

    conn.commit()
    return {"message": "Book deleted", "isbn": isbn}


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
