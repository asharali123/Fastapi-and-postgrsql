import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, text, String, Integer
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

#step 1 - get url
DATABASE_URL = os.getenv("DATABASE_URL")
print(DATABASE_URL)

#step 2 - Engine = The road of database
engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    version=conn.execute(text("SELECT version()")).scalar()
    print(f"connected to {version.split(",")[0]}")
    
# .all() - every row
# .first() - only the first row
# .scalar() - only the first value of the first row 

# DeclarativeBase -> Sqlalchemy parent class that give us "table powers"
# we make OUR OWN Base once, only ever table inherits from items
# Like Pydantic: BaseModel give validations
# Base: Gives table powers

class Base(DeclarativeBase):
    pass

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

#step 4 -> Create a session one visit, open do work, close
Sessionlocal = sessionmaker(bind=engine)
db=Sessionlocal()

#Add first record
if db.get(StudentDB, "S001") is None:
    db.add(StudentDB(
        id="S001",
        name= "Aarav Sharma",
        age= 26,
        marks= 100,
        course= "Fastapi",
        email= "aarav1234@example.com"
    ))
    db.commit()
    print("sucess")
    
#Retrive record
for item in db.query(StudentDB).all():
    print(f"{item.id}\n{item.name}\n{item.age}\n{item.course}\n{item.marks}\n{item.email}")

#Updata record   
student = db.get(StudentDB, "S001");
student.marks=85
db.commit()
print(student.name)
print(student.marks)

    