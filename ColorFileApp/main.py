from fastapi import (
    FastAPI, File, UploadFile, 
    HTTPException, Request, Form, 
    status, Depends, Path, Query, Body
)

from fastapi.responses import JSONResponse, FileResponse, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from pydantic import ValidationError
from typing import Annotated
import shutil

from dotenv import load_dotenv
from .config import get_settings

import resend
from resend.exceptions import ResendError
import pathlib as plb
import random, json, os, logging

from .validators import DocumentValidator
from .models import  PayloadWrapperListType, EmailMessage, EmailAddress

from .file_processing import file_color_processor
from .utils.file_functions import (
    load_dict_from_json, zipfiles,
    cleanup_files, append_log_files
)

from .utils.validate_api_key import validate_api_key
from .utils.validate_email import validate_email_address
from .utils.format_options import format_options
from .data.string_data import TEST_MESSAGE

from . import db_models
from .db_models import Users
from .database import engine, SessionLocal, Base
from sqlalchemy.orm import Session
from .auth.api_key import (
    generate_api_key, EMAIL_BODY_HTML, 
    ACTIVATION_URL_HTTP, EMAIL_FROM_FIELD,
    TEST_ACTIVATION_URL_HTTP, EMAIL_SUBJECT
)


# Create DB using record object models specified
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

            
db_dependency = Annotated[Session, Depends(get_db)]
# user_dependency = Annotated[Session, Depends(get_current_user)] # for use with from .auth import get_current_user


"""
CLI curl commands:

curl http://127.0.0.1:8000/api/upload/single -F file=@./test.txt

curl -d @data.json http://127.0.0.1:8000/api/upload/single
   -H "Content-Type: application/json"
   -d '{"productId": 123456, "quantity": 100}' 
   
   
"""
"""
 NOTE: To log HTTP request/response messages, run this in the terminal:
 > uvicorn main:app --reload --log-level debug

"""

# Create our upload & output directories
UPLOAD_DIR = plb.Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

OUTPUT_DIR = plb.Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Zip file name for multi-file response
ZIPFILE_NAME = "colorfile.zip"

# Initially load the color names JSON file as a dict:
# Assumes it is loaded in the same directory
try:
    COLOR_NAME_DICT # type: ignore
except NameError:
    COLOR_NAME_DICT = load_dict_from_json("color_names.json")
    

# Create validator instance
doc_validator = DocumentValidator(max_size=25 * 1024 * 1024)  # 25MB limit

# ==========================================================
# Environment file conig. values loaded here, via Pydantic settings
# class values
settings = get_settings()

# Configures the FastAPI router/routers, based on dev/prod. mode
app = FastAPI(
    root_path="/api",
    title="FastAPI file upload API",
    # Dev mode-only items here
    docs_url="/docs" if settings.dev_mode else None,
    redoc_url="/redocs" if settings.dev_mode else None,
    openapi_url="/openapi.json" if settings.dev_mode else None
)


# Dev-only routes, used for testing
if settings.dev_mode:
    # ==== Middleware for logging or deubgging purposes ====
    # Enable the FastAPI logger for debugging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)    
    print(">>> DEV MODE <<<")
    
if settings.dev_mode:    
    from .routers.dev_routes import router as dev_router
    app.include_router(dev_router)

        # async def log_requests(self, request: Request, call_next):
        #     logger.info(f"Request: {request.method} {request.url}")
        #     body = await request.body()
        #     if body:
        #         logger.info(f"Body: {body.decode()}")
        #     response = await call_next(request)
        #     logger.info(f"Response status: {response.status_code}")
        #     return response

    # @app.middleware("http")
    class LoggingMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            logger.info(f"Request: {request.method} {request.url}")
            body = await request.body()
            if body:
                logger.info(f"Body: {body.decode()}")
            response = await call_next(request)
            logger.info(f"Response status: {response.status_code}")
            return response

    app.add_middleware(LoggingMiddleware)

# - Configurations for using the Resend service to send emails
# resend.api_key = os.getenv("RESEND_API_KEY")
# print(">> Settings:", settings)
resend.api_key = settings.resend_api_key


