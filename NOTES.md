# Project Notes

## Architecture Overview

- `config/`: Django project configuration (`settings.py`, `urls.py`). Uses SQLite (`db.sqlite3`) and DRF `TokenAuthentication`.
- `bookmarks/`: Core application (`models.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`).
- `client.py`: Standalone `requests` client demonstrating login, bookmark creation, listing, tag filtering, and error handling.

## Key Design Decisions

- **Per-user uniqueness**: Enforced both at the database level (`UniqueConstraint(fields=['user', 'url'], name='unique_user_bookmark_url')` in `bookmarks/models.py`) and at the serializer level (`BookmarkSerializer.validate`) so duplicate URLs return a clean HTTP `400` response.
- **Owner assignment**: `BookmarkViewSet.perform_create` sets `user=self.request.user`, and `user` is excluded from `BookmarkSerializer.Meta.fields` so clients cannot assign bookmarks to another user.
- **Authorization prefix**: DRF `TokenAuthentication` requires `Authorization: Token <key>` (not `Bearer <key>`).
