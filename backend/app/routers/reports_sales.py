from fastapi import APIRouter,Depends,HTTPException
from app.db import get_conn
from app.deps import require_admin,require_customer
from datetime import date

router = APIRouter()


@router.get("/sales", dependencies=[Depends(require_admin)])
def sales_report(start: date, end: date, conn=Depends(get_conn)):
    if end < start:
        raise HTTPException(status_code=400, detail="End date must be on or after start date.")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(si.quantity), 0) AS total_quantity,
                COALESCE(SUM(si.quantity * si.unit_price), 0) AS total_sales
            FROM sale s
            JOIN sale_item si ON s.sale_id = si.sale_id
            WHERE s.sale_date >= %s
            AND s.sale_date < DATE_ADD(%s, INTERVAL 1 DAY)
            """,
            (start, end),
        )
        return cur.fetchone()



@router.get("/sales/top_customers",dependencies=[Depends(require_admin)])
def top_customers_report(conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            select a.account_id, a.first_name, a.last_name,COALESCE(SUM(si.quantity * si.unit_price), 0) AS total_spent
            from account a
            join sale s ON a.account_id = s.account_id
            join sale_item si on s.sale_id = si.sale_id
            WHERE s.sale_date >= DATE_SUB(NOW(), INTERVAL 3 MONTH)
            GROUP BY a.account_id,a.first_name,a.last_name
            ORDER BY COALESCE(sum(si.quantity * si.unit_price),0) DESC
            LIMIT 5;
            """
        )
        return cur.fetchall()




@router.get("/sales/my")
def customer_sales_report(current_user=Depends(require_customer), conn=Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute(
            """
                SELECT
                    s.sale_id,
                    s.sale_date,
                    s.card_last4,
                    si.isbn,
                    b.title,
                    si.quantity,
                    si.unit_price,
                    (si.quantity * si.unit_price) AS item_total
                FROM sale s
                JOIN sale_item si ON s.sale_id = si.sale_id
                JOIN book b ON si.isbn = b.isbn
                WHERE s.account_id = %s
  		        ORDER BY s.sale_date DESC, s.sale_id DESC
                """,
            (account_id,),
        )
        rows = cur.fetchall()
        orders = {}
        for row in rows:
            sid = row["sale_id"]
            if sid not in orders:
                orders[sid] = {
                    "sale_id": sid,
                    "sale_date": row["sale_date"],
                    "card_last4": row["card_last4"],
                    "total_price": 0,
                    "items": [],
                }
            orders[sid]["total_price"] += row["item_total"]
            orders[sid]["items"].append({
                "isbn": row["isbn"],
                "title": row["title"],
                "quantity": row["quantity"],
                "unit_price": row["unit_price"],
                "item_total": row["item_total"],
            })
        return list(orders.values())
    