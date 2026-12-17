# Third party libraries
from fastapi import FastAPI, HTTPException, Response, status, Request, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel
import bcrypt
import redis
import smtplib
from email.message import EmailMessage

# Modules
from database_connection import get_connection
from redis_connection import redis_server
import config

# standard libraries
from contextlib import contextmanager
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
import time
import re
from typing import Optional

SESSION_KEY, SESSION_EXPIRY = "session_id", timedelta(minutes=300)
OTP_EXPIRY = timedelta(minutes=5)

redis_client = redis_server()

@contextmanager
def db_connection(dictionary=True):
    db = get_connection()
    cursor = db.cursor(dictionary=dictionary)
    try:
        yield cursor
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        cursor.close()
        db.close()

def character_generator():
    return secrets.token_hex(40)

def session_token_generator(session_value: str):
    return hashlib.sha256(session_value.encode()).hexdigest()

def send_otp_email(recipient_email: str, otp_code: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = "Your password reset code"
    msg["From"] = config.SENDER_EMAIL
    msg["To"] = recipient_email
    msg.set_content(
        f"Your OTP is {otp_code}. Do not share this with anyone. "
        "If you did not request a password reset, kindly ignore this email."
    )
    with smtplib.SMTP(config.BREVO_SERVER, config.BREVO_PORT) as smtp:
        smtp.starttls()
        smtp.login(config.BREVO_SMTP_LOGIN, config.BREVO_SMTP_KEY)
        smtp.send_message(msg)

def password_hash_generator(string: str):
    return bcrypt.hashpw(string.encode(), bcrypt.gensalt(rounds=14))

def password_requirement_verify(string: str):
    if len(string) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long",
        )

    if not re.search(r"[A-Z]", string):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one uppercase letter",
        )

    if not re.search(r"[a-z]", string):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one lowercase letter",
        )

    if not re.search(r"[0-9]", string):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one number",
        )

    if not re.search(r"[^A-Za-z0-9]", string):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one special character",
        )

    return string

class LogIn(BaseModel):
    email: str
    password: str

class SignUp(BaseModel):
    username: str
    email: str
    password: str
    birthday: str

class OTPRequest(BaseModel):
    email: str

class OTPVerify(BaseModel):
    email: str
    otp: str

class ResetPassword(BaseModel):
    email: str
    otp: str
    new_password: str


def get_current_user(request: Request):
    raw_token = request.cookies.get(SESSION_KEY)
    if raw_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not logged in")

    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, username, role, expires_at FROM users WHERE session_id = %s",
            (session_token_generator(raw_token),),
        )
        user = cursor.fetchone()

    session_expired = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    if user is None:
        raise session_expired

    if user["expires_at"] is None or user["expires_at"] < datetime.now(timezone.utc).replace(tzinfo=None):
        raise session_expired

    new_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + SESSION_EXPIRY
    with db_connection() as cursor:
        cursor.execute(
            "UPDATE users SET expires_at = %s WHERE id = %s",
            (new_expires_at, user["id"]),
        )

    return user


def require_admin(user=Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


app = FastAPI(title="School Supply Inventory System")


@app.get("/")
def redirect(request: Request):
    try:
        get_current_user(request)
    except HTTPException:
        return RedirectResponse(url="/v1/auth/login", status_code=303)

    return RedirectResponse(url="/dashboard", status_code=303)

# ---------- Auth ----------

@app.get("/v1/auth/login")
def login_page():
    return {"message": "Welcome to the login page"}


@app.post("/v1/auth/login")
def login(credentials: LogIn, response: Response):
    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, password_hash, role FROM users WHERE email = %s",
            (credentials.email,),
        )
        user = cursor.fetchone()

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid username or password",
    )

    if user is None:
        raise invalid_credentials

    if not bcrypt.checkpw(
        credentials.password.encode(), user["password_hash"].encode()
    ):
        raise invalid_credentials

    raw_token = character_generator()
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + SESSION_EXPIRY

    with db_connection() as cursor:
        cursor.execute(
            "UPDATE users SET session_id = %s, expires_at = %s WHERE id = %s",
            (session_token_generator(raw_token), expires_at, user["id"]),
        )

    redirect_response = RedirectResponse(
        url="/dashboard",
        status_code=303,
    )
    redirect_response.set_cookie(
        key=SESSION_KEY,
        value=raw_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=int(SESSION_EXPIRY.total_seconds()),
    )

    return redirect_response


