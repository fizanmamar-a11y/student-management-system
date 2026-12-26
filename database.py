"""SQLite database layer for the Student Management System."""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "students.db")

GRADE_POINTS = {
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "D": 1.0,
    "F": 0.0,
}

VALID_GRADES = set(GRADE_POINTS) | {"In Progress"}


def get_connection() -> sqlite3.Connection:
    """Open a connection with row access by column name and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create the students, courses, and enrollments tables if they do not exist."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY,
                student_code TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                department TEXT NOT NULL,
                semester INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY,
                course_code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                credits INTEGER NOT NULL,
                instructor TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY,
                student_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                grade TEXT NOT NULL DEFAULT 'In Progress',
                attendance_pct REAL NOT NULL DEFAULT 0,
                UNIQUE(student_id, course_id),
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def calculate_gpa(enrollments) -> float:
    """Compute a credit-weighted 4.0-scale GPA, ignoring 'In Progress' grades."""
    quality_points = 0.0
    total_credits = 0.0
    for enrollment in enrollments:
        grade = enrollment["grade"]
        if grade not in GRADE_POINTS:
            continue
        credits = float(enrollment["credits"]) if enrollment["credits"] is not None else 0.0
        if credits <= 0:
            continue
        quality_points += GRADE_POINTS[grade] * credits
        total_credits += credits
    if total_credits == 0:
        return 0.0
    return round(quality_points / total_credits, 2)


def seed_db() -> None:
    """Populate realistic sample data on startup if the students table is empty."""
    with get_connection() as conn:
        existing = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if existing > 0:
            return

        students = [
            ("STU-1001", "Ava Mitchell", "ava.mitchell@campus.edu", "Computer Science", 4),
            ("STU-1002", "Liam Chen", "liam.chen@campus.edu", "Computer Science", 3),
            ("STU-1003", "Sophia Patel", "sophia.patel@campus.edu", "Business Administration", 2),
            ("STU-1004", "Noah Williams", "noah.williams@campus.edu", "Mathematics", 4),
            ("STU-1005", "Emma Rodriguez", "emma.rodriguez@campus.edu", "Psychology", 3),
            ("STU-1006", "Ethan Brooks", "ethan.brooks@campus.edu", "Computer Science", 2),
            ("STU-1007", "Olivia Nguyen", "olivia.nguyen@campus.edu", "Mathematics", 1),
            ("STU-1008", "Lucas Martin", "lucas.martin@campus.edu", "Business Administration", 3),
        ]
        conn.executemany(
            "INSERT INTO students (student_code, full_name, email, department, semester) VALUES (?, ?, ?, ?, ?)",
            students,
        )

        courses = [
            ("CS-201", "Data Structures", 4, "Dr. Alan Rivera"),
            ("CS-310", "Database Systems", 3, "Prof. Maya Kapoor"),
            ("MATH-240", "Linear Algebra", 4, "Dr. Helen Cho"),
            ("BUS-150", "Principles of Management", 3, "Prof. Daniel Foster"),
            ("PSY-210", "Cognitive Psychology", 3, "Dr. Clara Hughes"),
            ("CS-415", "Web Applications", 3, "Dr. Alan Rivera"),
        ]
        conn.executemany(
            "INSERT INTO courses (course_code, title, credits, instructor) VALUES (?, ?, ?, ?)",
            courses,
        )

        # (student_code, course_code, grade, attendance_pct) - 20 unique pairs
        enrollments = [
            ("STU-1001", "CS-201", "A", 96.0),
            ("STU-1001", "CS-310", "A-", 93.0),
            ("STU-1001", "MATH-240", "B+", 89.0),
            ("STU-1002", "CS-201", "B+", 87.0),
            ("STU-1002", "CS-310", "A", 95.0),
            ("STU-1002", "MATH-240", "A-", 91.0),
            ("STU-1003", "BUS-150", "A", 97.0),
            ("STU-1003", "PSY-210", "B+", 88.0),
            ("STU-1003", "MATH-240", "C+", 76.0),
            ("STU-1004", "MATH-240", "A", 99.0),
            ("STU-1004", "CS-201", "A-", 94.0),
            ("STU-1005", "PSY-210", "A", 96.0),
            ("STU-1005", "BUS-150", "B", 84.0),
            ("STU-1005", "CS-415", "In Progress", 92.0),
            ("STU-1006", "CS-201", "C+", 74.0),
            ("STU-1006", "CS-310", "B-", 79.0),
            ("STU-1007", "MATH-240", "B", 85.0),
            ("STU-1007", "CS-201", "B+", 90.0),
            ("STU-1008", "BUS-150", "A-", 92.0),
            ("STU-1008", "PSY-210", "D", 64.0),
        ]
        for student_code, course_code, grade, attendance in enrollments:
            conn.execute(
                """
                INSERT INTO enrollments (student_id, course_id, grade, attendance_pct)
                VALUES (
                    (SELECT id FROM students WHERE student_code = ?),
                    (SELECT id FROM courses WHERE course_code = ?),
                    ?, ?
                )
                """,
                (student_code, course_code, grade, attendance),
            )
        conn.commit()