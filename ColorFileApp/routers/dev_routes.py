'''
Contains development test endpoints, registed in the app router
only in development (APP_ENV .env variable value)
'''
from fastapi import (
    FastAPI, APIRouter, File, UploadFile, 
    status, HTTPException, Request, Form, 
    status, Depends, Path, Query,
    Response
)

from ..models import EmailMessage, PayloadWrapperListType
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from typing import Annotated

import os, shutil
from datetime import datetime
import pathlib as plb
import random, json

import resend
from resend.exceptions import ResendError

from ..auth.api_key import EMAIL_FROM_FIELD
from ..main import (
    doc_validator, UPLOAD_DIR, OUTPUT_DIR, COLOR_NAME_DICT,
    ZIPFILE_NAME, db_dependency
)

from ..file_processing import file_color_processor
from ..utils.format_options import format_options
from ..utils.file_functions import (
    append_log_files, cleanup_files, zipfiles
)
from ..utils.validate_api_key import validate_api_key

import logging



router = APIRouter(tags=["dev"])


# Sends a test email filled with parameters from payload
@router.post("/send")
def send_email(email_payload: EmailMessage):
    resend_status = ""
    
    email_params: resend.Emails.SendParams = {    
        "from": EMAIL_FROM_FIELD,
        "to": email_payload.to,
        "subject": email_payload.subject,
        "html": email_payload.html
    }

    try:
        smtp_response = resend.Emails.send(email_params)
        resend_status = "Email sent!"
    except ResendError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=error.message)
        
    return(
        {
            "email_status": resend_status,
        }
    )
    

# Checks that the Resend email SMTP functionality is working
@router.get("/email-test")
def send_email():
    resend_status = ""
    
    test_params: resend.Emails.SendParams = {
        "from": "Acme <onboarding@resend.dev>",
        "to": ["delivered@resend.dev"],
        "subject": "Hello world",
        "html": "<strong>it works!</strong>",
    }
    
    try:
        email = resend.Emails.send(test_params)
        resend_status = "Email sent"
    except ResendError as error:
        resend_status = error.message
        
    return(
        {
            "email_status": resend_status
        }
    )
    
    

# Accepts a request with supplied data in the body:
# 1. Stringified JSON structure 'options' containing user options for color functions
# 2. A file containing text w/ color codes to be affected by the functions
@router.post("/upload/file")
async def upload_single_file(
    db: db_dependency,
    apikey: Annotated[str, Query(min_length=8, max_length=8, to_lower=True)],
    options_payload: str = Form(...), file: UploadFile = File(...)
    ):
    """
    Uploads color task options (JSON object) and a single file, along with an API key.
    The API key and is validated as both correct and active. The uploaded file is 
    validated as the correct type and that its content is accessible.
    
    NOTE!: JSON cannot be sent alongside a file/files in the body as the FastAPI uses the
    standard HTTP form structure. There are work-arounds, including here where the JSON
    object is stringified (converted to a single string) on the client side, then sent as
    form data to be extracted here. 
    
    The Pydantic model 'Options' is still used to validate data,
    just that it is no longer immediately done.
    """
    # Validate API key; return a failure response if 'false' (inactive or does not exist)
    try:
        validate_api_key(db, apikey, return_str=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"API key {apikey} inactive or incorrect."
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
    
    # Get the model jump (Python dict conversion) of the JSON received
    options_array = json_options_payload.model_dump()
    
    # logger.info("options_valid:", str(options_dict))
    # Format the options array (now an array of Python dicts after Pydantic validation)
    # as a single dict with with nested dicts for the larger option options
    options_dict = format_options(options_array["options"])
    
    # Validate the file sent via the body of the request
    if file:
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
    file_ext = plb.Path(file.filename).suffix # NOTE: Includes '.'!
    file_prefix = file.filename[:-4]
    
    # unique_filename = f"{uuid.uuid4()}{file_ext}"
    temp_filename = f"{file_prefix}{format(random.randrange(9999), "04d")}{file_ext}"
    # output_filename = f"{file_prefix}_output{file_ext}"
    output_filename = f"{file_prefix}{file_ext}"
        
    file_path = UPLOAD_DIR / temp_filename
    output_filepath = OUTPUT_DIR / output_filename
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail = f"Failed to save file: {str(e)}"
        )
        
    # Call color functions as needed; iterate through options object
    # & determine tasks needed
    logfile_path = f"{OUTPUT_DIR}/{file_prefix}_logfile.txt"
    
    # logger.info("logfile_path:", logfile_path)
    # logger.info("output_filename:", output_filename)
    # Calls the top color processing function for the following parameters:
    # target filename: the original filename received, file_path: current file (source) file location/name,
    # JSON options object (dictionary), path to create a logfile/name
    
    file_color_processor(output_filepath, file_path, options_dict, logfile_path, white_filename="", black_filename="", color_name_dict=COLOR_NAME_DICT)
    
    # Delete the source file
    try:
        os.remove(file_path)
    except:
        raise FileNotFoundError(f"{file_path} was not found when deleting temp file.")
    
    # Consolidate all log files into one
    # logs_all_path = append_log_files(logfile_paths, OUTPUT_DIR)
    
    # Set all output files in a file path list for zipping
    output_filepaths = [output_filepath, logfile_path]
    
    # zip files
    zip_out = zipfiles(output_filepaths, f"{ZIPFILE_NAME}")
    
    # Delete all temp & output files in the output directory
    cleanup_files(OUTPUT_DIR)
    
    # Return a response of type application (zip file) & attachment
    return Response(
        zip_out, 
        media_type="application/x-zip-compressed",
        headers={ "Content-Disposition": f"attachment; filename=c{ZIPFILE_NAME}" }
    )