# Mini Wallet API

A production-style **Mini Wallet REST API** built with **Django REST Framework** and **SimpleJWT**. Supports user registration, JWT authentication, wallet balance, deposits, withdrawals, and full transaction history — all with atomic database operations and IDOR protection.

---

## Features

| Feature | Details |
|---|---|
| User Registration | Unique username & email, hashed password, auto wallet creation |
| JWT Authentication | Login → access + refresh tokens, token refresh endpoint |
| Wallet Balance | View personal wallet balance |
| Deposit | Add money atomically with transaction record |
| Withdraw | Deduct money with insufficient-balance protection |
| Transaction History | Paginated list, newest first |
| Transaction Detail | IDOR-safe: only owner can access their transactions |
| Django Admin | Manage users, wallets, transactions |
| Automated Tests | 30+ test cases across 12 categories |

---

## Technologies

- Python 3.10+
- Django 4.2
- Django REST Framework 3.15
- `djangorestframework-simplejwt` 5.3
- SQLite (default; swap for PostgreSQL in production)
- Django ORM with `DecimalField` for money safety

---

## Project Structure

```
wallet_project/
│
├── manage.py
├── requirements.txt
├── db.sqlite3                          ← auto-created after migrate
├── Mini_Wallet_API.postman_collection.json
│
├── wallet_project/
│   ├── __init__.py
│   ├── settings.py                     ← DRF + SimpleJWT config
│   ├── urls.py                         ← root URL config
│   ├── asgi.py
│   └── wsgi.py
│
└── wallet/
    ├── migrations/
    │   └── __init__.py
    ├── __init__.py
    ├── admin.py                        ← Wallet + Transaction admin
    ├── apps.py                         ← signal loader
    ├── models.py                       ← Wallet + Transaction models
    ├── serializers.py                  ← all serializers
    ├── signals.py                      ← auto-create wallet on user register
    ├── views.py                        ← all API views
    ├── urls.py                         ← wallet URL patterns
    └── tests.py                        ← 30+ tests
```

---

## Installation & Setup

### 1. Clone or Download

```bash
cd path/to/wallet_project
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

### 3. Activate the Virtual Environment

**Windows:**
```bash
venv\Scripts\activate
```

**macOS / Linux:**
```bash
source venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Apply Migrations

```bash
python manage.py migrate
```

### 6. Create a Superuser (for Django Admin)

```bash
python manage.py createsuperuser
```

### 7. Start the Development Server

```bash
python manage.py runserver
```

Server runs at: **http://127.0.0.1:8000/**

Admin panel: **http://127.0.0.1:8000/admin/**

---

## API Endpoints

| Method | URL | Auth Required | Description |
|--------|-----|:---:|-------------|
| POST | `/api/register/` | ❌ | Register a new user |
| POST | `/api/login/` | ❌ | Login — returns JWT tokens |
| POST | `/api/token/refresh/` | ❌ | Refresh access token |
| GET | `/api/wallet/` | ✅ | Get wallet balance |
| POST | `/api/wallet/deposit/` | ✅ | Deposit money |
| POST | `/api/wallet/withdraw/` | ✅ | Withdraw money |
| GET | `/api/wallet/transactions/` | ✅ | List transactions (paginated) |
| GET | `/api/wallet/transactions/<id>/` | ✅ | Get transaction detail |

---

## Authentication

All protected endpoints require a JWT Bearer token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

---

## Example Requests & Responses

### Register

```bash
curl -X POST http://127.0.0.1:8000/api/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "email": "test@example.com", "password": "Test@123"}'
```

Response `201`:
```json
{
    "message": "User registered successfully",
    "user": {
        "id": 1,
        "username": "testuser",
        "email": "test@example.com"
    }
}
```

---

### Login

```bash
curl -X POST http://127.0.0.1:8000/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "password": "Test@123"}'
```

Response `200`:
```json
{
    "refresh": "<refresh_token>",
    "access": "<access_token>"
}
```

---

### Deposit

```bash
curl -X POST http://127.0.0.1:8000/api/wallet/deposit/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <access_token>" \
  -d '{"amount": "1000.00", "description": "Cash deposit"}'
```

Response `201`:
```json
{
    "message": "Money deposited successfully",
    "transaction": {
        "id": 1,
        "type": "DEPOSIT",
        "amount": "1000.00",
        "balance_after_transaction": "1000.00",
        "description": "Cash deposit"
    },
    "current_balance": "1000.00"
}
```

---

### Withdraw

```bash
curl -X POST http://127.0.0.1:8000/api/wallet/withdraw/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <access_token>" \
  -d '{"amount": "300.00", "description": "ATM withdrawal"}'
```

Response `200`:
```json
{
    "message": "Money withdrawn successfully",
    "transaction": {
        "id": 2,
        "type": "WITHDRAW",
        "amount": "300.00",
        "balance_after_transaction": "700.00",
        "description": "ATM withdrawal"
    },
    "current_balance": "700.00"
}
```

Insufficient balance → `400`:
```json
{
    "error": "Insufficient wallet balance"
}
```

---

### Wallet Balance

```bash
curl http://127.0.0.1:8000/api/wallet/ \
  -H "Authorization: Bearer <access_token>"
```

Response `200`:
```json
{
    "user": "testuser",
    "balance": "700.00"
}
```

---

### Transaction History

```bash
curl "http://127.0.0.1:8000/api/wallet/transactions/?page=1" \
  -H "Authorization: Bearer <access_token>"
```

Response `200`:
```json
{
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
        {
            "id": 2,
            "type": "WITHDRAW",
            "amount": "300.00",
            "balance_after_transaction": "700.00",
            "description": "ATM withdrawal",
            "created_at": "2026-08-12T10:00:00Z"
        },
        {
            "id": 1,
            "type": "DEPOSIT",
            "amount": "1000.00",
            "balance_after_transaction": "1000.00",
            "description": "Cash deposit",
            "created_at": "2026-08-12T09:00:00Z"
        }
    ]
}
```

---

### Transaction Detail

```bash
curl http://127.0.0.1:8000/api/wallet/transactions/1/ \
  -H "Authorization: Bearer <access_token>"
```

Response `200`:
```json
{
    "id": 1,
    "type": "DEPOSIT",
    "amount": "1000.00",
    "balance_after_transaction": "1000.00",
    "description": "Cash deposit",
    "created_at": "2026-08-12T09:00:00Z"
}
```

---

## Running Automated Tests

```bash
python manage.py test wallet
```

Expected output:
```
Found 30 test(s).
..............................................
----------------------------------------------------------------------
Ran 30 tests in 2.xxx s

OK
```

---

## Postman

Import `Mini_Wallet_API.postman_collection.json` into Postman:

1. Open Postman → **Import** → select the JSON file
2. Run **Login** first — the test script auto-saves the access token as a collection variable `{{access_token}}`
3. All other requests use `{{access_token}}` automatically

---

## Security Notes

- Passwords are hashed by Django's `create_user()` (PBKDF2-SHA256)
- JWT tokens expire after **1 hour** (configurable in `settings.py`)
- Wallet operations use `select_for_update()` inside `atomic()` to prevent race conditions
- Transaction detail endpoint prevents IDOR by scoping queries to `request.user`'s wallet
- `request.user` is always the source of truth — no user-supplied `user_id` or `wallet_id` is trusted

---

## License

MIT
