import os
import zipfile
import io


# Takes a list of file path/name strings and zips the files in
# order to be returned from an endpoint as a file upload request
# response
def zipfiles(filenames: list, zipfile_name = "files.zip"):
    s = io.BytesIO()
    zip = zipfile.ZipFile(s, "w")
    
    for filepath in filenames:
        # Split file path & name strings
        filedir, fname, = os.path.split(filepath)
        
        # Write the file located at path w/ file name
        zip.write(filedir, fname)
        
    # Close to ensure all files are written            
    zip.close()
    
    return s.getvalue()