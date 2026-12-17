from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from fastapi import (
    status, Path
)
from string import Template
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
    OPTIONS_DICT_DUPLICATE_TRUE, OPTIONS_DICT_ONE,
    OPTIONS_DICT_TWO, OPTIONS_DICT_DUPLICATE_TRUEFALSE, 
    OPTIONS_DICT_FULL, OPTIONS_DICT_BAD, OPTIONS_DICT_EMPTY_LIST,
    OPTIONS_DICT_EMPTY_DICT,
    TESTFILE_1, TESTFILE_2
)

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
    print(">>DEV MODE TestCLient<<")
    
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
@pytest.fixture
def test_user(active, auth_level):
    auth_val = auth_level if auth_level else "user"
    
    user = Users(
        email  = "jane_doe@yahoo.com",
        auth_level = auth_val,
        api_key = "a1b2c3d4",
        active = active
    )
    
    db = TestingSessionLocal()
    db.add(user)
    db.commit()
    
    yield user  # yield user object to calling function, return and run
    with engine.connect() as connection:
        connection.execute(text("DELETE FROM users;"))
        # connection.execute(text("ALTER SEQUENCE users_id_seq RESTART WITH 1"))
        connection.commit()
        

# General purpose fixture to test for API key endpoint functionality
# Returns response body parameters & HTTP status code to be verified in 
# calling test function
@pytest.fixture
def get_check_apikey():
    def _check(a, b):
        return a + b
        # response = client.get(url, params=params)
        # response_body = response.json()
        
        # return { 
        #     "status_code": response.status_code,
        #     "message": response_body["message"],
        #     "api_key": response_body["api_key"]
        # }
    return _check

# ============================================================
# Helper functions
# ============================================================

# General purpose helper to test a given GET endpoint request
# Uses passed URL path (string) and returns HTTP status code + response
def get_endpoint(url, params={}):
    response = client.get(url, params=params)
    return response


def post_endpoint(url, params={}, json={}, data={}, files=[]):
    response = client.post(url, params=params, json=json, 
                          data=data, files=files)
    return response



# General purpose fixture to test a given POST endpoint request
# Uses passed URL path (string) and returns HTTP status code + response
# body (optional)
# @pytest.fixture(scope="function")
# def test_post(request):
#     get_response = client.post()


# ============================================================
# ========================  GET endpoints ====================

# Test the "hello world" endpoint
def test_read_test():
    # response = client.get("/message")
    response = get_endpoint("/message")
    
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == { "message": TEST_MESSAGE }


# Test API key activation (i.e., clicking link to the endpoint, with the
# API key as a URL query parameter)
#
# Tests for the folowing cases:
# - Inactive key to be activated
# - Active key, attempt to activate
# - Attempt to activate non-existent key in DB
# - Attempt to pass / activate keys that are too short & too long
@pytest.mark.parametrize(
    "active, auth_level, status_code, apikey, message, url", 
    [
        (False, "", 200, "", "User ${user_email} API key ${user_key} now active for use.", "/activate"),
        (True, "", 403,"", "API key is already active.", "/activate"),
        (True, "", 403, "00000000", "User not found with this API key.", "/activate"),
        (True, "", 422, "  ", 'string_too_short', "/activate"),
        (True, "", 422, "112233445566", 'string_too_long', "/activate"),
    ])
def test_activate_api_key(test_user, status_code, apikey, message, url):
   # If a dummy api key is supplied, use that instead of the default test value
    user_key = test_user.api_key if not apikey else apikey
    user_email = test_user.email
    
    response = get_endpoint(url=url, params={ "apikey": user_key })

    assert response.status_code == status_code
    
    if response.status_code == 200:
        assert response.json() == {
            "message": Template(message).substitute(
                user_email=user_email, user_key=user_key
            )
        }
    elif response.status_code == 422:
        assert response.json()["detail"][0]["type"] == message    
    elif response.status_code == 403:
        assert response.json()["detail"] == message
    else:
        assert False == "No matching status code defined for this"


# Test api key check endpoint for 5 cases:
# - key is active
# - key is not activated
# - not found in DB
# - API key string too short, too long
@pytest.mark.parametrize(
    "active, auth_level, status_code, apikey, message, url", 
    [
        (True, "", 200, "", "API key is active", "/check-apikey"),
        (False, "", 200,"", "API key is not activated", "/check-apikey"),
        (True, "", 200, "00000000", "API key is not found", "/check-apikey"),
        (True, "", 422, "  ", 'string_too_short', "/check-apikey"),
        (True, "", 422, "112233445566", 'string_too_long', "/check-apikey"),
    ])
