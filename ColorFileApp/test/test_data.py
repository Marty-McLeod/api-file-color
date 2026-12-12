# Contains test strings, constants, etc. used within the Pytest
# TestClient() test functions or test fixtures

# Test text file names are defined here (these should be located in the
# same /test folder)
TESTFILE_1 = "testfile_a.txt" # Contains real test / CSS code
TESTFILE_2 = "testfile_b.txt" # Contains 'hello world' message/etc.
# TESTFILE_3 = (TBD)
# TESTFILE_4 = (TBD)
# TESTFILE_5 = (TBD)

# Python dicts to be used for the endpoint (POST) testing as the JSON
# payload
# NOTE: For the full options JSON array of objects, this is loaded from the
# /data/options_array.json file as a Python list of dicts within the test
# file
OPTIONS_DICT_SINGLE = { "options": [ { "hex_rgb": True }] }

OPTIONS_DICT_TWO = { "options": [ 
    { "hex_rgb": True }, 
    { "lightdark_hex": False, "mode": "lighten", "percent": 10 }
]}

OPTIONS_DICT_DUPLICATE_TRUE = {
    "options": [ 
        {"hex_rgb": True}, {"hex_rgb": True} 
]}

