from fastapi import APIRouter,Depends,HTTPException
from app.db import get_conn
from app.deps import require_admin
from datetime import date

router = APIRouter()


@router.get("/sales", dependencies=[Depends(require_admin)])
def sales_report(start: date, end: date, conn=Depends(get_conn)):
    if end < start:
        raise HTTPException(status_code=400, detail="'end' must be on or after 'start'")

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


