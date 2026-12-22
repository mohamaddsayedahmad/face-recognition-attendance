# AI Face Recognition Attendance System

Attendance system that recognises students through a webcam, asks for a blink before signing them in, and gives teachers and admins a dashboard and a REST API to manage the records.

Final year project by Mohamad Ali Sayed Ahmad, B.Sc. Computer Science, Lebanese International University (2026).

**Stack:** Python 3.11, FastAPI, SQLite, OpenCV, dlib / face_recognition, Streamlit, Tkinter, Docker

## Features

- **Face attendance:** recognises enrolled students from the webcam and records sign-in, sign-out and duration
- **Blink check:** a face is only signed in after a blink is detected, as a basic protection against photos
- **Session closing:** students who never signed out, or never came, are marked absent
- **Three roles:** admin, teacher and student, enforced on the server for every request
- **Encrypted face data:** only an encrypted 128-number face encoding is stored in the database
- **Dashboard:** attendance rates, charts, and CSV / Excel export
- **Absence emails:** sent once per student and session, or only logged if no mail server is set
- **REST API** with interactive documentation at `/docs`

## Screenshots

The student names and numbers are made-up demo data. The person in the camera pictures is the author.

**Camera session**

| Face recognised, waiting for a blink | After the blink |
|---|---|
| ![Recognised face with the message BLINK TO CONFIRM](docs/screenshots/camera-blink.png) | ![Recognised face after the blink check](docs/screenshots/camera-recognised.png) |

**Dashboard**

![Dashboard overview with attendance figures and a trend chart](docs/screenshots/dashboard.png)

**API documentation**

![Interactive API documentation listing the endpoints](docs/screenshots/api-docs.png)

## How it works

The project has three programs that share one SQLite database:

| Program | Used by | Purpose |
|---|---|---|
| Desktop app (Tkinter) | Admin, teacher, student | Register faces, run the camera session, view records |
| Dashboard (Streamlit) | Admin, teacher | Statistics, course and account management, export |
| REST API (FastAPI) | Dashboard and other clients | Data access with login and permissions |

**Camera session**

1. Load the encrypted face data of the students enrolled in the course.
2. Find faces in each frame and turn each one into a 128-number encoding.
3. Compare it with the enrolled students. A match needs a distance below 0.50 and a clear gap (0.05) to the second-best student. Otherwise the face is shown as "Unknown".
4. Watch the eyes until a blink is seen, then sign the student in once.
5. When the session stops, sign out everyone who was signed in.

**Code structure**

```
core/            Domain entities, exceptions and interfaces
infrastructure/  SQLite repositories, migrations, encryption, passwords, email, .env loading
services/        Business logic: attendance, courses, accounts, registration, notifications
api/             FastAPI routes, JWT login, permissions, rate limiting
ai/              Face recognition, blink detection, camera loop, evaluation metrics
dashboard/       Streamlit dashboard
tests/           Automated tests

tk_attendance_app.py     Desktop app
attendance.py            Connects the desktop app to the camera loop in ai/
database.py, registration.py, face_utils.py, encrypt.py   Desktop app helpers
```

The API is layered: routes call services, and services work through the interfaces in `core/`, which the SQLite repositories implement. The desktop app is older and still uses its own database module, `database.py`. Diagrams are in [docs/architecture.md](docs/architecture.md).

## Setup

You need **Python 3.11**. Newer versions do not work because NumPy is pinned to 1.24.3.

