# Student Management System & Student Portal

A 100% self-contained student management app built with **FastAPI**, **SQLite** (Python's built-in `sqlite3`), and a single **HTML + Tailwind CSS (CDN) + Vanilla JS** frontend. No external APIs, no API keys, no `.env` files, and no build step required.

## Features

### Admin View
- **Overview dashboard** with 4 live stat cards: total students, total courses, average GPA, and average attendance.
- **Search & filter** students by name, student code, or email, and by department.
- **Student table** showing student code, full name, department, semester, calculated 4.0-scale GPA, an attendance progress bar, and actions:
  - **Portal** — jump straight into that student's portal view.
  - **Manage Grades** — enroll the student in a course or update grades and attendance for existing enrollments.
  - **Delete** — remove a student and all of their enrollments.
- **Add Student** modal with duplicate `student_code` / `email` protection.

### Student Portal View
- **Student switcher** dropdown to view any student's record.
- **Student ID card** with name, student code, email, department, and semester.
- **GPA and attendance progress bars** plus an **academic standing badge**:
  - `Dean's List` — GPA >= 3.5
  - `Good Standing` — GPA >= 2.5
  - `Needs Attention` — GPA < 2.5
- **Enrolled courses table** with credits, instructor, grade, and attendance.

All actions run through `fetch()` against the local JSON API — no page reloads.

## Folder Structure

```
.
├── database.py        # SQLite connection, schema, GPA calculation, seed data
├── main.py            # FastAPI app, static hosting, REST API
├── requirements.txt   # fastapi, uvicorn, pydantic
├── .gitignore
├── README.md
└── static/
    └── index.html     # Single-file responsive SPA (Tailwind CDN + Vanilla JS)
```

The SQLite database (`students.db`) is created automatically on first startup and seeded with 8 students, 6 courses, and 20 enrollment records if the `students` table is empty.

## Getting Started

Requires Python 3.9+.

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Open **http://127.0.0.1:8000** in your browser.

Interactive API docs are available at **http://127.0.0.1:8000/docs**.

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/stats` | Total students, total courses, average GPA, average attendance |
| GET | `/api/students` | All students with calculated GPA and average attendance |
| POST | `/api/students` | Add a new student (400 on duplicate code/email) |
| DELETE | `/api/students/{student_id}` | Delete a student and their enrollments |
| GET | `/api/courses` | All courses |
| GET | `/api/students/{student_id}/portal` | Student profile, GPA, standing, and enrolled courses |
| POST | `/api/enrollments` | Enroll a student in a course (400 if already enrolled) |
| PUT | `/api/enrollments/{enrollment_id}` | Update grade and attendance percentage |

### Grade Scale

`A` (4.0), `A-` (3.7), `B+` (3.3), `B` (3.0), `B-` (2.7), `C+` (2.3), `C` (2.0), `D` (1.0), `F` (0.0). `In Progress` is excluded from GPA calculations. GPA is credit-weighted.