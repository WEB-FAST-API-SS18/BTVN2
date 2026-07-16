from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy import Column, Integer, String, ForeignKey, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from pydantic import BaseModel
from typing import List

# --- CẤU HÌNH DATABASE (Bạn thay đổi thông tin kết nối MySQL của bạn ở đây) ---
SQLALCHEMY_DATABASE_URL = "mysql+pymysql://user:password@localhost/dbname"
engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- MODELS (SQLAlchemy) ---
class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255))
    status = Column(String(50)) # OPEN hoặc CLOSED

class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255))
    email = Column(String(255), unique=True)
    status = Column(String(50)) # ACTIVE hoặc INACTIVE

class Enrollment(Base):
    __tablename__ = "enrollments"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    course_id = Column(Integer, ForeignKey("courses.id"))
    status = Column(String(50)) # STUDYING, CANCELLED hoặc COMPLETED

# --- SCHEMAS (Pydantic - Dùng để định dạng Output) ---
class StudentOut(BaseModel):
    id: int
    full_name: str
    email: str

class CourseStudentsResponse(BaseModel):
    course_id: int
    course_name: str
    total_students: int
    students: List[StudentOut]

# --- APP FASTAPI ---
app = FastAPI()

# Dependency lấy DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- API ENDPOINT ---
@app.get("/courses/{course_id}/students", response_model=CourseStudentsResponse)
def get_students_of_course(course_id: int, db: Session = Depends(get_db)):
    # 1. Kiểm tra khóa học tồn tại
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # 2. Truy vấn danh sách sinh viên bằng giải pháp JOIN
    students_query = (
        db.query(Student)
        .join(Enrollment, Student.id == Enrollment.student_id)
        .filter(
            Enrollment.course_id == course_id,
            Enrollment.status.in_(["STUDYING", "COMPLETED"]),
            Student.status == "ACTIVE"
        )
        .distinct()
        .order_by(Student.full_name.asc())
        .all()
    )

    # 3. Định dạng đầu ra
    # Nếu danh sách rỗng, len(students_query) sẽ bằng 0 và Pydantic tự parse ra []
    return {
        "course_id": course.id,
        "course_name": course.name,
        "total_students": len(students_query),
        "students": students_query
    }
