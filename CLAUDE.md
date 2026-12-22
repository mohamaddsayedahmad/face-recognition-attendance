# Developer guide

Notes for developers and coding assistants. Setup and features are in README.md.

## Layers

```
core/           entities, exceptions, interfaces (imports nothing from the project)
infrastructure/ SQLite repositories, encryption, passwords, email, settings
services/       business logic
api/            FastAPI routes; permission checks live in api/security.py and api/dependencies.py
ai/             recognition, blink detection, camera loop
dashboard/      Streamlit; talks to the API over HTTP only
```

Never import upward: `core` imports nothing, `infrastructure` never imports `services`.

The desktop app (`tk_attendance_app.py`) uses `database.py`, `registration.py`, `face_utils.py`, `encrypt.py` and `attendance.py`. It shares the database file, encryption key and password hashing with the API.

## Rules that are easy to break

- **Settings:** `.env` is loaded by `infrastructure/settings.py`. `api/__init__.py` calls it because `api/security.py` reads the JWT secret at import time. Tests set `ATTENDANCE_SKIP_DOTENV=1`.
- **Permissions:** any route that reads or changes attendance or student data for a `{course_id}` must depend on `require_course_access`. Students may only receive their own records.
- **Sign-in:** recognising a face is not a sign-in. `CameraSession.mark_signed_in()` is called only after the blink check passed and the record was saved.
- **Tkinter:** never touch widgets from the camera thread. `_watch_att_thread` handles the result on the main thread.
- **Database changes:** add a numbered SQL file in `infrastructure/database/migrations/`.

## Tests

`python -m pytest`. Every test gets its own temporary SQLite file. New API permissions need an allowed and a denied test, see `tests/unit/test_access_control_api.py`.
