# Finance Dashboard API

A production-grade **FastAPI + PostgreSQL** backend for role-based personal and team finance tracking.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         HTTP Client                             │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                    ┌──────────▼──────────┐
                    │   FastAPI (ASGI)     │
                    │  Rate Limit MW       │
                    │  CORS Middleware     │
                    └──────────┬──────────┘
                               │
              ┌────────────────┴───────────────┐
              │             Routers             │
              │  /auth  /users  /records        │
              │  /categories  /dashboard        │
              └────────────────┬───────────────┘
                               │
              ┌────────────────┴───────────────┐
              │             Services            │
              │  AuthService  UserService       │
              │  RecordService CategoryService  │
              │  DashboardService               │
              └────────────────┬───────────────┘
                               │
              ┌────────────────┴───────────────┐
              │           Repositories          │
              │  UserRepo  RecordRepo           │
              │  CategoryRepo                   │
              └────────────────┬───────────────┘
                               │
              ┌────────────────▼───────────────┐
              │     SQLAlchemy ORM (sync)       │
              └────────────────┬───────────────┘
                               │
              ┌────────────────▼───────────────┐
              │         PostgreSQL 15+          │
              │  roles | users | categories     │
              │  financial_records | blocklist  │
              └────────────────────────────────┘
```

---

## Prerequisites

- **Python 3.11+**
- **PostgreSQL 15+**
- pip / virtualenv

---

## Local Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd finance-dashboard
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your values:

```env
DATABASE_URL=postgresql://youruser:yourpassword@localhost:5432/finance_db
SECRET_KEY=your-very-strong-secret-key-at-least-32-chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
RATE_LIMIT_ENABLED=true
```

### 5. Create the PostgreSQL database

```bash
psql -U postgres -c "CREATE DATABASE finance_db;"
```

### 6. Run database migrations

```bash
alembic upgrade head
```

### 7. Start the application

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health check**: http://localhost:8000/health

> **Note**: On first startup, seed data is automatically inserted (roles and categories).

---

## Running Tests

Tests use an in-memory SQLite database — no PostgreSQL required.

```bash
pytest tests/ -v
```

With coverage:

```bash
pip install pytest-cov
pytest tests/ -v --cov=app --cov-report=term-missing
```

---

## API Reference

### Authentication

| Method | Path | Auth | Role | Description |
|--------|------|------|------|-------------|
| POST | `/auth/register` | No | — | Register new user |
| POST | `/auth/login` | No | — | Login, get tokens |
| POST | `/auth/refresh` | No | — | Refresh access token |
| POST | `/auth/logout` | No | — | Invalidate refresh token |

### Users

| Method | Path | Auth | Role | Description |
|--------|------|------|------|-------------|
| GET | `/users/me` | Yes | Any | Get current user profile |
| GET | `/users/` | Yes | admin | List users (paginated) |
| POST | `/users/` | Yes | admin | Create user with any role |
| GET | `/users/{id}` | Yes | admin | Get user by ID |
| PATCH | `/users/{id}/role` | Yes | admin | Change user role |
| PATCH | `/users/{id}/status` | Yes | admin | Activate/deactivate user |

### Categories

| Method | Path | Auth | Role | Description |
|--------|------|------|------|-------------|
| GET | `/categories/` | Yes | viewer+ | List all categories |
| POST | `/categories/` | Yes | admin | Create category |
| PUT | `/categories/{id}` | Yes | admin | Update category |
| DELETE | `/categories/{id}` | Yes | admin | Delete category (no active records) |

### Records

| Method | Path | Auth | Role | Description |
|--------|------|------|------|-------------|
| GET | `/records/` | Yes | viewer+ | List records with filters |
| POST | `/records/` | Yes | analyst+ | Create financial record |
| PUT | `/records/{id}` | Yes | analyst+ | Update record |
| DELETE | `/records/{id}` | Yes | admin | Soft delete record |
| PATCH | `/records/{id}/restore` | Yes | admin | Restore soft-deleted record |

**Query Parameters for GET /records/:**
- `type`: `income` | `expense`
- `category_id`: UUID
- `date_from`: YYYY-MM-DD
- `date_to`: YYYY-MM-DD
- `search`: string (searches description, case-insensitive)
- `page`: integer (default: 1)
- `size`: integer (default: 20, max: 100)

### Dashboard

| Method | Path | Auth | Role | Description |
|--------|------|------|------|-------------|
| GET | `/dashboard/summary` | Yes | viewer+ | Overall income/expense totals |
| GET | `/dashboard/by-category` | Yes | viewer+ | Breakdown by category |
| GET | `/dashboard/trends` | Yes | analyst+ | Trends over time |

**Query Parameters for GET /dashboard/trends:**
- `period`: `monthly` | `weekly` (default: `monthly`)
- `months`: 1–24 (default: 12)

---

## Role Permission Table

| Permission | viewer | analyst | admin |
|------------|--------|---------|-------|
| GET /records | ✓ | ✓ | ✓ |
| GET /dashboard/summary | ✓ | ✓ | ✓ |
| GET /dashboard/by-category | ✓ | ✓ | ✓ |
| GET /categories | ✓ | ✓ | ✓ |
| POST /records | ✗ | ✓ | ✓ |
| PUT /records/{id} | ✗ | own only | ✓ |
| GET /dashboard/trends | ✗ | ✓ | ✓ |
| DELETE /records/{id} | ✗ | ✗ | ✓ |
| PATCH /records/{id}/restore | ✗ | ✗ | ✓ |
| POST /categories | ✗ | ✗ | ✓ |
| PUT /categories/{id} | ✗ | ✗ | ✓ |
| DELETE /categories/{id} | ✗ | ✗ | ✓ |
| GET /users | ✗ | ✗ | ✓ |
| POST /users | ✗ | ✗ | ✓ |
| PATCH /users/{id}/role | ✗ | ✗ | ✓ |
| PATCH /users/{id}/status | ✗ | ✗ | ✓ |

---

## Example curl Commands

### Register

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"Password1","full_name":"Alice Smith"}'
```

