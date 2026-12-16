from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from app.security import hash_password, verify_password, create_access_token
from app.db import get_conn
from app.deps import require_customer
from datetime import datetime
import re

router = APIRouter()


class CheckoutRequest(BaseModel):
  card_number: str
  expiry_date: str  # Expected format: "MM/YY"

  @field_validator("card_number")
  @classmethod
  def validate_card_number(cls, value: str) -> str:
    # 1. Strip spaces and dashes
    cleaned = re.sub(r"[\s-]", "", value)

    # 2. Check exactly 16 digits
    if not re.match(r"^\d{16}$", cleaned):
      raise ValueError("Card number must be exactly 16 digits.")

    # 3. Optional: Luhn algorithm check
    if not cls._luhn_check(cleaned):
      raise ValueError("Invalid card number (failed Luhn check).")

    return cleaned

  @staticmethod
  def _luhn_check(card_number: str) -> bool:
    digits = [int(d) for d in card_number]
    # Double every second digit from the right
    for i in range(len(digits) - 2, -1, -2):
      doubled = digits[i] * 2
      digits[i] = doubled - 9 if doubled > 9 else doubled
    return sum(digits) % 10 == 0

  @field_validator("expiry_date")
  @classmethod
  def validate_expiry_date(cls, value: str) -> str:
    cleaned = value.strip()

    # Check MM/YY format (month 01-12, 2-digit year)
    if not re.match(r"^(0[1-9]|1[0-2])/\d{2}$", cleaned):
      raise ValueError("Expiry date must be in MM/YY format.")

    exp_month, exp_year = map(int, cleaned.split("/"))
    full_exp_year = 2000 + exp_year  # e.g., 26 -> 2026

    now = datetime.now()
    # Expired if the year is in the past, OR same year and month is in the past
    if (full_exp_year, exp_month) < (now.year, now.month):
      raise ValueError("Card has expired.")

    return cleaned



@router.post("/checkout")
def checkout(checkout_request: CheckoutRequest, current_user = Depends(require_customer),conn=Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute(
            """
                SELECT ci.isbn, ci.quantity, b.title, b.price, b.stock_qty
                FROM cart_item ci
                JOIN book b ON b.isbn = ci.isbn
                WHERE ci.account_id = %s
                FOR UPDATE
            """, (account_id,)
        )
        result = cur.fetchall()
        if not result:
            raise HTTPException(status_code=400, detail="Cart is empty")
        for item in result:
            if item['quantity'] >= item['stock_qty']:
                raise HTTPException(status_code=400, detail=f"Not enough stock for {item['title']}")

        cur.execute("""INSERT INTO SALE (account_id, card_last4) VALUES (%s, %s)""", (account_id, checkout_request.card_number[-4:]))
        sale_id = cur.lastrowid
        for item in result:
            cur.execute("""INSERT INTO SALE_ITEM (sale_id, isbn, quantity, unit_price) VALUES (%s, %s, %s, %s)""", (sale_id, item['isbn'], item['quantity'], item['price']))
            cur.execute("""UPDATE BOOK SET stock_qty = stock_qty - %s WHERE isbn = %s""", (item['quantity'], item['isbn']))
        cur.execute("""DELETE FROM CART_ITEM WHERE account_id = %s""", (account_id,))



    return {"message": "Checkout successful", "account_id": account_id}