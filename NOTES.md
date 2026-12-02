# Project Notes & Production Operations

## Application Architecture

- `config/`: Django project configuration (`settings.py`, `urls.py`). Reads `SECRET_KEY`, `DEBUG` (defaults to `False`), and `ALLOWED_HOSTS` from `.env` via `python-dotenv`, uses SQLite (`db.sqlite3`), configures `STATIC_ROOT = BASE_DIR / 'staticfiles'`, and enables DRF `TokenAuthentication`.
- `bookmarks/`: Core application (`models.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`).
- `client.py`: Standalone `requests` client demonstrating login, bookmark creation, paginated listing, tag filtering, and error handling.

### Key Design Decisions

- **Per-user uniqueness**: Enforced at both the database level (`UniqueConstraint(fields=['user', 'url'], name='unique_user_bookmark_url')` in `bookmarks/models.py`) and the serializer level (`BookmarkSerializer.validate`) so duplicate URLs return a clean HTTP `400` response.
- **Owner assignment**: `BookmarkViewSet.perform_create` sets `user=self.request.user`, and `user` is excluded from `BookmarkSerializer.Meta.fields` so clients cannot assign bookmarks to another user.
- **Authorization prefix**: DRF `TokenAuthentication` requires `Authorization: Token <key>` (not `Bearer <key>`).
- **Testing**: 23 automated tests in `bookmarks/tests.py` cover models, token auth, CRUD, isolation, URL/duplicate validation, pagination, tag filtering, `/api/health/`, and environment settings (`Ran 23 tests ... OK`).

---

## AWS EC2 Deployment Architecture

> **Note**: Nginx and `systemd` service configuration files reside directly on the EC2 instance and are **not** stored in this GitHub repository.

- **Public Entry Point**: `http://13.211.143.123` (EC2 public IP).
- **HTTPS**: Not configured because no custom domain is attached; all traffic is served over HTTP.
- **Reverse Proxy**: Nginx listens on port `80`, serves static files from `staticfiles/`, and proxies API requests to two local Gunicorn upstream services.
- **Application Workers**: Two Gunicorn `systemd` services listening on `127.0.0.1:8001` and `127.0.0.1:8002`.
- **Admin Protection**: `/admin/` is blocked for all IPs at the Nginx layer.

### Nginx Rate Limiting & Caching

- **General API Rate Limit**: `10 requests/second` on `/api/` endpoints; excess requests receive `HTTP 429 Too Many Requests`.
- **Token Endpoint Rate Limit**: `5 requests/minute` on `/api/auth/token/` to mitigate brute-force login attempts; excess requests receive `HTTP 429 Too Many Requests`.
- **Health Endpoint Caching**: `GET /api/health/` responses are cached by Nginx for `10 seconds` and include the `X-Cache-Status` response header (e.g., `HIT` / `MISS` / `EXPIRED`).

---

## Deployment & Operational Commands

### Verified Deployment & Service Commands (EC2)

Pull updates, install dependencies, migrate, collect static files, and verify Nginx:

```bash
git pull origin beginner-friendly-refactor
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
sudo nginx -t
sudo systemctl reload nginx
```

Check service status and `systemd` logs (replace service names if yours differ on EC2):

```bash
sudo systemctl status gunicorn-8001 gunicorn-8002 nginx
sudo journalctl -u gunicorn-8001 -n 50 --no-pager
sudo journalctl -u gunicorn-8002 -n 50 --no-pager
```

### Rolling Restart (Zero-Downtime Across Ports 8001 & 8002)

Restart one Gunicorn service at a time and verify the health endpoint before restarting the second:

```bash
sudo systemctl restart gunicorn-8001
curl -i http://127.0.0.1:8001/api/health/

sudo systemctl restart gunicorn-8002
curl -i http://127.0.0.1:8002/api/health/
```

---

## Recommended Operational Procedures (Future / Maintenance)

The following practices are recommended for ongoing EC2 maintenance and are not automated in this repository:

- **SQLite Backup** (use SQLite `.backup` or copy while writes are quiet to avoid corruption):
  ```bash
  sqlite3 /path/to/bookmarks-assessment/db.sqlite3 ".backup '/path/to/backups/db-$(date +%F-%H%M).sqlite3'"
  ```
- **Disk & Memory Monitoring**:
  ```bash
  df -h
  free -m
  ```
- **Rollback Procedure**:
  ```bash
  git log --oneline -n 5
  git checkout <previous_working_commit>
  source .venv/bin/activate
  pip install -r requirements.txt
  python manage.py collectstatic --noinput
  sudo systemctl restart gunicorn-8001
  sudo systemctl restart gunicorn-8002
  curl -i http://13.211.143.123/api/health/
  ```