@app.get("/v1/auth/sign up")
def sign_up_page():
    return {"message": "Welcome to the sign up page"}


@app.post("/v1/auth/sign up", response_class=JSONResponse)
def sign_up(credentials: SignUp, response: Response):
    with db_connection() as cursor:
        cursor.execute("SELECT username FROM users WHERE username = %s", (credentials.username,))
        existing_username = cursor.fetchone()

    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Error form",
        )

    with db_connection() as cursor:
        cursor.execute("SELECT email FROM users WHERE email = %s", (credentials.email,))
        existing_email = cursor.fetchone()

    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Error form",
        )

    password_requirement_verify(credentials.password)

    raw_token = character_generator()
    hashed_password = password_hash_generator(credentials.password).decode()
    created_at = datetime.now(timezone.utc).replace(tzinfo=None)
    expires_at = created_at + SESSION_EXPIRY

    with db_connection() as cursor:
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, birthday, session_id, expires_at, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                credentials.username,
                credentials.email,
                hashed_password,
                credentials.birthday,
                session_token_generator(raw_token),
                expires_at,
                created_at,
            ),
        )

    redirect_response = RedirectResponse(
        url="/dashboard",
        status_code=303,
    )

    redirect_response.set_cookie(
        key=SESSION_KEY,
        value=raw_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=int(SESSION_EXPIRY.total_seconds()),
    )


    return redirect_response


# ------------ Redis connection -----------------
@app.get("/v1/auth/otp")
def otp_request_page():
    return {"message": "Enter your email"}


@app.post("/v1/auth/otp")
def send_otp_code(payload: OTPRequest):
    with db_connection() as cursor:
        cursor.execute("SELECT id FROM users WHERE email = %s", (payload.email,))
        user = cursor.fetchone()

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + OTP_EXPIRY

    with db_connection() as cursor:
        cursor.execute(
            "UPDATE users SET session_id = %s, expires_at = %s WHERE id = %s",
            (session_token_generator(otp_code), expires_at, user["id"]),
        )

    redis_client.setex(f"otp:{payload.email}", int(OTP_EXPIRY.total_seconds()), otp_code)
    send_otp_email(payload.email, otp_code)

    return RedirectResponse(
        url="/v1/auth/enter otp code",
        status_code=303
    )

@app.get("/v1/auth/enter otp code")
def otp_verify_page():
    return {"message": "Please enter the OTP code sent to your email"}

@app.post("/v1/auth/enter otp code")
def otp_verify(payload: OTPVerify):
    with db_connection() as cursor:
        cursor.execute(
            "SELECT session_id, expires_at FROM users WHERE email = %s",
            (payload.email,),
        )
        user = cursor.fetchone()

    invalid_otp = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired OTP",
    )

    if user is None or user["session_id"] is None:
        raise invalid_otp

    if user["session_id"] != session_token_generator(payload.otp):
        raise invalid_otp

    if user["expires_at"] is None or user["expires_at"] < datetime.now(timezone.utc).replace(tzinfo=None):
        raise invalid_otp

    redis_client.setex(f"otp_verified:{payload.email}", int(OTP_EXPIRY.total_seconds()), "1")

    return RedirectResponse(
        url="/v1/auth/reset passwd",
        status_code=303,
    )

# ------------ Redis connection -----------------
@app.get("/v1/auth/reset passwd")
def reset_password_page():
    return {"message": "Kindly enter your email"}


