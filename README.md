# Bookmarks REST API Assessment

A Django and Django REST Framework (DRF) API for managing personal web bookmarks with token authentication, per-user isolation, tag filtering, URL validation, and pagination.

## Features

- **Token Authentication**: Obtain an auth token via `POST /api/auth/token/`.
- **Authenticated CRUD**: `GET`, `POST`, `PATCH`, `DELETE` on `/api/bookmarks/`.
- **Per-User Data Isolation**: Users can only view, update, or delete their own bookmarks (other users' bookmarks return `404`).
- **Validation**: Only `http://` and `https://` URLs are allowed; duplicate URLs per user are rejected (`400`), while different users can save the same URL.
- **Pagination & Filtering**: 10 bookmarks per page, with optional case-insensitive tag filtering (`GET /api/bookmarks/?tag=python`).
- **Public Health Check**: `GET /api/health/` returns `{"status": "ok"}`.

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## API Endpoints

| Method | Endpoint | Auth Required | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | No | Public health check |
| `POST` | `/api/auth/token/` | No | Obtain token (`username`, `password`) |
| `GET` | `/api/bookmarks/` | Yes | List user's bookmarks (10/page, optional `?tag=`) |
| `POST` | `/api/bookmarks/` | Yes | Create a bookmark |
| `GET` | `/api/bookmarks/<id>/` | Yes | Retrieve a bookmark |
| `PATCH` | `/api/bookmarks/<id>/` | Yes | Partially update a bookmark |
| `DELETE` | `/api/bookmarks/<id>/` | Yes | Delete a bookmark |

Send the token in the `Authorization` header using the `Token` prefix:

```text
Authorization: Token <your_token>
```

## Running Tests

```bash
python manage.py test
python manage.py check
```

## Python Client

Run `client.py` against a running server:

```bash
python client.py --base-url http://127.0.0.1:8000 --username <your_username>
```

Or configure via environment variables `BOOKMARKS_API_URL`, `BOOKMARKS_USERNAME`, and `BOOKMARKS_PASSWORD`.
