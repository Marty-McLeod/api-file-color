# Contains test strings, constants, etc. used within the Pytest
# TestClient() test functions or test fixtures
from pathlib import Path
from ..utils.file_functions import load_dict_from_json

# Establishes path to JSON data file to be loaded
root_path = Path(__file__).parent 
json_path = root_path / "../data/options_array.json"
file_path = root_path / "../test"

# Test text file names are defined here (these should be located in the
# same /test folder)
TESTFILE_1 = "hello_world.txt" # Contains 'hello world' message/etc.
TESTFILE_2 = "test_css.txt" # Contains real test / CSS code
# TESTFILE_3 = (TBD)
# TESTFILE_4 = (TBD)
# TESTFILE_5 = (TBD)

# Python dicts to be used for the endpoint (POST) testing as the JSON
# payload
# NOTE: For the full options JSON array of objects, this is loaded from the
# /data/options_array.json file as a Python list of dicts within the test
# file
OPTIONS_DICT_ONE = { "options": [ { "hex_rgb": True }] }

OPTIONS_DICT_TWO = { "options": [ 
    { "hex_rgb": True }, 
    { "lightdark_hex": False, "mode": "lighten", "percent": 10 }
]}

OPTIONS_DICT_DUPLICATE_TRUE = {
    "options": [ 
        {"hex_rgb": True}, {"hex_rgb": True} 
]}

OPTIONS_DICT_DUPLICATE_TRUEFALSE  = {
    "options": [ 
        {"hex_rgb": True}, {"hex_rgb": False} 
]}

# 
OPTIONS_DICT_FULL = { "options": load_dict_from_json(json_path, "options") }
OPTIONS_DICT_EMPTY_LIST = { "options": [] }
OPTIONS_DICT_EMPTY_DICT = { "options": [{ }] }
OPTIONS_DICT_BAD = { "options": [
    { "hex_hex": True }
]}

    
