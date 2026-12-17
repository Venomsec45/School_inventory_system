# School Inventory System

A FastAPI backend for managing school inventory: items, categories, suppliers, stock movements, sales, and user accounts, backed by MySQL (data) and Redis (OTP/session state).

## Stack

- **FastAPI** — HTTP API
- **MySQL** — persistent storage (`schema.sql`)
- **Redis** — OTP codes, verification state
- **Brevo (SMTP)** — password-reset email delivery

## Setup

### 1. Environment variables

```bash
cp .env.example .env
```

Fill in `.env` with real values:

| Variable | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | MySQL connection |
| `REDIS_HOST`, `REDIS_PORT` | Redis connection |
| `BREVO_SERVER`, `BREVO_PORT`, `BREVO_SMTP_LOGIN`, `BREVO_SMTP_KEY`, `SENDER_EMAIL` | OTP email delivery via Brevo SMTP |

Never commit the real `.env` — only `.env.example`.

### 2. Run with Docker

```bash
docker compose up --build
```

This starts the backend, MySQL (seeded from `schema.sql` on first boot), and Redis. Optional nginx config (`nginx/nginx.conf`) is included as a sample reverse-proxy/load-balancer template — off by default.

### 3. Run locally (without Docker)

```bash
pip install -r requirements.txt
uvicorn backend_code:app --reload
```

Requires a reachable MySQL and Redis instance matching your `.env`.

## API Overview

| Area | Endpoints |
|---|---|
| Auth | `POST /v1/auth/login`, `POST /v1/auth/sign up`, `POST /v1/auth/logout` |
| Password reset (OTP flow) | `POST /v1/auth/otp` → `POST /v1/auth/enter otp code` → `POST /v1/auth/reset passwd` |
| Items | `GET/POST /v1/items`, `GET/PUT/PATCH/DELETE /v1/items/{item_id}`, `GET /v1/items/low-stock` |
| Categories | `PUT/PATCH /v1/categories/{category_id}` |
| Suppliers | `GET/POST /v1/suppliers`, `PUT/PATCH/DELETE /v1/suppliers/{supplier_id}` |
| Stock movements | `GET/POST /v1/stock-movements` |
| Sales | `GET/POST /v1/sales`, `PATCH /v1/sales/{sale_id}/void` |
| Reports | `GET /v1/reports/inventory`, `GET /v1/reports/sales` |
| Users | `GET/PATCH /v1/users/me`, `PATCH /v1/users/me/password`, `GET/POST /v1/users`, `PUT /v1/users/{user_id}`, `PATCH /v1/users/{user_id}/role`, `DELETE /v1/users/{user_id}` |
| Dashboard | `GET /dashboard` |

### Password reset flow

The reset flow requires all three steps in order:
1. `POST /v1/auth/otp` — sends an OTP code to the user's email.
2. `POST /v1/auth/enter otp code` — verifies the OTP and marks it as verified (short-lived Redis flag).
3. `POST /v1/auth/reset passwd` — only succeeds if step 2's verified flag is present; sets the new password and clears the OTP/flag.

## Testing

```bash
pytest -q
```

## Load testing

```bash
locust -f locustfile.py
```
