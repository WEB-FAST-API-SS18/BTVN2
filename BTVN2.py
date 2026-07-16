from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from typing import List
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship

app = FastAPI()

# --- CẤU HÌNH DATABASE (MYSQL) ---
# Thay đổi username, password, host, db_name cho khớp với máy của bạn nhé!
DATABASE_URL = "mysql+pymysql://root:password@localhost:3306/school_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Dependency để lấy DB Session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- SQLALCHEMY MODELS ---
class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    status = Column(String(20), default="OPEN")  # OPEN, CLOSED

    enrollments = relationship("Enrollment", back_populates="course")


class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    status = Column(String(20), default="ACTIVE")  # ACTIVE, INACTIVE

    enrollments = relationship("Enrollment", back_populates="student")


class Enrollment(Base):
    __tablename__ = "enrollments"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    status = Column(String(20), default="STUDYING")  # STUDYING, CANCELLED, COMPLETED

    student = relationship("Student", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")


# Tạo bảng tự động nếu chưa có
Base.metadata.create_all(bind=engine)


# --- PYDANTIC SCHEMAS (RESPONSE MODELS) ---
class StudentOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr

    class Config:
        from_attributes = True


class CourseStudentsResponse(BaseModel):
    course_id: int
    course_name: str
    total_students: int
    students: List[StudentOut]


# --- API ENDPOINT ---
@app.get("/courses/{course_id}/students", response_model=CourseStudentsResponse)
def get_course_students(course_id: int, db: Session = Depends(get_db)):
    # Bước 1: Kiểm tra khóa học có tồn tại không
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Khóa học không tồn tại"
        )

    # Bước 2: Dùng JOIN để lấy danh sách sinh viên thỏa mãn các điều kiện lọc
    # - Chỉ lấy đăng ký có trạng thái STUDYING hoặc COMPLETED
    # - Chỉ lấy sinh viên ACTIVE
    # - Lọc trùng (distinct)
    # - Sắp xếp theo tên sinh viên tăng dần (order_by)
    active_students = (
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

    # Bước 3: Đóng gói và trả về kết quả
    return {
        "course_id": course.id,
        "course_name": course.name,
        "total_students": len(active_students),
        "students": active_students
    }