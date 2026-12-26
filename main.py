"""FastAPI application for the Student Management System & Student Portal."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from database import VALID_GRADES, calculate_gpa, get_connection, init_db, seed_db

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_db()
    yield


app = FastAPI(title="Student Management System", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class StudentCreate(BaseModel):
    student_code: str = Field(..., min_length=1, max_length=32)
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    department: str = Field(..., min_length=1, max_length=100)
    semester: int = Field(..., ge=1, le=12)


class EnrollmentCreate(BaseModel):
    student_id: int = Field(..., ge=1)
    course_id: int = Field(..., ge=1)
    grade: str = Field(default="In Progress", max_length=20)
    attendance_pct: float = Field(default=0.0, ge=0, le=100)


class EnrollmentUpdate(BaseModel):
    grade: str = Field(..., min_length=1, max_length=20)
    attendance_pct: float = Field(..., ge=0, le=100)


def normalize_grade(grade: str) -> str:
    """Normalize user-supplied letter grades and validate against the grade scale."""
    cleaned = grade.strip()
    if cleaned.lower() == "in progress":
        return "In Progress"
    cleaned = cleaned.upper()
    if cleaned not in VALID_GRADES:
        raise HTTPException(
            status_code=400,
            detail="Invalid grade. Use A, A-, B+, B, B-, C+, C, D, F, or In Progress.",
        )
    return cleaned


def get_enrollments_with_credits(conn, student_id: int):
    """Fetch a student's enrollments joined with their course credit values."""
    return [
        dict(row)
        for row in conn.execute(
            """
            SELECT e.id, e.student_id, e.course_id, e.grade, e.attendance_pct,
                   c.course_code, c.title, c.credits, c.instructor
            FROM enrollments e
            JOIN courses c ON c.id = e.course_id
            WHERE e.student_id = ?
            ORDER BY c.course_code
            """,
            (student_id,),
        ).fetchall()
    ]


def average_attendance(enrollments) -> float:
    if not enrollments:
        return 0.0
    return round(sum(float(e["attendance_pct"]) for e in enrollments) / len(enrollments), 1)


@app.get("/")
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/stats")
def get_stats():
    with get_connection() as conn:
        total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        total_courses = conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        student_ids = [row["id"] for row in conn.execute("SELECT id FROM students").fetchall()]
        gpas = []
        attendances = []
        for student_id in student_ids:
            enrollments = get_enrollments_with_credits(conn, student_id)
            gpas.append(calculate_gpa(enrollments))
            attendances.append(average_attendance(enrollments))
        return {
            "total_students": total_students,
            "total_courses": total_courses,
            "average_gpa": round(sum(gpas) / len(gpas), 2) if gpas else 0.0,
            "average_attendance": round(sum(attendances) / len(attendances), 1) if attendances else 0.0,
        }


@app.get("/api/students")
def get_students():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY student_code").fetchall()
        result = []
        for row in rows:
            student = dict(row)
            enrollments = get_enrollments_with_credits(conn, student["id"])
            student["gpa"] = calculate_gpa(enrollments)
            student["average_attendance"] = average_attendance(enrollments)
            result.append(student)
        return result


@app.post("/api/students", status_code=201)
def create_student(payload: StudentCreate):
    student_code = payload.student_code.strip()
    full_name = payload.full_name.strip()
    email = payload.email.strip().lower()
    department = payload.department.strip()
    if not student_code or not full_name or not department or not email:
        raise HTTPException(status_code=400, detail="All student fields are required.")

    with get_connection() as conn:
        duplicate_code = conn.execute(
            "SELECT id FROM students WHERE student_code = ?", (student_code,)
        ).fetchone()
        if duplicate_code:
            raise HTTPException(status_code=400, detail="A student with this student code already exists.")
        duplicate_email = conn.execute(
            "SELECT id FROM students WHERE email = ?", (email,)
        ).fetchone()
        if duplicate_email:
            raise HTTPException(status_code=400, detail="A student with this email already exists.")

        cursor = conn.execute(
            "INSERT INTO students (student_code, full_name, email, department, semester) VALUES (?, ?, ?, ?, ?)",
            (student_code, full_name, email, department, payload.semester),
        )
        conn.commit()
        created = dict(
            conn.execute("SELECT * FROM students WHERE id = ?", (cursor.lastrowid,)).fetchone()
        )
    created["gpa"] = 0.0
    created["average_attendance"] = 0.0
    return created


@app.delete("/api/students/{student_id}")
def delete_student(student_id: int):
    with get_connection() as conn:
        exists = conn.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Student not found.")
        conn.execute("DELETE FROM enrollments WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        conn.commit()
    return {"message": "Student deleted successfully.", "id": student_id}


@app.get("/api/courses")
def get_courses():
    with get_connection() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM courses ORDER BY course_code").fetchall()]


@app.get("/api/students/{student_id}/portal")
def get_student_portal(student_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Student not found.")
        student = dict(row)
        enrollments = get_enrollments_with_credits(conn, student_id)

    gpa = calculate_gpa(enrollments)
    if gpa >= 3.5:
        standing = "Dean's List"
    elif gpa >= 2.5:
        standing = "Good Standing"
    else:
        standing = "Needs Attention"

    return {
        "student": student,
        "gpa": gpa,
        "average_attendance": average_attendance(enrollments),
        "academic_standing": standing,
        "courses": enrollments,
    }


@app.post("/api/enrollments", status_code=201)
def create_enrollment(payload: EnrollmentCreate):
    grade = normalize_grade(payload.grade)
    with get_connection() as conn:
        student = conn.execute("SELECT id FROM students WHERE id = ?", (payload.student_id,)).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found.")
        course = conn.execute("SELECT id FROM courses WHERE id = ?", (payload.course_id,)).fetchone()
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
        existing = conn.execute(
            "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
            (payload.student_id, payload.course_id),
        ).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Student is already enrolled in this course.")

        cursor = conn.execute(
            "INSERT INTO enrollments (student_id, course_id, grade, attendance_pct) VALUES (?, ?, ?, ?)",
            (payload.student_id, payload.course_id, grade, payload.attendance_pct),
        )
        conn.commit()
        created = dict(
            conn.execute("SELECT * FROM enrollments WHERE id = ?", (cursor.lastrowid,)).fetchone()
        )
    return created


@app.put("/api/enrollments/{enrollment_id}")
def update_enrollment(enrollment_id: int, payload: EnrollmentUpdate):
    grade = normalize_grade(payload.grade)
    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM enrollments WHERE id = ?", (enrollment_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Enrollment not found.")
        conn.execute(
            "UPDATE enrollments SET grade = ?, attendance_pct = ? WHERE id = ?",
            (grade, payload.attendance_pct, enrollment_id),
        )
        conn.commit()
        updated = dict(
            conn.execute("SELECT * FROM enrollments WHERE id = ?", (enrollment_id,)).fetchone()
        )
    return updated