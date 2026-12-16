from fastapi import APIRouter, Depends, HTTPException, Query
from app.db import get_conn
from app.deps import require_customer

router = APIRouter()




@router.get("")
def get_cart_items(current_user=Depends(require_customer), conn=Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute("""
            SELECT b.isbn, b.title, ci.quantity,
                b.price AS unit_price,
                (ci.quantity * b.price) AS item_subtotal
            from cart_item ci 
            join book b on ci.isbn = b.isbn
            where ci.account_id = %s
            """, (account_id,))

        items = cur.fetchall()
        total_price = sum(item["item_subtotal"] for item in items)
        return {"items": items, "total_price": total_price}




    # checks that the book exists
    # checks that the quantity requested does not exceed the stock quantity
    # if the book is already in the cart, it increments the quantity 
    # other wise inesrts into the cart_item 
    @router.post("/{isbn}")
    def add_to_cart(
        isbn: str,
        quantity: int = Query(default=1, gt=0),
        current_user=Depends(require_customer),
        conn=Depends(get_conn),
    ):
        account_id = current_user["account_id"]
        with conn.cursor() as cur:
            cur.execute("SELECT stock_qty FROM book WHERE isbn = %s", (isbn,))
            book = cur.fetchone()
            if book is None:
                raise HTTPException(status_code=404, detail="Book not found")

            cur.execute(
                "SELECT quantity FROM cart_item WHERE account_id = %s AND isbn = %s",
                (account_id, isbn),
            )
            existing_item = cur.fetchone()
            new_quantity = (existing_item["quantity"] if existing_item else 0) + quantity

            if new_quantity > book["stock_qty"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Only {book['stock_qty']} copies available in stock",
                )

            if existing_item:
                cur.execute(
                    "UPDATE cart_item SET quantity = %s WHERE account_id = %s AND isbn = %s",
                    (new_quantity, account_id, isbn),
                )
            else:
                cur.execute(
                    "INSERT INTO cart_item (account_id, isbn, quantity) VALUES (%s, %s, %s)",
                    (account_id, isbn, quantity),
                )
            return {"message": "Item added to cart", "quantity": new_quantity}
    






# 2 deletes endpoints: one for removing an item completely, and another for decreasing the quantity by 1.

@router.delete("/decrease/{isbn}")
def decrease_cart_item_quantity(isbn: str, current_user=Depends(require_customer), conn=Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute("SELECT quantity FROM cart_item WHERE account_id = %s AND isbn = %s", (account_id, isbn))
        item = cur.fetchone()
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found in cart")
        
        new_quantity = item["quantity"] - 1
        if new_quantity <= 0:
            cur.execute("DELETE FROM cart_item WHERE account_id = %s AND isbn = %s", (account_id, isbn))
            return {"message": "Item removed from cart"}
        else:
            cur.execute("UPDATE cart_item SET quantity = %s WHERE account_id = %s AND isbn = %s", (new_quantity, account_id, isbn))
            return {"message": "Item quantity decreased", "new_quantity": new_quantity}


@router.delete("/{isbn}")
def remove_cart_item(isbn: str, current_user=Depends(require_customer), conn=Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute("DELETE FROM cart_item WHERE account_id = %s AND isbn = %s", (account_id, isbn))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Item not found in cart")
        return {"message": "Item removed from cart"}