origins = ["http://localhost:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========================
# ==== GET endpoints ====
    
    
# Returns a "hello world" type message to verify the endpoint can
# be reached & API is functional
@app.get("/message")
def read_test():
    return { "message": TEST_MESSAGE }


@app.get("/activate")
async def activate_api_key(
    db: db_dependency, 
    apikey: Annotated[str, Query(min_length=8, max_length=8, to_lower=True)]):
    
    # Check for existing record with the API key record
    user_model = db.query(Users).filter(Users.api_key == apikey).first()
    
    # If no User record exists, return an error
    if user_model is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="User not found with this API key."
        )
    # If User record exist but is already active, return error
    if user_model.active == True:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="API key is already active.")

    user_model.active = True
    db.add(user_model)
    db.commit()
    
    return {
        "message": f"User {user_model.email} API key {apikey} now active for use."
    }


# API key test path: append URL with ?apikey=<key> to verify valid key
# and/or is in DB
@app.get("/check-apikey")
async def check_api_key(
    db: db_dependency,
    apikey: Annotated[str, Query(min_length=8, max_length=8, to_lower=True)]
    ):
    
    # result = db.query(Users).filter(Users.api_key == apikey).first()
    # # result = db.query(Users)
    key_status = validate_api_key(db, apikey, return_str=True)
                                  
    return{
        "message": f"API key is {key_status}",
        "api_key": apikey
    }
    

# ========================
# ==== POST endpoints ====

# Generate a user record + API key and send email w/ activation link
@app.post("/get-apikey")
async def create_user_and_key(db: db_dependency, email_address: EmailAddress):
    resend_status = ""
    
    # validate the email address string as being acceptable with
    # characters expected. Raise HTTP error if invalid
    if not validate_email_address(email_address.email):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=f"Email address '{email_address.email}' has bad characters or format."
                            )
    
    # Generate a simple API key and verify not alredy in User DB
    # if it exists, generate another key & repeat
    check = True
    while check:
        new_key = generate_api_key(8)
        check = validate_api_key(db, new_key)
    
    # Create new user record in the DB from body parameters
    user_model = Users(
        email = email_address.email, 
        auth_level = "user",
        api_key = new_key,
        active = False
    )
    
    # Check for existing user record based on email address.
    # Existing record: update the API key (allows replacing a lost key)
    # New record: save new user to DB
    record = db.query(Users).filter(Users.email == user_model.email).first()
    
    if record is not None:
        record.api_key = user_model.api_key
        db.add(record)
    else:
        db.add(user_model)
    
    db.commit()
          
    # Send a notification email & link for activation
    email_params: resend.Emails.SendParams = {    
        "from": EMAIL_FROM_FIELD,
        "to": email_address.email,
        "subject": EMAIL_SUBJECT,
        "html": EMAIL_BODY_HTML.format(apikey=f"{new_key}", 
                                       activation_url=f"{TEST_ACTIVATION_URL_HTTP}"
                                       )
    }
    
    try:
        smtp_response = resend.Emails.send(email_params)
        resend_status = "Email sent!"
    except ResendError as error:
        resend_status = error.message
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, 
                            detail=error.message)
        
    return(
        {   "message": f"User {user_model.email} created.",
            "email_status": resend_status,
        }
    )


# Receives a POST request with color options in body
@app.post("/upload/options")
async def receive_file_options(options_payload: PayloadWrapperListType):
    options_data = options_payload.model_dump()
    
    # print(">> options_data:", options_data)
    
    # Example of accessing a single dict in the validated data ( is in a list):
    # data = options_payload.options[0].hex_rgb
    
    return {
        "received": {
            "options_payload": options_payload,
        }
    }


