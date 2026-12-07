# Third party libraries
from fastapi import FastAPI, HTTPException, Response, status, Request
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel
import bcrypt

# Modules
from database_connection import get_connection

# standard libraries
from contextlib import contextmanager
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
import time
import re

SESSION_KEY, SESSION_EXPIRY = "session_id", timedelta(minutes=300)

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
    username: str
    password: str

class SignUp(BaseModel):
    username: str
    password: str
    role: str
    birthday: str
    session_id: str
    created_at: str


app = FastAPI(title="School Supply Inventory System")


@app.get("/")
def redirect(request: Request):
    return RedirectResponse(
        url="/v1/auth/login",
        status_code=303
    )

# ---------- Auth ----------

@app.get("/v1/auth/login")
def login_page():
    return {"message": "Welcome to the login page"}


@app.post("/v1/auth/login")
def login(credentials: LogIn, response: Response):
    with db_connection() as cursor:
        cursor.execute(
            "SELECT id, password_hash, role FROM users WHERE username = %s",
            (credentials.username,),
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

    raw_token = session_token_generator(character_generator())
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + SESSION_EXPIRY

    with db_connection() as cursor:
        cursor.execute(
            "UPDATE users SET session_id = %s, expires_at = %s WHERE id = %s",
            (session_token_generator(raw_token), expires_at, user["id"]),
        )

    response.set_cookie(
        key=SESSION_KEY,
        value=raw_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=int(SESSION_EXPIRY.total_seconds()),
    )
    return {"message": "Logged in", "role": user["role"]}


@app.get("/v1/auth/sign up")
def sign_up_page():
    return {"message": "Welcome to the sign up page"}


@app.post("/v1/auth/sign up", response_class=JSONResponse)
def sign_up(credentials: SignUp, request: Request, response: Response):
    with db_connection() as cursor:
        error_message = {"error": f"400 Bad Request, Problem: Did not meet the password requirement or existing username has ben there."}
        raw_token = session_token_generator(character_generator())
        creation_date = datetime.now().strftime("%Y-%m-%d")
        cursor.execute("SELECT username FROM users WHERE username = %s", (credentials.username, ))
        existing_username = cursor.fetchrow()
        if password_requirement_verify(credentials.password) or existing_username:
            hashed_password = password_hash_generator(credentials.password)
            cursor.execute("INSERT INTO users (username, password_hash, birthday, session_id, created_at) VALUES",
                        (
                            credentials.username,
                            hashed_password,
                            creation_date,
                            raw_token,
                            credentials.created_at
                        )
                        )

            response.set_cookie(
                key=SESSION_KEY,
                value=raw_token,
                httponly=True,
                secure=True,
                samesite="lax",
                max_age=int(SESSION_EXPIRY.total_seconds()),
            )

            return RedirectResponse(
                url="?",
                status_code=303
            )

        return error_message

        



@app.get("/v1/auth/reset passwd")
def reset_password_page():
    pass


@app.post("/v1/auth/reset passwd")
def reset_password():
    pass


@app.post("/v1/auth/otp")
def send_otp_code():
    pass


@app.post("/v1/auth/logout")
def logout():
    pass


# ---------- Dashboard ----------

@app.get("/dashboard")
def dashboard():
    return {"message": "Welcome to the dashboard"}


# ---------- Items ----------
# /v1/items/low-stock must stay above /v1/items/{item_id}

@app.get("/v1/items/low-stock")
def list_low_stock_items():
    pass


@app.get("/v1/items")
def list_items():
    pass


@app.post("/v1/items")
def create_item():
    pass


@app.get("/v1/items/{item_id}")
def get_item(item_id: int):
    pass


@app.put("/v1/items/{item_id}")
def replace_item(item_id: int):
    pass


@app.patch("/v1/items/{item_id}")
def update_item(item_id: int):
    pass


@app.delete("/v1/items/{item_id}")
def delete_item(item_id: int):
    pass


# ---------- Categories ----------

@app.put("/v1/categories/{category_id}")
def replace_category(category_id: int):
    pass


@app.patch("/v1/categories/{category_id}")
def update_category(category_id: int):
    pass


# ---------- Suppliers ----------

@app.get("/v1/suppliers")
def list_suppliers():
    pass


@app.post("/v1/suppliers")
def create_supplier():
    pass


@app.put("/v1/suppliers/{supplier_id}")
def replace_supplier(supplier_id: int):
    pass


@app.patch("/v1/suppliers/{supplier_id}")
def update_supplier(supplier_id: int):
    pass


@app.delete("/v1/suppliers/{supplier_id}")
def delete_supplier(supplier_id: int):
    pass


# ---------- Stock in / stock out ----------

@app.get("/v1/stock-movements")
def list_stock_movements():
    pass


@app.post("/v1/stock-movements")
def create_stock_movement():
    pass


# ---------- Sales ----------

@app.get("/v1/sales")
def list_sales():
    pass


@app.post("/v1/sales")
def create_sale():
    pass


@app.patch("/v1/sales/{sale_id}/void")
def void_sale(sale_id: int):
    pass


# ---------- Reports ----------

@app.get("/v1/reports/inventory")
def inventory_report():
    pass


@app.get("/v1/reports/sales")
def sales_report():
    pass


# ---------- Users (staff accounts and my profile) ----------
# /v1/users/me routes must stay above /v1/users/{user_id}

@app.get("/v1/users/me")
def get_my_profile():
    pass


@app.patch("/v1/users/me")
def update_my_profile():
    pass


@app.patch("/v1/users/me/password")
def change_my_password():
    pass


@app.get("/v1/users")
def list_users():
    pass


@app.post("/v1/users")
def create_user():
    pass


@app.put("/v1/users/{user_id}")
def replace_user(user_id: int):
    pass


@app.patch("/v1/users/{user_id}/role")
def change_user_role(user_id: int):
    pass


@app.patch("/v1/users/{user_id}/status")
def change_user_status(user_id: int):
    pass


@app.delete("/v1/users/{user_id}")
def delete_user(user_id: int):
    pass


# ---------- Activity log ----------

@app.get("/v1/audit-logs")
def list_audit_logs():
    pass
