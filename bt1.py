# 1. Lỗi 1: Không kiểm tra phòng ban tồn tại
# Code hiện tại
# department = (
#     db.query(Department)
#     .filter(Department.id == data.department_id)
#     .first()
# )

# if department.status == "INACTIVE":

# Nếu department = None thì dòng

# department.status

# sẽ gây

# AttributeError: 'NoneType' object has no attribute 'status'

# => FastAPI trả về 500 Internal Server Error.

# Sửa
# department = (
#     db.query(Department)
#     .filter(Department.id == data.department_id)
#     .first()
# )

# if department is None:
#     raise HTTPException(
#         status_code=404,
#         detail="Phòng ban không tồn tại"
#     )
# 2. Lỗi 2: Kiểm tra số lượng nhân viên sai

# Code hiện tại

# if current_count > department.max_employees:

# Ví dụ

# max_employees = 5

# current_count = 5

# Điều kiện

# 5 > 5

# là False.

# Hệ thống vẫn thêm nhân viên thứ 6.

# Đúng phải là
# if current_count >= department.max_employees:
#     raise HTTPException(
#         status_code=400,
#         detail="Phòng ban đã đủ nhân viên"
#     )
# 3. Lỗi 3: Kiểm tra employee_code sai

# Code hiện tại

# duplicate_employee = (
#     db.query(Employee)
#     .filter(
#         Employee.employee_code == data.employee_code,
#         Employee.department_id == data.department_id
#     )
#     .first()
# )

# Điều này chỉ kiểm tra trong cùng phòng ban.

# Ví dụ

# Phòng IT

# NV001

# và

# Phòng HR

# NV001

# vẫn được thêm.

# Trong đề yêu cầu

# employee_code phải duy nhất trong toàn bộ hệ thống.

# Sửa
# duplicate_employee = (
#     db.query(Employee)
#     .filter(
#         Employee.employee_code == data.employee_code
#     )
#     .first()
# )
# 4. Lỗi 4: Chưa trả về 201 Created

# Hiện tại

# @app.post(
#     "/employees",
#     response_model=EmployeeResponse
# )

# FastAPI mặc định trả về

# 200 OK

# Đề yêu cầu

# 201 Created

# Sửa

from typing import List
from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    ForeignKey
)
from sqlalchemy.orm import (
    declarative_base,
    sessionmaker,
    relationship,
    Session
)

DATABASE_URL = "sqlite:///./company.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False)
    max_employees = Column(Integer, nullable=False)

    employees = relationship(
        "Employee",
        back_populates="department"
    )


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(20), nullable=False)
    full_name = Column(String(100), nullable=False)
    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False
    )

    department = relationship(
        "Department",
        back_populates="employees"
    )


Base.metadata.create_all(bind=engine)


class DepartmentCreate(BaseModel):
    name: str
    status: str
    max_employees: int


class EmployeeCreate(BaseModel):
    employee_code: str
    full_name: str
    department_id: int


class EmployeeResponse(BaseModel):
    id: int
    employee_code: str
    full_name: str
    department_id: int

    model_config = ConfigDict(from_attributes=True)


class DepartmentDetailResponse(BaseModel):
    id: int
    name: str
    status: str
    max_employees: int
    employees: List[EmployeeResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


app = FastAPI(
    title="Department Employee API"
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.post("/departments")
def create_department(
    data: DepartmentCreate,
    db: Session = Depends(get_db)
):
    department = Department(
        name=data.name,
        status=data.status,
        max_employees=data.max_employees
    )

    db.add(department)
    db.commit()
    db.refresh(department)

    return department


@app.get(
    "/departments/{department_id}",
    response_model=DepartmentDetailResponse
)
def get_department_detail(
    department_id: int,
    db: Session = Depends(get_db)
):
    department = (
        db.query(Department)
        .filter(Department.id == department_id)
        .first()
    )

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Phòng ban không tồn tại"
        )

    return department


@app.post(
    "/employees",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED
)
def create_employee(
    data: EmployeeCreate,
    db: Session = Depends(get_db)
):
    # Kiểm tra phòng ban tồn tại
    department = (
        db.query(Department)
        .filter(Department.id == data.department_id)
        .first()
    )

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Phòng ban không tồn tại"
        )

    # Kiểm tra phòng ban hoạt động
    if department.status == "INACTIVE":
        raise HTTPException(
            status_code=400,
            detail="Phòng ban đã ngừng hoạt động"
        )

    # Đếm số nhân viên hiện tại
    current_count = (
        db.query(Employee)
        .filter(Employee.department_id == data.department_id)
        .count()
    )

    if current_count >= department.max_employees:
        raise HTTPException(
            status_code=400,
            detail="Phòng ban đã đủ nhân viên"
        )

    # Kiểm tra mã nhân viên trùng trong toàn bộ hệ thống
    duplicate_employee = (
        db.query(Employee)
        .filter(Employee.employee_code == data.employee_code)
        .first()
    )

    if duplicate_employee:
        raise HTTPException(
            status_code=400,
            detail="Mã nhân viên đã tồn tại"
        )

    # Thêm nhân viên
    employee = Employee(
        employee_code=data.employee_code,
        full_name=data.full_name,
        department_id=data.department_id
    )

    db.add(employee)
    db.commit()
    db.refresh(employee)

    return employee