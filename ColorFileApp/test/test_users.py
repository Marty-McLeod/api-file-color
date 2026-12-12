from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from fastapi import (
    status, Path, Response
)

import pytest


import logging, json
from pathlib import Path

from ..database import Base
from ..main import(
    app, get_db
)

from ..db_models import Users
from ..data.string_data import TEST_MESSAGE
# ==== TEST CONSTANTS ====
from .data_for_test import (
    OPTIONS_DICT_DUPLICATE_TRUE, OPTIONS_DICT_SINGLE,
    OPTIONS_DICT_TWO, TESTFILE_1, TESTFILE_2
    
)
from ..utils.random import random_email, randomword
from ..utils.file_functions import load_dict_from_json
from ..config import get_settings


SQLALCHEMY_DATABASE_URL = "sqlite:///./ColorFileApp/test/testdb.db"


engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={ "check_same_thread": False},
    poolclass = StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base.metadata.create_all(bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
# app.dependency_overrides[create_user_and_key] = override_create_user_and_key

settings = get_settings()

if settings.dev_mode:  
    # ==== Middleware for logging or deubgging purposes ====
    # Enable the FastAPI logger for debugging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)    
    print(">>> DEV MODE TestCLient()<<<")
    
    # async def log_requests(self, request: Request, call_next):
    #     logger.info(f"Request: {request.method} {request.url}")
    #     body = await request.body()
    #     if body:
    #         logger.info(f"Body: {body.decode()}")
    #     response = await call_next(request)
    #     logger.info(f"Response status: {response.status_code}")
    #     return response

    # @app.middleware("http")
    # class LoggingMiddleware(BaseHTTPMiddleware):
    #     async def dispatch(self, request: Request, call_next):
    #         logger.info(f"Request: {request.method} {request.url}")
    #     # if request.method in ["POST", "PUT"]: # // optionally, execute only for POST or PUT
    #         body = await request.body()
    #         if body:
    #             logger.info(f"Body: {body.decode()}")
    #         response = await call_next(request)
    #         logger.info(f"Response status: {response.status_code}")
    #         return response

    # app.add_middleware(LoggingMiddleware)
class BodyLoggingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        body_chunks = []

        async def receive_wrapper():
            message = await receive()
            if message["type"] == "http.request":
                body_chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    full_body = b"".join(body_chunks)
                    print(f"ASGI Logged Body: {full_body.decode('utf-8', errors='replace')}")
            return message

        await self.app(scope, receive_wrapper, send)

app.add_middleware(BodyLoggingMiddleware)

 

client = TestClient(app)

# ========================


# ==== TEST FIXTURES ====

# Creats a test User record (inactive API key, by default) in the test DB
@pytest.fixture(scope="function", params=[False])
def test_user(request):
    # user = Users(
    #     email  = random_email(),
    #     auth_level = "user",
    #     api_key = randomword(8),
    #     active = active
    # )
    user = Users(
        email  = "jane_doe@yahoo.com",
        auth_level = "user",
        api_key = "a1b2c3d4",
        active = request.param
    )
    
    db = TestingSessionLocal()
    db.add(user)
    db.commit()
    
    yield user  # yield user object to calling function, return and run
    with engine.connect() as connection:
        connection.execute(text("DELETE FROM users;"))
        # connection.execute(text("ALTER SEQUENCE users_id_seq RESTART WITH 1"))
        connection.commit()


# ===================================================================
# ==== GET endpoints ====

# Test the "hello world" endpoint
def test_read_test():
    response = client.get("/message")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == { "message": TEST_MESSAGE }


# Test API key activation (i.e., clicking link to the endpoint, with the
# API key as a URL query parameter)
@pytest.mark.parametrize("test_user", [True], indirect=True)
def test_activate_api_key(test_user):
    user_key = test_user.api_key
    
    response = client.get("/activate", params={ "apikey": f"{user_key}"})
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "message": f"User {test_user.email} API key {user_key} now active for use."
    }


# Test api key check endpoint
@pytest.mark.parametrize("test_user", [True], indirect=True)
def test_check_api_key_active(test_user):
    user_key = test_user.api_key
    
    response = client.get("/check-apikey", params={"apikey": user_key })
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "message": f"API key is active",
        "api_key": user_key
    }