@app.post("/v1/auth/reset passwd")
def reset_password(payload: ResetPassword):
    password_requirement_verify(payload.new_password)

    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, session_id, expires_at FROM users WHERE email = %s",
            (payload.email,),
        )
        user = cursor.fetchone()

    invalid_otp = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired OTP",
    )

    if redis_client.get(f"otp_verified:{payload.email}") is None:
        raise invalid_otp

    if user is None or user["session_id"] is None:
        raise invalid_otp

    if user["session_id"] != session_token_generator(payload.otp):
        raise invalid_otp

    if user["expires_at"] is None or user["expires_at"] < datetime.now(timezone.utc).replace(tzinfo=None):
        raise invalid_otp

    new_hash = password_hash_generator(payload.new_password).decode()

    with db_connection() as cursor:
        cursor.execute(
            "UPDATE users SET password_hash = %s, session_id = NULL, expires_at = NULL WHERE id = %s",
            (new_hash, user["id"]),
        )

    redis_client.delete(f"otp:{payload.email}")
    redis_client.delete(f"otp_verified:{payload.email}")

    return RedirectResponse(
        url="/v1/auth/login",
        status_code=303,
    )

@app.post("/v1/auth/logout")
def logout(request: Request, response: Response):
    raw_token = request.cookies.get(SESSION_KEY)
    if raw_token is not None:
        with db_connection() as cursor:
            cursor.execute(
                "UPDATE users SET session_id = NULL, expires_at = NULL WHERE session_id = %s",
                (session_token_generator(raw_token),),
            )
    response.delete_cookie(SESSION_KEY)
    return {"message": "Logged out"}


# ---------- Dashboard ----------

LOW_STOCK_THRESHOLD = 10

@app.get("/dashboard")
def dashboard(user=Depends(get_current_user)):
    item_count_query = "SELECT COUNT(*) AS item_count FROM item;"

    top_category_query = (
        """SELECT c.category, COUNT(*) AS item_count 
        FROM item i JOIN category c ON i.category_id = c.category_id 
        GROUP BY c.category ORDER BY item_count DESC LIMIT 1;"""
    )

    low_stock_query = (
        """SELECT COUNT(*) AS low_stock_count FROM (
            SELECT item_id, SUM(CASE WHEN reason IN ('restock', 'return') THEN quantity 
                                      WHEN reason IN ('sale', 'damaged') THEN -quantity
                                      ELSE 0 END) AS current_stock
            FROM item_stock GROUP BY item_id
        ) AS stock_levels WHERE current_stock < %s;"""
    )

    supplier_count_query = "SELECT COUNT(*) AS supplier_count FROM supplier;"

    recent_activity_query = (
        """SELECT i.item_name, s.reason, s.quantity, s.created_at 
        FROM item_stock s JOIN item i ON s.item_id = i.item_id
        ORDER BY s.created_at DESC LIMIT 5;"""
    )

    with db_connection() as cursor:
        cursor.execute(item_count_query)
        item_count = cursor.fetchone()["item_count"]

        cursor.execute(top_category_query)
        top_category = cursor.fetchone()

        cursor.execute(low_stock_query, (LOW_STOCK_THRESHOLD,))
        low_stock_count = cursor.fetchone()["low_stock_count"]

        cursor.execute(supplier_count_query)
        supplier_count = cursor.fetchone()["supplier_count"]

        cursor.execute(recent_activity_query)
        recent_activity = cursor.fetchall()

    return {
        "message": "Welcome to the dashboard",
        "role": user["role"],
        "item_count": item_count,
        "top_category": top_category,
        "low_stock_count": low_stock_count,
        "supplier_count": supplier_count,
        "recent_activity": recent_activity,
    }


# ---------- Items ----------
# /v1/items/low-stock must stay above /v1/items/{item_id}

class ItemCreate(BaseModel):
    item_name: str
    description: Optional[str] = None
    supplier_id: str
    manufacturer_id: int
    category_id: str


