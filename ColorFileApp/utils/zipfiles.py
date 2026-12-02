import os
import zipfile
import io
from pathlib import Path



# Takes a list of file path/name strings and zips the files in
# order to be returned from an endpoint as a file upload request
# response
def zipfiles(filenames: list, zipfile_name = "files.zip"):
   # Create a bytes buffer in memory (avoids storing file on disk)
    zip_buffer = io.BytesIO()
    zip = zipfile.ZipFile(zip_buffer, "w")
    
    for filepath in filenames:
        # Split file path & name strings
        filedir, fname, = os.path.split(filepath)
        
        # Get the file located at path w/ file name
        # and write the file to the ZIP archive with same name
        zip.write(filepath, fname)
        
    # Close to ensure all files are written            
    zip.close()
    
    return zip_buffer.getvalue()