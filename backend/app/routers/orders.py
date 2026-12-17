from fastapi import APIRouter, Depends, HTTPException

from app.db import get_conn
from app.deps import require_admin

router = APIRouter()


@router.get("", dependencies=[Depends(require_admin)])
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


@router.post("/confirm/{order_id}", dependencies=[Depends(require_admin)])
def confirm_order(order_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT status, isbn, quantity
            FROM publisher_order
            WHERE order_id = %s
            FOR UPDATE
            """,
            (order_id,),
        )
        order = cur.fetchone()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if order["status"] != "Pending":
            raise HTTPException(status_code=400, detail="Order is already confirmed")

        # Stock is incremented automatically by trg_publisher_order_after_update
        # when status transitions from 'Pending' to 'Confirmed'.
        cur.execute(
            """
            UPDATE publisher_order
            SET status = 'Confirmed'
            WHERE order_id = %s
            """,
            (order_id,),
        )

    return {
        "message": "Order confirmed and stock updated",
        "order_id": order_id,
        "isbn": order["isbn"],
        "quantity_added": order["quantity"],
    }
