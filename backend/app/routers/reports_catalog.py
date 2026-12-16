from fastapi import APIRouter,Depends
from app.db import get_conn
from app.deps import require_admin

router = APIRouter()



@router.get("/category/top_books/{category_id}",dependencies=[Depends(require_admin)])
def top_books_by_category(category_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT b.isbn, b.title, COALESCE(SUM(si.quantity), 0) AS total_quantity_sold
            """,
            (category_id,),
        )
        return cur.fetchall()