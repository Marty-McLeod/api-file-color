'''
Formats the options array (JSON array of objects) into a "flatter"
dict structure in order to better accomodate file processing.

Changes this: 
    { "options": [{"hex_rgb": true}, ..., {"lightdark_hex": true, ...} ] }
  into this:
    "options": { "hex_rgb": true, ..., "lightdark_hex": { "active": true, ...} }
'''
def format_options(options: list):
    # Formats and appends existing objects (dicts) in an array to a single 
    # consolidated dict with nested dicts where they are larger than 1 key-value
    # pair
    options_dict = {}
    for obj in options:
        if len(obj) == 1:
            options_dict |= obj
        else:
            # Extracts the first key (as a parent key for the new dict)
            # and replaces it with "active" key
            k_list = list(obj.keys())
            k_func = k_list[0]
            k_list[0] = "active"
            options_dict |=   { k_func: dict( zip(k_list, list(obj.values()) ) ) }
            
    return options_dict