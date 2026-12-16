from fastapi import APIRouter,Depends
from app.db import get_conn
from app.deps import require_admin

router = APIRouter()



@router.get("/category/top_books/{category_id}",dependencies=[Depends(require_admin)])
def top_books_by_category(category_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            select b.isbn, b.title, COALESCE(sum(si.quantity),0) as total_sales
            from book b
            join sale_item si on b.isbn = si.isbn
            where b.category_id = %s
            GROUP BY b.isbn,b.title
            ORDER BY sum(si.quantity) DESC
            LIMIT 3;
            """,
            (category_id,),
        )
        return cur.fetchall()