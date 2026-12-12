import random, string

def randomword(length):
    letters = string.ascii_letters_lowercase
    return ''.join( random.choice(letters) for i in range(length) )


# Generates an email address with random strings & (otional) numbers
# Default is 8 char. length address with no digits
def random_email(length: int = 8, digits: bool = False):
    email_prefix = randomword(length)
    domain = randomword(6)
    tld = randomword(3)
    
    return f"{email_prefix}@{domain}.{tld}"