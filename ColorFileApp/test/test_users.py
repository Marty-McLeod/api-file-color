from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from fastapi import status
import pytest

from ..database import Base
from ..main import(
    app, get_db
)
from ..db_models import Users
from ..utils.string_data import TEST_MESSAGE


TEST_DATABASE_URL = "sqlite:///./testdb.db"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={ "check_same_thread": False},
    poolclass = StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base.metadata.create_all(bind=engine)

# 
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# def override_activate_api_key():
#     return { "username": "codingwithrobytest", "id": 1, "user_role": "admin" }


app.dependency_overrides[get_db] = override_get_db
# app.dependency_overrides[create_user_and_key] = override_create_user_and_key
# app.dependency_oveerides[activate_api_key] = override_activate_api_key
# app.dependency_oveerides[activate_api_key] = override_activate_api_key

client = TestClient(app)

# test functions
@pytest.fixture
def test_user(active: bool = False):
    user = Users(
        email  = "testuser@email.com",
        auth_level = "user",
        api_key = "9988BBAA",
        active = active
    )
    
    db = TestingSessionLocal()
    db.add(user)
    db.commit()
    
    # yield user  # yield user object to calling function, return and run
    # with engine.connect() as connection:
    #     connection.execute(text("DELETE FROM users;"))


# ==== GET endpoints ====
def test_read_test():
    response = client.get("/message")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == { "message": TEST_MESSAGE }
    
def test_create_user_and_key(test_user):
    pass
    # response = client.get("/get-api-key")
    # assert response.status_code == status.HTTP_200_OK
    # assert response.json() == [{
    #     "email": "testuser@email.com",
    #     "auth_level": "user",
    #     "api_key": "9988BBAA",
    #     "active": False 
    #     }]
    
    
# def test_read_all_authenticated():
#     response = client.get("/")
#     assert response.status_code == status.HTTP_200_OK
    

    