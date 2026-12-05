from ..database import SessionLocal
from ..db_models import Users


# Validates an API key received as a URL path ("Query") param
# Default: returns Boolean True/False. Set to False to 
# return a string status value instead
def validate_api_key(apikey: str, return_str=False):
    db = SessionLocal()
    result = db.query(Users).filter(Users.api_key == apikey).first()
    db.close()
    
    # Returns false on user record not found or is not yet activated
    # Returns true if apikey is found AND active state
    match return_str:
        case False:
            if (result is None) or (result.active == False):
                return False
            elif (result is not None) and (result.active == True):
                return True
        case True:
            if (result is None):
                return "not found"
            elif (result is not None) and (result.active == False):
                return "not activated"
            elif (result is not None) and (result.active == True):
                return "active"