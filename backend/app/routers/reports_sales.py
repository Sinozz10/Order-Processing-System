from fastapi import APIRouter,Depends
from app.db import get_conn
from app.deps import require_admin

router = APIRouter()



@router.get("/sales/{start}/{end}",dependencies=[Depends(require_admin)])
def sales_report(start: str, end: str, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            select COALESCE(sum(si.quantity),0) as total_quantity, COALESCE(sum(si.quantity*si.unit_price),0) as total_sales
            from sale s
            join sale_item si ON s.sale_id = si.sale_id
            WHERE s.sale_date >= %s 
            AND s.sale_date < %s;
            """,
            (start, end),
        )
        return cur.fetchall()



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


