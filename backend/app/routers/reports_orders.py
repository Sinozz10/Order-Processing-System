from fastapi import APIRouter,Depends
from app.db import get_conn
from app.deps import require_admin


router = APIRouter()




@router.get("/orders/unconfirmed",dependencies=[Depends(require_admin)])
def list_unconfirmed_orders(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_id, isbn, quantity, order_date
            FROM publisher_order
            WHERE status = 'Pending'
            ORDER BY order_date DESC
            """
        )
        return cur.fetchall()



@router.get("/orders/book/{isbn}",dependencies=[Depends(require_admin)])
def book_orders_report(isbn: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            select count(po.order_id) as total_orders
            from publisher_order po
            where po.isbn = %s
            """,
            (isbn,),
        )
        return cur.fetchone()