On **Windows**, `face_recognition` needs dlib, which is compiled during installation. First install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the **Desktop development with C++** workload, and [CMake](https://cmake.org/download/) (tick "Add CMake to PATH"). On **Linux**, install `cmake`, `build-essential` and `python3-tk`. Compiling dlib can take around 10 minutes.

```bash
git clone https://github.com/mohamaddsayedahmad/FYP.git
cd FYP

# Windows
py -3.11 -m venv attendance_env
attendance_env\Scripts\activate
copy .env.example .env

# Linux / macOS
python3.11 -m venv attendance_env
source attendance_env/bin/activate
cp .env.example .env

pip install -r requirements.txt
```

Generate two keys and paste them into `.env`:

```bash
# ATTENDANCE_FERNET_KEY (encrypts face data)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# ATTENDANCE_JWT_SECRET (signs API logins)
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep the first key safe. If it is lost or changed, saved faces can no longer be read and students must register again.

## Run

```bash
# Desktop app with camera
python tk_attendance_app.py

# API, documentation at http://localhost:8000/docs
python -m uvicorn api.main:app --port 8000

# Dashboard at http://localhost:8501 (needs the API running)
python -m streamlit run dashboard/streamlit_app.py
```

The first start creates two demo accounts, `admin` / `admin123` and `teacher` / `teacher123`. They are for local testing only: replace them before using the system with real data.

To try the camera: sign in to the desktop app as admin, add a course, create a teacher account for it, register a student from a folder of clear face photos, then start the camera on the **Run Attendance** tab.

### Docker (API and dashboard)

Set both keys in `.env`, then:

```bash
docker compose up --build
```

The desktop app needs a camera and a window, so it runs outside Docker.

## API and permissions

| Action | Admin | Teacher | Student |
|---|---|---|---|
| View attendance records | All | Own students | Own records |
| List courses | ✓ | ✓ | ✓ |
| Create courses, register students and teachers | ✓ | | |
| Enroll students, manual sign-in and sign-out | ✓ | Own courses | |
| Close a session, send absence emails | ✓ | Own courses | |
| Course statistics, overview and student list | ✓ | Own courses | |

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/auth/login` | Get an access token (5 attempts per minute per IP) |
| `POST` | `/api/v1/users/register` | Register a student from a folder of photos on the server |
| `POST` | `/api/v1/admin/register-teacher` | Create a teacher account |
| `POST` | `/api/v1/courses/` | Create a course |
| `POST` | `/api/v1/courses/enroll` | Enroll a student |
| `GET` | `/api/v1/teachers/me/summary` | Key numbers for the logged-in teacher |
| `GET` | `/api/v1/attendance/` | List attendance records |
| `POST` | `/api/v1/attendance/finalize/{course_id}` | Close a session |
| `GET` | `/health` | Health check, including the database |

The full list is at `/docs` when the API is running.

## Security and privacy

- Face encodings are encrypted with Fernet (AES-128-CBC with HMAC-SHA256). The key comes from the environment.
- Passwords are hashed with PBKDF2-SHA256: 600,000 iterations and a random salt per user. Older, weaker hashes are upgraded at the next API login.
- API logins use JWT tokens that expire after 60 minutes by default.
- SQL queries use bound parameters for all user input.
- **This repository contains no face data or real attendance records.** The only face shown is the author's own, in the screenshots. Names and accounts in the tests are made up. `.env`, keys, databases and exports are excluded by `.gitignore`.

Face data is sensitive personal data. Anyone using this with real people needs their consent and must follow local privacy law.

## Tests

```bash
python -m pytest
python -m pytest --cov=ai --cov=api --cov=core --cov=infrastructure --cov=services
```

Current result: **190 tests passing, about 80% line coverage** of the `ai`, `api`, `core`, `infrastructure` and `services` packages. The desktop window and the dashboard are not included in that figure.

They cover permissions, login, attendance rules, encryption, `.env` handling and the camera session logic. The camera tests use a simulated camera and simulated faces, so they check the logic, not recognition accuracy.

## Known limitations

- **Accuracy has not been measured on a labelled dataset.** `ai/metrics.py` can calculate accuracy, false accepts and false rejects, but no benchmark has been run yet.
- **The blink check is basic protection, not strong anti-spoofing.** It uses one fixed eye-opening limit for everyone, so a moving or tilted photo may sometimes be read as a blink, and a video of a person blinking can pass. Texture and motion are also scored, but the blink decides the result.
- A very quick blink can be missed on a slow computer, because the eyes must be closed for two frames in a row.
- Each student is stored as one average encoding. `ai/face_encoder.py` can keep several quality-checked encodings per student, but registration does not use it yet.
- The original photos stay in the folder they were registered from. Only the encoding is encrypted.
- If two teachers share a course, closing a session or sending emails affects the whole course.
- SQLite suits one school or department on one server, not many servers at once.
- API tokens cannot be refreshed or revoked before they expire.

Planned work is in [BACKLOG.md](BACKLOG.md).
