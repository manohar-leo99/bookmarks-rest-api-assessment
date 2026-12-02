# Bookmarks REST API Assessment

A Django and Django REST Framework (DRF) REST API for managing personal web bookmarks with token authentication, per-user isolation, tag filtering, URL validation, and pagination.

## Live Deployment

- **Public API Base URL**: `http://13.211.143.123`
- **HTTPS**: Not configured because there is no custom domain (traffic uses HTTP).
- **Django Admin (`/admin/`)**: Currently blocked for everyone (`deny all` in Nginx), not restricted to a specific IP.
- **Deployment Configs**: Stored in `deployment/nginx/bookmarks` and `deployment/systemd/` (`gunicorn1.service`, `gunicorn2.service`).

## Features

- **Token Authentication**: Obtain an auth token via `POST /api/auth/token/`.
- **Authenticated CRUD**: `GET`, `POST`, `PATCH`, `DELETE` on `/api/bookmarks/` (full `PUT` is disabled).
- **Per-User Data Isolation**: Users can only view, update, or delete their own bookmarks (other users' bookmarks return `404 Not Found`).
- **Validation**: Only `http://` and `https://` URLs are allowed; duplicate URLs per user are rejected (`400 Bad Request`), while different users can save the same URL.
- **Pagination & Filtering**: 10 bookmarks per page, with optional case-insensitive tag filtering (`GET /api/bookmarks/?tag=python`).
- **Public Health Check**: `GET /api/health/` returns `{"status": "ok"}`.

## API Endpoints

| Method | Endpoint | Auth Required | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | No | Public health check (10s Nginx cache) |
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

### Example Requests & Responses

#### 1. Health Check (`GET /api/health/`)
Response (`200 OK`, includes `X-Cache-Status` from Nginx):
```json
{
  "status": "ok"
}
```

#### 2. Obtain Auth Token (`POST /api/auth/token/`)
Request:
```json
{
  "username": "<your_username>",
  "password": "<your_password>"
}
```
Response (`200 OK`):
```json
{
  "token": "<your_token>"
}
```
Invalid credentials return `400 Bad Request`:
```json
{
  "non_field_errors": [
    "Unable to log in with provided credentials."
  ]
}
```

#### 3. Create Bookmark (`POST /api/bookmarks/`)
Request:
```json
{
  "title": "Django Documentation",
  "url": "https://docs.djangoproject.com/",
  "tags": "python,django"
}
```
Response (`201 Created`):
```json
{
  "id": 1,
  "title": "Django Documentation",
  "url": "https://docs.djangoproject.com/",
  "tags": "python,django",
  "created_at": "2026-12-01T09:00:00Z"
}
```
Invalid scheme or duplicate URL for the same user returns `400 Bad Request`:
```json
{
  "url": [
    "Only http:// and https:// URLs are allowed."
  ]
}
```

#### 4. List Bookmarks (`GET /api/bookmarks/` or `GET /api/bookmarks/?tag=python`)
Response (`200 OK`):
```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "title": "Django Documentation",
      "url": "https://docs.djangoproject.com/",
      "tags": "python,django",
      "created_at": "2026-12-01T09:00:00Z"
    }
  ]
}
```

#### 5. Retrieve / Partial Update / Delete (`GET`, `PATCH`, `DELETE /api/bookmarks/<id>/`)
- `GET /api/bookmarks/1/` -> `200 OK` with the bookmark JSON object.
- `PATCH /api/bookmarks/1/` with `{"title": "Django Docs"}` -> `200 OK` with updated bookmark JSON.
- `DELETE /api/bookmarks/1/` -> `204 No Content`.
- Unauthenticated requests -> `401 Unauthorized`.
- Accessing another user's bookmark -> `404 Not Found`.

## Testing with Postman

1. **Get a token**:
   - **Method & URL**: `POST http://13.211.143.123/api/auth/token/`
   - **Headers**: `Content-Type: application/json`
   - **Body** (`raw` JSON): `{"username": "<your_username>", "password": "<your_password>"}`
   - Copy the `token` value from the response.
2. **Call protected endpoints** (`/api/bookmarks/` or `/api/bookmarks/<id>/`):
   - **Authorization tab**: Select **No Auth** (do **not** select **Bearer Token**) and add a header manually, **or** select **API Key** with Key `Authorization`, Value `Token <your_token>`, Add to `Header`.
   - **Headers tab** (if using No Auth):
     - `Authorization`: `Token <your_token>`
     - `Content-Type`: `application/json` (for `POST` and `PATCH`)
   - Always include the trailing slash on URLs (e.g., `/api/bookmarks/`).

## Running `client.py`

### Against the Deployed Public API
```bash
python client.py --base-url http://13.211.143.123 --username <your_username>
```
You will be prompted securely for your password, or you can set environment variables:
```bash
# PowerShell:
$env:BOOKMARKS_API_URL="http://13.211.143.123"
$env:BOOKMARKS_USERNAME="<your_username>"
$env:BOOKMARKS_PASSWORD="<your_password>"
python client.py
```

### Against a Local Server
```bash
python client.py --base-url http://127.0.0.1:8000 --username <your_username>
```

## Local Setup

1. **Create and activate a virtual environment**:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux:
   # source .venv/bin/activate
   ```

2. **Install Python dependencies** (`requirements.txt`):
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   Copy `.env.example` to `.env` in the project root (same directory as `manage.py`) and set your own values:
   ```dotenv
   DEBUG=False
   SECRET_KEY=replace-with-a-secure-secret
   ALLOWED_HOSTS=your-ec2-public-ip,localhost,127.0.0.1
   ```
   `SECRET_KEY` is required by `config/settings.py` with no hardcoded fallback. `DEBUG` defaults to `False`, and `ALLOWED_HOSTS` accepts a comma-separated list.

4. **Apply migrations, collect static files, create a user, and run**:
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   python manage.py runserver
   ```

## Running Tests & Checks

Ensure `SECRET_KEY` is set in `.env` or your shell environment, then run:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Latest reported verification result: **23 automated tests passed** (`Ran 23 tests ... OK`), `System check identified no issues (0 silenced).`, and `client.py` plus User A / User B isolation testing passed.