@pytest.mark.parametrize("test_user", [False], indirect=True)
def test_check_api_key_inactive(test_user):
    user_key = test_user.api_key
        
    response = client.get("/check-apikey", params={"apikey": user_key })
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "message": f"API key is not activated",
        "api_key": user_key
    }
    
    
def test_check_api_key_not_found(test_user):
    user_key = "00000000"
    
    response = client.get("/check-apikey", params={"apikey": user_key })
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "message": f"API key is not found",
        "api_key": user_key
    }

# ===================================================================
# ==== POST endpoints ====

# Test creating a user record w/inactive api key in the test DB
# User records are deleted after function runs (in the test fixture)
def test_create_user_and_key(test_user, capsys):
    email = test_user.email  
    
    response = client.post("/get-apikey", json={"email": email})
    assert response.status_code == status.HTTP_200_OK

    # out, err = capsys.readouterr()
    # print("out:", out)
    # print("err:", err)
    
    assert response.json() == {
        "message": f"User {email} created.",
        "email_status": "Email sent!"
        }
            

# Test the options upload feature endpoint using the full color code options payload
# (all color code option objects included when sent in the request body)
def test_receive_file_options_full_json():
    # Load full options array of objects from .jsonm file, return only the
    # "options": [{..}, {..}] array
    path = Path(__file__).parent / "../data/options_array.json"
    options_key = "options"
    
    # Parse JSON as Python array of objects to list of dicts
    options_json_list = load_dict_from_json(path, options_key)
    
    # Create Python dict with parsed optios to be passed to the test endpoint
    options_dicts = { f"{options_key}": options_json_list }
    
    # Execute test client POST request w/ JSON data (Python format)
    response = client.post("/upload/options", json=options_dicts)

    # Test for a successful HTTP response and body response w/ the POSTed options data,
    # formatted in Python dict format
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == { "received": { "options_payload": { **options_dicts } } }
    

# Identical test but with only a subset of color code option objects included
def test_receive_file_options_reduced_json():
    # Created a simplified options list of dicts using only a few option objects
    # options_dicts = { "options": [ { "hex_rgb": True }, { "lightdark_hex": False, "mode": "lighten", "percent": 10 } ] }
    
    response = client.post("/upload/options", json=OPTIONS_DICT_TWO) 
    
    # Test for a successful HTTP response and body response w/ the POSTed options data,
    # formatted in Python dict format
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == { "received": { "options_payload": { **OPTIONS_DICT_TWO } } }
    

# Test to verify that the request fails if color code options are not unique in the options
# JSON sent
def test_receive_file_options_duplicated_object():
    # Created a simplified JSON string using only a few option objects, but with one duplicated
    # options_dicts = { "options": [ { "hex_rgb": True }, { "hex_rgb": True } ] }
    
    response = client.post("/upload/options", json=OPTIONS_DICT_DUPLICATE_TRUE)
    
    # Test for an UNSUCCESSFUL HTTP response and body response w/ the POSTed options data,
    # formatted in Python dict format
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    
    # Rather than check each specific option dict returned in the response, just check for the
    # general error message type using part of the string
    msg_str = response.json()["detail"][0]["msg"]
    assert "Value error, duplicate key-value objects not allowed" in msg_str
    


# == /upload/files endpoing testing

# Test to verify we can send JSON options + 1 or more file for color code processing, in
# addition to testing w/ or without an active API key query param supplied

# Tests uploading a single file + active API key + options JSON
@pytest.mark.parametrize("test_user", [True], indirect=True)
def test_upload_multiple_files_single(test_user, capsys):
    # Create an active user/API key
    user = test_user
    path = Path(__file__).parent / TESTFILE_2
    
    files = [("files", open(path, "rb"))]

    
    # options_dicts = { "options": [ { "hex_rgb": True }, { "lightdark_hex": False, "mode": "lighten", "percent": 10 } ] }  
    
    json_options_dicts = json.dumps(OPTIONS_DICT_TWO)
    
    response = client.post("/upload/files", 
            params={ "apikey": user.api_key }, 
            data={ "options_payload": json_options_dicts },
            files=files
            )


    # out, err = capsys.readouterr()
    # print("out:", out)
    # print("err:", err)
        
    # Assert a valid request, response type is with zip files
    assert response.status_code == status.HTTP_200_OK
    # NOTE! Attempting to check the contents of the response causes a decoding error,
    # so these are commented out at the moment
    # assert response.json()["media_type"] in response.json()
    # assert response.jsion()["media_type"] == "application/x-zip-compressed"
