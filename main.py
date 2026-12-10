#This is packages we use  
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Path, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy import create_engine, Column, text, String, Integer,func
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session, query
from pydantic import BaseModel, Field, EmailStr, field_validator, computed_field, ConfigDict

#Step 1 - load env
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

#Step 2 - Create engine
engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    version=conn.execute(text("SELECT version()")).scalar()

#Step 3 - Create SessionLocal and Base class
Sessionlocal = sessionmaker(bind=engine)
db=Sessionlocal()

class Base(DeclarativeBase):
    pass

#Step 4 - Create table
class StudentDB(Base):
    __tablename__="student_records"
    
    id=Column(String, primary_key=True)
    name=Column(String(50), nullable=False)
    course=Column(String(50), nullable=False)
    email=Column(String, nullable=False)
    age=Column(Integer, nullable=False)
    marks=Column(Integer, nullable=False)
    
#bind=engine -> Attach to: Create the table inside THIS database
Base.metadata.create_all(bind=engine)

#Step 5 - create a pydantic schemas for input (StudentCreate, StudentUpdate)
class StudentCreate(BaseModel):
    id: str = Field(...)
    name: str = Field(..., max_length=50)
    age: int = Field(..., le=100)
    email: EmailStr
    course:str = Field(..., max_length=100)
    marks: int = Field(..., ge=0, le=100)
    
    @field_validator("name")
    @classmethod
    def checkName(cls, value):
        if not value.replace(" ", "").isalpha():
            raise ValueError("Name must contain only letter and spaces")
        return value.title()

class StudentUpdate(BaseModel):
    name: str|None = Field(None, max_length=50)
    age: int|None = Field(None, le=100)
    email: EmailStr|None = None
    course:str|None = Field(None, max_length=100)
    marks: int|None = Field(None, ge=0, le=100)

    @field_validator("name")
    @classmethod
    def checkName(cls, value):
        if value.replace(" ", "").isalpha():
            raise ValueError("Name must contain only letter and spaces")
        return value.title()

#step 6 - pydantic schemas for output (StudentResponse, Studentpage, Message)
#from_attributes=True: let's pydantic read student.marks(an objects), not only student["marks"]
class StudentResponse(StudentCreate):
    model_config = ConfigDict(from_attributes=True)
    
    @computed_field
    @property
    def grade(self) -> str:
        if self.marks >= 90:
            return "A+"
        elif self.marks >= 80:
            return "A"
        elif self.marks >= 70:
            return "B"
        elif self.marks >= 60:
            return "C"
        else:
            return "F"

#step 7 - get_db() - one session per request
#open a session, gives it to the endpoint, always close it, replace load_data/save_data functions
def get_db():
    db=Sessionlocal() #open the session
    try:
        yield db #pause the session until get respones/task complete
    finally:
        db.close() #close the db_session
    
#step 8 - create Firstapi app
app = FastAPI()    
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)
    
#step 9 - Get one record/student_record
#Depends(get_db): before running this endpoint,run get_db() function
@app.get("/student/{student_id}", response_model=StudentResponse, tags=["GET ROUTE"])
def get_one(student_id:str = Path(...), db:Session = Depends(get_db)):
    student = db.get(StudentDB, student_id)
    if student == None:
        raise HTTPException(status_code=404, detail=f"Student:{student_id} is not found")
    return student

#step 10 - Add
@app.post("/create", response_model=StudentResponse, status_code=201, tags=["POST"])
def createStudent(student: StudentCreate, db:Session = Depends(get_db)):
    if db.get(StudentDB, student.id):
        raise HTTPException(status_code=400, detail=f"Student:'{student.id}' is already exists")
    
    new_student=StudentDB(**student.model_dump())
    db.add(new_student)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Email:'{student.email}' already exists")
    
    db.refresh(new_student)
    return new_student

#step 11 - Put
@app.put("/update/{student_id}", tags=["PUT"])
def update_Student(student:StudentUpdate, student_id: str=Path(...), db:Session=Depends(get_db)):
    student_update=db.get(StudentDB, student_id)
    if student_update is None:
        raise HTTPException(status_code=404, detail=f"Student:'{student_id}' does not exists")
    
    changes = student.model_dump(exclude_unset=True)
    
    for key,value in changes.items():
        setattr(student_update, key, value)
    
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Email:'{student.email}' already exists")
    
    db.refresh(student_update)
    return student_update

#step 12 - Delete
@app.delete("/delete/{student_id}", tags=["DELETE"])
def deleteStudent(student_id: str=Path(...), db:Session=Depends(get_db)):
    student = db.get(StudentDB, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail=f"Student:'{student_id}' does not found")
    
    db.delete(student)
    db.commit()
    return{"Message":f"student delete sucessfully"}

#step 13 - Get all student (filter,sort,paginate)
SORT_FIELDS=["marks", "age", "name"]
SORT_ORDER=["asc","desc"]    

@app.get("/student", tags=["GET ROUTE"])
def get_all(
    course: str | None = Query(None, description="show only students in this course", examples=["python"]),
    sort_by: str | None = Query(None, description="short by name, marks, age"),
    order: str = Query("asc", description="asc or desc"),
    page: int =  Query(1, ge=1, description="which page you want to (start from 1)"),
    limit:int =Query(2, ge=1, le=100, description="how many students on one page (1 to 100)"),
    db:Session = Depends(get_db)
):
    if sort_by is not None and sort_by not in SORT_FIELDS:
        raise HTTPException(status_code=400, detail=f"Invalid sort_by '{sort_by}', Chose from '{SORT_FIELDS}'")
    
    if order not in SORT_ORDER:
        raise HTTPException(status_code=400, detail=f"Invalid order '{order}', Chose from '{SORT_ORDER}'")
    
    query = db.query(StudentDB)
    
    #get all student
    if course:
        query = query.filter(func.lower(StudentDB.course) == course.lower())
    
    total_student=query.count()
    
    #sort student
    if sort_by:
        column = getattr(StudentDB, sort_by)
        
        if order == "desc":
            query = query.order_by(column.desc())
        else:
            query = query.order_by(column.asc())
    else:
        query = query.order_by(StudentDB.id)
    
    #paginate
    start = (page - 1) * limit
    students = query.offset(start).limit(limit).all()
    
    return{
        "page":page,
        "limit":limit,
        "total_student":total_student,
        "students":students
    }
    
    
    
    
    
    
