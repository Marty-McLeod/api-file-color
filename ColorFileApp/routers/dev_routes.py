'''
Contains development test endpoints, registed in the app router
only in development (APP_ENV .env variable value)
'''
from fastapi import APIRouter, Request
from models import EmailMessage

import resend
from resend.exceptions import ResendError

from auth.api_key import EMAIL_FROM_FIELD
from fastapi import HTTPException, status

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