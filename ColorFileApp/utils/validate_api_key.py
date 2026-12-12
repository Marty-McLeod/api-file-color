from ..db_models import Users
from sqlalchemy import func


# Validates an API key received as a URL path ("Query") param
# Default: returns Boolean True/False. Set to False to 
# return a string status value instead
# Note: Users records *should* have api_key w/ lower case, but
# the func.lower() method makes the filter case-insensitive
def validate_api_key(db, apikey: str, return_str=False):
    result = db.query(Users).filter(func.lower(Users.api_key) == apikey).first()
    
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