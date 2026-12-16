from fastapi import APIRouter, Depends, HTTPException
from app.db import get_conn
from app.deps import require_admin

router = APIRouter()



@router.get("",dependencies=[Depends(require_admin)])
def list_orders(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT *
            FROM publisher_order
            ORDER BY order_date DESC
            """
        )
        return cur.fetchall()


@router.post("/confirm/{order_id}",dependencies=[Depends(require_admin)])
def confirm_order(order_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute("SELECT status FROM publisher_order WHERE order_id = %s FOR UPDATE;", (order_id,))
        order = cur.fetchone()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if order["status"] == "Confirmed":
            raise HTTPException(status_code=400, detail="Order is already confirmed")
        
        cur.execute(
            """
            UPDATE publisher_order
            SET status = 'Confirmed'
            WHERE order_id = %s
            """, (order_id,)
        )
        cur.execute(
            """
            UPDATE book
            JOIN publisher_order po ON book.isbn = po.isbn
            SET stock_qty = stock_qty + po.quantity
            WHERE po.order_id = %s
            AND   book.isbn = po.isbn 
            """, (order_id,))
        return {"message": "Order confirmed and stock updated"}