class ItemUpdate(BaseModel):
    item_name: Optional[str] = None
    description: Optional[str] = None
    supplier_id: Optional[str] = None
    manufacturer_id: Optional[int] = None
    category_id: Optional[str] = None


@app.get("/v1/items/low-stock")
def list_low_stock_items(user=Depends(get_current_user)):
    query = (
        """SELECT i.item_id, i.item_name, s.current_stock
        FROM item i
        JOIN (
            SELECT item_id, SUM(CASE WHEN reason IN ('restock', 'return') THEN quantity
                                      WHEN reason IN ('sale', 'damaged') THEN -quantity
                                      ELSE 0 END) AS current_stock
            FROM item_stock GROUP BY item_id
        ) s ON s.item_id = i.item_id
        WHERE s.current_stock < %s
        ORDER BY s.current_stock ASC;"""
    )
    with db_connection() as cursor:
        cursor.execute(query, (LOW_STOCK_THRESHOLD,))
        return cursor.fetchall()


@app.get("/v1/items")
def list_items(limit: int = 100, offset: int = 0, user=Depends(get_current_user)):
    limit = min(limit, 200)
    query = (
        """SELECT i.item_id, i.item_name, i.description,
                  i.supplier_id, s.supplier_name,
                  i.manufacturer_id, m.manufacturer,
                  i.category_id, c.category
        FROM item i
        JOIN supplier s ON i.supplier_id = s.supplier_id
        JOIN manufacturer m ON i.manufacturer_id = m.manufacturer_id
        JOIN category c ON i.category_id = c.category_id
        ORDER BY i.item_id
        LIMIT %s OFFSET %s;"""
    )
    with db_connection() as cursor:
        cursor.execute(query, (limit, offset))
        return cursor.fetchall()