### Login

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"Password1"}'
```

### Refresh Token

```bash
curl -X POST http://localhost:8000/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<your-refresh-token>"}'
```

### Logout

```bash
curl -X POST http://localhost:8000/auth/logout \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<your-refresh-token>"}'
```

### Get Current User

```bash
curl http://localhost:8000/users/me \
  -H "Authorization: Bearer <your-access-token>"
```

### List Categories

```bash
curl http://localhost:8000/categories/ \
  -H "Authorization: Bearer <your-access-token>"
```

### Create Record (analyst+)

```bash
curl -X POST http://localhost:8000/records/ \
  -H "Authorization: Bearer <your-access-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": "1500.00",
    "type": "income",
    "category_id": "<category-uuid>",
    "description": "November salary",
    "date": "2024-11-01"
  }'
```

### List Records with Filters

```bash
curl "http://localhost:8000/records/?type=expense&date_from=2024-01-01&date_to=2024-12-31&page=1&size=20" \
  -H "Authorization: Bearer <your-access-token>"
```

### Dashboard Summary

```bash
curl http://localhost:8000/dashboard/summary \
  -H "Authorization: Bearer <your-access-token>"
```

### Dashboard Trends

```bash
curl "http://localhost:8000/dashboard/trends?period=monthly&months=6" \
  -H "Authorization: Bearer <your-access-token>"
```

### Admin: Change User Role

```bash
curl -X PATCH http://localhost:8000/users/<user-id>/role \
  -H "Authorization: Bearer <admin-access-token>" \
  -H "Content-Type: application/json" \
  -d '{"role_name":"analyst"}'
```

---

## Assumptions and Tradeoffs

1. **Synchronous SQLAlchemy**: Uses `def` (not `async def`) route handlers and sync sessions. This is simpler and sufficient for moderate traffic; switch to `asyncpg` + SQLAlchemy async for high-concurrency needs.

2. **In-memory rate limiter**: The sliding window rate limiter uses `threading.Lock` and a module-level dict. This resets on restart and does not work across multiple processes. For production with multiple workers, replace with Redis-backed rate limiting (e.g., `slowapi` + Redis).

3. **Token rotation on refresh**: Each `/auth/refresh` call invalidates the old refresh token (added to blocklist) and issues a new pair. This prevents refresh token reuse.

4. **ARRAY type for permissions**: PostgreSQL-native `ARRAY(String)` is used for role permissions. The test suite patches this to a comma-delimited `String` for SQLite compatibility.

5. **Soft deletes**: `financial_records.is_deleted` is used instead of hard deletes to preserve audit history. Soft-deleted records are excluded from all GET endpoints and all dashboard queries.

6. **UUID server-generated**: All primary keys are UUID4s generated by the application layer, never accepted from the client. This prevents ID enumeration attacks.

7. **Timestamps server-side**: `created_at` uses `server_default=now()` and `updated_at` uses `onupdate=now()` — both managed by the database, not the application.

8. **Analyst record update restriction**: Analysts can only update their own records. Admins can update any record. Delete is admin-only (soft delete).

9. **Category delete protection**: A category cannot be deleted if any financial record (including soft-deleted) references it, preserving referential integrity in reporting.

10. **Test isolation**: Tests use a single in-memory SQLite database shared across the session scope. Session-scoped fixtures (users, tokens) avoid re-creating data per test. Function-scoped `db` fixtures use rollbacks for isolation.