# Accepts a request with supplied data in the body:
# 1. Stringified JSON structure 'options' containing user options for color functions
# 2. 1+ files containing text w/ color codes to be affected by the functions
@app.post("/upload/files")
async def upload_multiple_files(
    db: db_dependency,
    apikey: Annotated[str, Query(min_length=8, max_length=8, to_lower=True)],
    options_payload: str = Body(...), 
    files: list[UploadFile] = File(...)
    ):
    """
    Uploads color task options (JSON object) and multiple files.
    The uploaded files are validated as the correct type and that their content is accessible.
    
    NOTE!: JSON cannot be sent alongside a file/files in the body as the FastAPI uses the
    standard HTTP form structure. There are work-arounds, including here where the JSON
    object is stringified (converted to a single string) on the client side, then sent as
    form data to be extracted here. 
    
    The Pydantic model 'Options' is still used to validate data,
    just that it is no longer immediately done (i.e., as done in the function parameter call).
    """
    MAX_FILES = 5

    
    # Validate API key; return a failure response if 'false' (inactive or does not exist)
    try:
        validate_api_key(db, apikey, return_str=False)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"API key {apikey} inactive or incorrect."
        )
            
    # Check received file length. If not allowed, return HTTP exception
    if len(files) > MAX_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File count of {len(files)} exceeds limit of {MAX_FILES}."
        )
        
    # As the JSON options data is sent as a string, validate it (parsed) as JSON for the
    # Pydantic model, Options
    try:
        json_options_payload = PayloadWrapperListType.model_validate_json(options_payload)
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=jsonable_encoder(e.errors())
        )
    
    # Parse / serialize (stringify) the JSON payload as Python dict format(s)
    options_array = json_options_payload.model_dump()
    # print("**options_array:", options_array)
    

    # Format the options array (now an array of Python dicts after Pydantic validation)
    # as a single dict of multiple key-value pairs. Larger color option objects
    # are added within as nested dicts
    options_dict = format_options(options_array["options"])
    
    # Validate each file sent via the body of the request
    if files:
        for file in files:
            validation = await doc_validator.validate_file(file)

            # # Raise/return HTTP error if an error condition exists for the file. validation()
            # # supplies error messages which are returned to the client/user.
            if not validation["valid"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                            "message": f"File validation failed for '{file.filename}'", 
                            "errors": validation["errors"]
                            }
                )

    # # == Validation has passed ==
    # # Create unique temp filename to prevent conflicts
    file_exts = []
    file_prefixes = []
    temp_filenames = []
    output_filenames = []
    temp_file_paths = []
    logfile_paths = []
    output_file_paths = []
    
    for i, file in enumerate(files):
        file_exts.append(plb.Path(file.filename).suffix) # NOTE: Includes '.'!
        file_prefixes.append(file.filename[:-4])
        
        # unique_filename = f"{uuid.uuid4()}{file_ext}"
        # Create unique temporary filenames for processing work + target output filenames
        temp_filenames.append(f"{file_prefixes[i]}{format(random.randrange(9999), "04d")}{file_exts}")
        # output_filenames.append(f"{file_prefixes[i]}_output{file_exts}")
        output_filenames.append(f"{file_prefixes[i]}{file_exts}")
            
        temp_file_paths.append(UPLOAD_DIR / temp_filenames[i])
        output_file_paths.append(OUTPUT_DIR / output_filenames[i])
        
        # Save file to the local path for storage. Return HTTP error if this fails.
        try:
            with open(temp_file_paths[i], "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)   
        except Exception as e:
            raise HTTPException(
                status_code = status.HTTP_400_BAD_REQUEST,
                detail = f"Failed to save file '{files[i].filename}': {str(e)}"
            )
        
        logfile_paths.append(f"{OUTPUT_DIR}/{file_prefixes[i]}_logfile.txt")
    
        
    # Calls the top color processing function for the following parameters:
    # target filename: the original filename received, file_path: current file (source) file location/name,
    # JSON options object (dictionary), path to create a logfile/name
    for i, temp_file in enumerate(temp_file_paths):
        file_color_processor(output_file_paths[i], temp_file, options_dict, logfile_paths[i], \
            white_filename="", black_filename="", color_name_dict=COLOR_NAME_DICT)
    
        # Delete the source file
        try:
            os.remove(temp_file_paths[i])
        except:
            raise FileNotFoundError(f"{temp_file_paths[i]} was not found when deleting temp file.")
        
    # Consolidate all log files into one
    if len(logfile_paths) > 1:
        logs_all_path = append_log_files(logfile_paths, OUTPUT_DIR)
        # Append consolidated log file to output files path list for zipping
        output_file_paths.append(logs_all_path)
    else:
        # If only 1 file was processed, append the single log file's path
        # (the list will contain only one path)
        output_file_paths += logfile_paths   

    # zip files
    zip_out = zipfiles(output_file_paths, f"{ZIPFILE_NAME}")    

    # Delete all temp & output files in the output directory
    cleanup_files(OUTPUT_DIR)
    
    # Finally, respond with a response of type containing a .ZIP file containing the
    # output files + consolidated log file
    return Response(
        zip_out, 
        media_type="application/x-zip-compressed",
        headers={ "Content-Disposition": f"attachment; filename={ZIPFILE_NAME}" }
    )
    
    
# =============================================================
# test function for print() output capturing & use
@app.post("/example")
async def example_output(test_str: str = Body(..., embed=True)):
    
    print(f"== String is '{test_str}'")

    return {
         "message": f"Endpoint received string '{test_str}'"   
    }
    
    
def example_output():
    print("++++ EXAMPLE TEXT ++++")