@app.post("/v1/items")
def create_item(payload: ItemCreate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (payload.supplier_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown supplier_id")

        cursor.execute("SELECT manufacturer_id FROM manufacturer WHERE manufacturer_id = %s", (payload.manufacturer_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown manufacturer_id")

        cursor.execute("SELECT category_id FROM category WHERE category_id = %s", (payload.category_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown category_id")

        cursor.execute(
            "INSERT INTO item (item_name, description, supplier_id, manufacturer_id, category_id) "
            "VALUES (%s, %s, %s, %s, %s)",
            (payload.item_name, payload.description, payload.supplier_id, payload.manufacturer_id, payload.category_id),
        )
        new_item_id = cursor.lastrowid

    return {"message": "Item created", "item_id": new_item_id}


@app.get("/v1/items/{item_id}")
def get_item(item_id: int, user=Depends(get_current_user)):
    query = (
        """SELECT i.item_id, i.item_name, i.description,
                  i.supplier_id, s.supplier_name,
                  i.manufacturer_id, m.manufacturer,
                  i.category_id, c.category
        FROM item i
        JOIN supplier s ON i.supplier_id = s.supplier_id
        JOIN manufacturer m ON i.manufacturer_id = m.manufacturer_id
        JOIN category c ON i.category_id = c.category_id
        WHERE i.item_id = %s;"""
    )
    with db_connection() as cursor:
        cursor.execute(query, (item_id,))
        item = cursor.fetchone()

    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    return item


@app.put("/v1/items/{item_id}")
def replace_item(item_id: int, payload: ItemCreate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (item_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

        cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (payload.supplier_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown supplier_id")

        cursor.execute("SELECT manufacturer_id FROM manufacturer WHERE manufacturer_id = %s", (payload.manufacturer_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown manufacturer_id")

        cursor.execute("SELECT category_id FROM category WHERE category_id = %s", (payload.category_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown category_id")

        cursor.execute(
            "UPDATE item SET item_name = %s, description = %s, supplier_id = %s, "
            "manufacturer_id = %s, category_id = %s WHERE item_id = %s",
            (payload.item_name, payload.description, payload.supplier_id,
             payload.manufacturer_id, payload.category_id, item_id),
        )

    return {"message": "Item replaced", "item_id": f"{item_id}"}


@app.patch("/v1/items/{item_id}")
def update_item(item_id: int, payload: ItemUpdate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (item_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    updates = {}
    if payload.item_name is not None:
        updates["item_name"] = payload.item_name
    if payload.description is not None:
        updates["description"] = payload.description
    if payload.supplier_id is not None:
        updates["supplier_id"] = payload.supplier_id
    if payload.manufacturer_id is not None:
        updates["manufacturer_id"] = payload.manufacturer_id
    if payload.category_id is not None:
        updates["category_id"] = payload.category_id

    if not updates:
        return {"message": "Nothing to update"}

    with db_connection() as cursor:
        if "supplier_id" in updates:
            cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (updates["supplier_id"],))
            if cursor.fetchone() is None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown supplier_id")

        if "manufacturer_id" in updates:
            cursor.execute("SELECT manufacturer_id FROM manufacturer WHERE manufacturer_id = %s", (updates["manufacturer_id"],))
            if cursor.fetchone() is None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown manufacturer_id")

        if "category_id" in updates:
            cursor.execute("SELECT category_id FROM category WHERE category_id = %s", (updates["category_id"],))
            if cursor.fetchone() is None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown category_id")

        set_clause = ", ".join(f"{field} = %s" for field in updates)
        cursor.execute(
            f"UPDATE item SET {set_clause} WHERE item_id = %s",
            (*updates.values(), item_id),
        )

    return {"message": "Item updated", 
            "item_id": f"{item_id}"}


@app.delete("/v1/items/{item_id}")
def delete_item(item_id: int, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (item_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

        cursor.execute("SELECT id FROM item_stock WHERE item_id = %s LIMIT 1", (item_id,))
        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete an item with existing stock history",
            )

        cursor.execute("DELETE FROM item WHERE item_id = %s", (item_id,))

    return {"message": "Item deleted", "item_id": f"{item_id}"}


# ---------- Categories ----------

class CategoryUpdate(BaseModel):
    category: str


@app.put("/v1/categories/{category_id}")
def replace_category(category_id: str, payload: CategoryUpdate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT category_id FROM category WHERE category_id = %s", (category_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

        cursor.execute(
            "UPDATE category SET category = %s WHERE category_id = %s",
            (payload.category, category_id),
        )

    return {"message": "Category replaced",
            "category_id": f"{category_id}",
            "updated_category_name": f"{payload.category}"}


@app.patch("/v1/categories/{category_id}")
def update_category(category_id: str, payload: CategoryUpdate, user=Depends(require_admin)):
    return replace_category(category_id, payload, user)


# ---------- Suppliers ----------

class SupplierCreate(BaseModel):
    supplier_id: str
    supplier_name: str


class SupplierUpdate(BaseModel):
    supplier_name: str


@app.get("/v1/suppliers")
def list_suppliers(limit: int = 100, offset: int = 0, user=Depends(get_current_user)):
    limit = min(limit, 200)
    with db_connection() as cursor:
        cursor.execute(
            "SELECT supplier_id, supplier_name FROM supplier ORDER BY supplier_id LIMIT %s OFFSET %s;",
            (limit, offset),
        )
        return cursor.fetchall()


@app.post("/v1/suppliers")
def create_supplier(payload: SupplierCreate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (payload.supplier_id,))
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="supplier_id already exists")

        cursor.execute(
            "INSERT INTO supplier (supplier_id, supplier_name) VALUES (%s, %s)",
            (payload.supplier_id, payload.supplier_name),
        )

    return {"message": "Supplier created",
            "supplier_id": f"{payload.supplier_id}",
            "supplier_name": f"{payload.supplier_name}"}


@app.put("/v1/suppliers/{supplier_id}")
def replace_supplier(supplier_id: str, payload: SupplierUpdate, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (supplier_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")

        cursor.execute(
            "UPDATE supplier SET supplier_name = %s WHERE supplier_id = %s",
            (payload.supplier_name, supplier_id),
        )

    return {"message": "Supplier replaced",
            "supplier_name": f"{payload.supplier_name}"}


@app.patch("/v1/suppliers/{supplier_id}")
def update_supplier(supplier_id: str, payload: SupplierUpdate, user=Depends(require_admin)):
    return replace_supplier(supplier_id, payload, user)


@app.delete("/v1/suppliers/{supplier_id}")
def delete_supplier(supplier_id: str, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute("SELECT supplier_id FROM supplier WHERE supplier_id = %s", (supplier_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")

        cursor.execute("SELECT item_id FROM item WHERE supplier_id = %s LIMIT 1", (supplier_id,))
        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete a supplier with existing items",
            )

        cursor.execute("DELETE FROM supplier WHERE supplier_id = %s", (supplier_id,))

    return {"message": "Supplier deleted",
            "supplier_id": f"{supplier_id}"}


# ---------- Stock in / stock out ----------

VALID_STOCK_REASONS = {"restock", "sale", "damaged", "return", "adjustment"}


class StockMovementCreate(BaseModel):
    item_id: int
    price: float
    quantity: int
    reason: str


@app.get("/v1/stock-movements")
def list_stock_movements(
    item_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
    user=Depends(get_current_user),
):
    limit = min(limit, 200)
    query = "SELECT id, item_id, price, quantity, reason, created_at FROM item_stock"
    params = []
    if item_id is not None:
        query += " WHERE item_id = %s"
        params.append(item_id)
    query += " ORDER BY created_at DESC LIMIT %s OFFSET %s;"
    params.extend([limit, offset])

    with db_connection() as cursor:
        cursor.execute(query, tuple(params))
        return cursor.fetchall()


@app.post("/v1/stock-movements")
def create_stock_movement(payload: StockMovementCreate, user=Depends(get_current_user)):
    if payload.reason not in VALID_STOCK_REASONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"reason must be one of {sorted(VALID_STOCK_REASONS)}",
        )

    if payload.quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="quantity must be positive")

    with db_connection() as cursor:
        cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (payload.item_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown item_id")

        cursor.execute(
            "INSERT INTO item_stock (item_id, price, quantity, reason) VALUES (%s, %s, %s, %s)",
            (payload.item_id, payload.price, payload.quantity, payload.reason),
        )
        movement_id = cursor.lastrowid

    return {"message": "Stock movement recorded", "id": movement_id}


# ---------- Sales ----------

class SaleCreate(BaseModel):
    item_id: int
    price: float
    quantity: int


@app.get("/v1/sales")
def list_sales(limit: int = 100, offset: int = 0, user=Depends(get_current_user)):
    limit = min(limit, 200)
    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, item_id, price, quantity, created_at FROM item_stock "
            "WHERE reason = 'sale' ORDER BY created_at DESC LIMIT %s OFFSET %s;",
            (limit, offset),
        )
        return cursor.fetchall()


@app.post("/v1/sales")
def create_sale(payload: SaleCreate, user=Depends(get_current_user)):
    if payload.quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="quantity must be positive")

    with db_connection() as cursor:
        cursor.execute("SELECT item_id FROM item WHERE item_id = %s", (payload.item_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown item_id")

        cursor.execute(
            """SELECT SUM(CASE WHEN reason IN ('restock', 'return') THEN quantity
                                WHEN reason IN ('sale', 'damaged') THEN -quantity
                                ELSE 0 END) AS current_stock
            FROM item_stock WHERE item_id = %s;""",
            (payload.item_id,),
        )
        current_stock = cursor.fetchone()["current_stock"] or 0

        if current_stock < payload.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock: only {current_stock} available",
            )

        cursor.execute(
            "INSERT INTO item_stock (item_id, price, quantity, reason) VALUES (%s, %s, %s, 'sale')",
            (payload.item_id, payload.price, payload.quantity),
        )
        sale_id = cursor.lastrowid

    return {"message": "Sale recorded", "id": sale_id}


@app.patch("/v1/sales/{sale_id}/void")
def void_sale(sale_id: int, user=Depends(require_admin)):
    with db_connection() as cursor:
        cursor.execute(
            "SELECT item_id, quantity, price FROM item_stock WHERE id = %s AND reason = 'sale'",
            (sale_id,),
        )
        sale = cursor.fetchone()

        if sale is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")

        # note: item_stock has no "voided" marker, so calling this twice on the same
        # sale_id will restock it twice. A dedicated column is needed to make this
        # idempotent -- flagging rather than guessing; ask before I add one.
        cursor.execute(
            "INSERT INTO item_stock (item_id, price, quantity, reason) VALUES (%s, %s, %s, 'adjustment')",
            (sale["item_id"], sale["price"], sale["quantity"]),
        )

    return {"message": "Sale voided: stock restored"}


# ---------- Reports ----------

@app.get("/v1/reports/inventory")
def inventory_report(user=Depends(get_current_user)):
    query = (
        """SELECT i.item_id, i.item_name, c.category,
                  COALESCE(s.current_stock, 0) AS current_stock
        FROM item i
        JOIN category c ON i.category_id = c.category_id
        LEFT JOIN (
            SELECT item_id, SUM(CASE WHEN reason IN ('restock', 'return') THEN quantity
                                      WHEN reason IN ('sale', 'damaged') THEN -quantity
                                      ELSE 0 END) AS current_stock
            FROM item_stock GROUP BY item_id
        ) s ON s.item_id = i.item_id
        ORDER BY i.item_name;"""
    )
    with db_connection() as cursor:
        cursor.execute(query)
        items = cursor.fetchall()

    total_units = sum(row["current_stock"] for row in items)
    return {"items": items, "total_units_in_stock": total_units}


@app.get("/v1/reports/sales")
def sales_report(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user=Depends(get_current_user),
):
    # note: this counts every 'sale' row, including ones later reversed via
    # /v1/sales/{id}/void (see that endpoint's note -- no voided marker exists yet).
    query = "SELECT quantity, price FROM item_stock WHERE reason = 'sale'"
    params = []
    if start_date is not None:
        query += " AND created_at >= %s"
        params.append(start_date)
    if end_date is not None:
        query += " AND created_at <= %s"
        params.append(end_date)

    with db_connection() as cursor:
        cursor.execute(query, tuple(params))
        sales = cursor.fetchall()

    total_quantity = sum(row["quantity"] for row in sales)
    total_revenue = sum(float(row["price"]) * row["quantity"] for row in sales)

    return {
        "total_sales": len(sales),
        "total_quantity_sold": total_quantity,
        "total_revenue": round(total_revenue, 2),
    }


# ---------- Users (staff accounts and my profile) ----------
# /v1/users/me routes must stay above /v1/users/{user_id}

ALLOWED_ROLES = {"employee", "admin"}


class ProfileUpdate(BaseModel):
    birthday: Optional[str] = None
    email: Optional[str] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    birthday: str
    role: str = "employee"


class UserReplace(BaseModel):
    username: str
    email: str
    birthday: str
    role: str


class RoleChange(BaseModel):
    role: str


@app.get("/v1/users/me")
def get_my_profile(user=Depends(get_current_user)):
    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, username, email, role, birthday, created_at FROM users WHERE id = %s",
            (user["id"],),
        )
        return cursor.fetchone()


@app.patch("/v1/users/me")
def update_my_profile(payload: ProfileUpdate, user=Depends(get_current_user)):
    if payload.birthday is None and payload.email is None:
        return {"message": "Nothing to update"}

    if payload.birthday is not None:
        with db_connection() as cursor:
            cursor.execute(
                "UPDATE users SET birthday = %s WHERE id = %s",
                (payload.birthday, user["id"]),
            )

    if payload.email is not None:
        with db_connection() as cursor:
            cursor.execute("SELECT id FROM users WHERE email = %s AND id != %s", (payload.email, user["id"]))
            if cursor.fetchone() is not None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already taken")

        with db_connection() as cursor:
            cursor.execute(
                "UPDATE users SET email = %s WHERE id = %s",
                (payload.email, user["id"]),
            )

    return {"message": "Profile updated"}


@app.patch("/v1/users/me/password")
def change_my_password(payload: PasswordChange, user=Depends(get_current_user)):
    with db_connection() as cursor:
        cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user["id"],))
        current = cursor.fetchone()

    if not bcrypt.checkpw(payload.current_password.encode(), current["password_hash"].encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect")

    password_requirement_verify(payload.new_password)
    new_hash = password_hash_generator(payload.new_password).decode()

    with db_connection() as cursor:
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, user["id"]))

    return {"message": "Password changed"}


@app.get("/v1/users")
def list_users(limit: int = 100, offset: int = 0, user=Depends(require_admin)):
    limit = min(limit, 200)
    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, username, email, role, birthday, created_at FROM users ORDER BY id LIMIT %s OFFSET %s;",
            (limit, offset),
        )
        return cursor.fetchall()


@app.post("/v1/users")
def create_user(payload: UserCreate, user=Depends(require_admin)):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"role must be one of {sorted(ALLOWED_ROLES)}",
        )

    password_requirement_verify(payload.password)

    with db_connection() as cursor:
        cursor.execute("SELECT username FROM users WHERE username = %s", (payload.username,))
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

        cursor.execute("SELECT email FROM users WHERE email = %s", (payload.email,))
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already taken")

        cursor.execute(
            "INSERT INTO users (username, email, password_hash, role, birthday) VALUES (%s, %s, %s, %s, %s)",
            (
                payload.username,
                payload.email,
                password_hash_generator(payload.password).decode(),
                payload.role,
                payload.birthday,
            ),
        )
        new_id = cursor.lastrowid

    return {"message": "User created", "id": new_id}


@app.put("/v1/users/{user_id}")
def replace_user(user_id: int, payload: UserReplace, user=Depends(require_admin)):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"role must be one of {sorted(ALLOWED_ROLES)}",
        )

    with db_connection() as cursor:
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        cursor.execute("SELECT id FROM users WHERE username = %s AND id != %s", (payload.username, user_id))
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

        cursor.execute("SELECT id FROM users WHERE email = %s AND id != %s", (payload.email, user_id))
        if cursor.fetchone() is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already taken")

        cursor.execute(
            "UPDATE users SET username = %s, email = %s, birthday = %s, role = %s WHERE id = %s",
            (payload.username, payload.email, payload.birthday, payload.role, user_id),
        )

    return {"message": "User replaced"}


@app.patch("/v1/users/{user_id}/role")
def change_user_role(user_id: int, payload: RoleChange, user=Depends(require_admin)):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"role must be one of {sorted(ALLOWED_ROLES)}",
        )

    if user_id == user["id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change your own role")

    with db_connection() as cursor:
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        cursor.execute("UPDATE users SET role = %s WHERE id = %s", (payload.role, user_id))

    return {"message": "Role updated"}


# @app.patch("/v1/users/{user_id}/status")
# def change_user_status(user_id: int):
#     # NOT IMPLEMENTED: `users` has no active/disabled column in schema.sql, so there
#     # is nothing to flip. Needs a schema change (e.g. is_active BOOLEAN NOT NULL
#     # DEFAULT TRUE) -- ask before I run that ALTER rather than guessing at one.
#     raise HTTPException(
#         status_code=status.HTTP_501_NOT_IMPLEMENTED,
#         detail="User status requires a schema change (no status column exists yet)",
#     )


@app.delete("/v1/users/{user_id}")
def delete_user(user_id: int, user=Depends(require_admin)):
    if user_id == user["id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own account")

    with db_connection() as cursor:
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))

    return {"message": "User deleted"}


# ---------- Activity log ----------

# @app.get("/v1/audit-logs")
# def list_audit_logs():
#     pass