def test_check_api_key(
    test_user, status_code, apikey, message, url
    ):
    # If a dummy api key is supplied, use that instead of the default test value
    user_key = test_user.api_key if not apikey else apikey
        
    response = get_endpoint(url, { "apikey": user_key })
       
    assert response.status_code == status_code
    if response.status_code == status.HTTP_200_OK:
        assert response.json() == {
            "message": message,
            "api_key": user_key
        }
    else:
        detail = response.json()["detail"]
        assert detail[0]["type"] == message


# ============================================================
# ======================== POST endpoints ====================

# Test creating a user record with a new API key in the test DB
# User records are deleted after function runs via the User test fixture
#
# "active, auth_level, status_code, apikey, message, url"
# Tests the following cases:
# - Default "user" level, inactive key, config with valid email address
# - Auth level is "user" and invalid email address
# - 
@pytest.mark.parametrize(
    "active, auth_level, status_code, email, message, url, resend_status",
    [
        (False, "", 200, "", "User ${email} created.", "/get-apikey", "Email sent!"),
        (False, "", 422, "lkja;ldkf_lkdd23", "Email address '${email}' has bad characters or format.", "/get-apikey", "")
    ])
def test_create_user_and_key(
    test_user, auth_level, status_code, email, message, url, resend_status, capsys
    ):
    # Use default test email address unless a custom one is passed
    email = test_user.email if not email else email

    # response = post_endpoint(url, json)
    response = post_endpoint(url, json={"email": email} )
    
    assert response.status_code == status_code
    # Check the response contents w/ good request
    if response.status_code == 200:
        assert response.json() == {   
            "message": Template(message).substitute(email=email),
            "email_status": resend_status
        }
    # For bad request, view detail (error type)
    elif response.status_code == 422:
        assert response.json()["detail"] == Template(message).substitute(email=email)

    # Handles an outgoing email error; asserts an error when the Resend status is
    # anything other than successful (i.e., per custom string below)
    elif response.status_code == 400:
        # Bad request caused by email sending failure
        detail = response.json()["detail"]
        assert detail[0]["type"] == "Email sent!"
        
        
    # out, err = capsys.readouterr()
    # print("out:", out)
    # print("err:", err)


# def test_create_user_and_key(test_user, capsys):
#     email = test_user.email  
    
#     response = client.post("/get-apikey", json={"email": email})
#     assert response.status_code == status.HTTP_200_OK

#     # out, err = capsys.readouterr()
#     # print("out:", out)
#     # print("err:", err)
    
#     assert response.json() == {
#         "message": f"User {email} created.",
#         "email_status": "Email sent!"
#         }
            

# Test the options upload feature endpoint using the full color code options payload
# (all color code option objects included when sent in the request body)
# 
@pytest.mark.parametrize(
    "status_code, options_dict, message, url",
    [
        (200, OPTIONS_DICT_FULL, "", "/upload/options"),
        (200, OPTIONS_DICT_ONE, "", "/upload/options"),
        (200, OPTIONS_DICT_TWO, "", "/upload/options"),
        (422, OPTIONS_DICT_DUPLICATE_TRUE, "Value error, duplicate component keys not allowed", "/upload/options"),
        (422, OPTIONS_DICT_DUPLICATE_TRUEFALSE, "Value error, duplicate component keys not allowed", "/upload/options"),
        (422, OPTIONS_DICT_BAD, "Value error, unknown key names", "/upload/options"),
        (422, OPTIONS_DICT_EMPTY_LIST, "List should have at least 1 item after validation", "/upload/options"),
        (422, OPTIONS_DICT_EMPTY_DICT, "Field required", "/upload/options")
    ]
)
def test_receive_file_options(status_code, options_dict, message, url):
    # Execute test client POST request w/ JSON data (Python format)
    response = post_endpoint(url=url, json=options_dict )

    # Test for a successful HTTP response and body response w/ the POSTed options data,
    # formatted in Python dict format
    assert response.status_code == status_code
    if response.status_code == 200:
        assert response.json() == { "received": { "options_payload": options_dict } }
    elif response.status_code == 422:
        assert message in response.json()["detail"][0]["msg"]


# def test_receive_file_options_full_json():
#     # Load full options array of objects from .jsonm file, return only the
#     # "options": [{..}, {..}] array
#     path = Path(__file__).parent / "../data/options_array.json"
#     options_key = "options"
    
#     # Parse JSON as Python array of objects to list of dicts
#     # options_dict = { f"{options_key}": load_dict_from_json(path, options_key) }
    
#     # Create Python dict with parsed optios to be passed to the test endpoint
#     # options_dicts = { f"{options_key}": options_json_list }
    
#     # Execute test client POST request w/ JSON data (Python format)
#     response = client.post("/upload/options", json=OPTIONS_DICT_FULL )

#     # Test for a successful HTTP response and body response w/ the POSTed options data,
#     # formatted in Python dict format
#     assert response.status_code == status.HTTP_200_OK
#     assert response.json() == { "received": { "options_payload": OPTIONS_DICT_FULL } }
    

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
