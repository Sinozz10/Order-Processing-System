from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.security import hash_password, verify_password, create_access_token
from app.db import get_conn
from app.deps import get_current_user

router = APIRouter()

class accountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=100)
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: str = Field(min_length=5, max_length=100)
    phone: str = Field(min_length=7, max_length=20)
    shipping_address: str = Field(min_length=1, max_length=255)

class accountLogin(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=100)

class accountUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    email: str | None = Field(default=None, min_length=5, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    shipping_address: str | None = Field(default=None, min_length=1, max_length=255)
    password: str | None = Field(default=None, min_length=6, max_length=100)


@router.post("/signup")
def signup(account: accountCreate, conn=Depends(get_conn)):
    hashed_password = hash_password(account.password)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO account (username, password_hash, first_name, last_name, email, phone, shipping_address, role)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                account.username,
                hashed_password,
                account.first_name,
                account.last_name,
                account.email,
                account.phone,
                account.shipping_address,
                "customer",
            ),
        )
        new_account_id = cur.lastrowid

        token = create_access_token(new_account_id, account.username, "customer")
        return {"access_token": token, "token_type": "bearer", "role": "customer"}


@router.post("/login")
def login(account: accountLogin, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT account_id, password_hash, role FROM account WHERE username = %s",
            (account.username,),
        )
        result = cur.fetchone()
        if result is None:
            raise HTTPException(status_code=401, detail="Invalid username or password")

        if not verify_password(account.password, result["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid username or password")

        token = create_access_token(result["account_id"], account.username, result["role"])
        return {"access_token": token, "token_type": "bearer", "role": result["role"]}


@router.get("/me")
def get_account_info(current_user=Depends(get_current_user), conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT account_id, username, first_name, last_name, email, phone, shipping_address, role
            FROM account
            WHERE account_id = %s
            """,
            (current_user["account_id"],),
        )
        user = cur.fetchone()
        if user is None:
            raise HTTPException(status_code=404, detail="Account not found")
        return user


@router.post("/me")
def update_account_info(
    updates: accountUpdate,
    current_user=Depends(get_current_user),
    conn=Depends(get_conn),
):
    fields = []
    values = []

    for col in ("first_name", "last_name", "email", "phone", "shipping_address"):
        val = getattr(updates, col)
        if val is not None:
            fields.append(f"{col} = %s")
            values.append(val)

    if updates.password is not None:
        fields.append("password_hash = %s")
        values.append(hash_password(updates.password))

    if not fields:
        raise HTTPException(status_code=400, detail="No fields provided to update")

    values.append(current_user["account_id"])
    query = f"UPDATE account SET {', '.join(fields)} WHERE account_id = %s"

    with conn.cursor() as cur:
        cur.execute(query, tuple(values))
        cur.execute(
            """
            SELECT account_id, username, first_name, last_name, email, phone, shipping_address, role
            FROM account
            WHERE account_id = %s
            """,
            (current_user["account_id"],),
        )
        user = cur.fetchone()
        if user is None:
            raise HTTPException(status_code=404, detail="Account not found")
        return user



@router.post("/logout")
def logout(current_user=Depends(get_current_user),conn = Depends(get_conn)):
    account_id = current_user["account_id"]
    with conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM cart_item WHERE account_id = %s
            """,(account_id,),
        )
    return {"message": "Logout successful"}

