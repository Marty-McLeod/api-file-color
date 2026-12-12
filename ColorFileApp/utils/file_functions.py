import json
import os, io, zipfile
from pathlib import Path
import glob


# Open the color names file and loads as a dictionary object for reference use
# (Deserializes/parses JSON, returning a Python dict or other object types)
def load_dict_from_json(filename, dict_name=""):
    '''
    Given a filename, reads the file containing JSON structured data and returns 
    the single/main data data structure contained within parsed as a Python dictionary or
    similar equivalent. (i.e., an array of JSON objects to a list of Python dicts).
    
    Returns a single data structure is a key name is supplied. Else, all objects or
    other data structures in the file are returned
    
    Returns an error object of JSON is not valid or file not found.
    '''
    
    try:
        with open(filename, "r", encoding="utf-8") as file:
            data_py = json.load(file)
    except FileNotFoundError:
        return { "error": f"File '{filename}' not found." }
    except json.JSONDecodeError as e:
        return { "error": f"Invalid JSON format in '{filename}': {e}" }

    # Return dict or other data structure if key name is supplied; else, 
    # returns all contents (converted )
    if dict_name:
        return data_py[dict_name]
    else:
        return data_py


# Called for writing file processing data & errors to a log file
def write_log_file(logfile_namepath, data_object, source_filename="", style="", write_mode="a"):
    '''
    Saves matching status & error data to a log file.
    Accepts: 
    - filename_path: file name & path for log file created/appended.
    - data_object: dict containing status data and errors. Must contain keys: "changes", "lines", "skipped."
    - style: String indicating the type of text output format: JSON style (default) or a more user-friendly
      "text" format (Sentences only, not JSON objects).
    - write_mode: (default standard append/create new) allows changing the file write access mode
    '''
    with open(logfile_namepath, write_mode, newline="\n", encoding="utf-8") as file:
        # Start of logfile: name the current source file being logged
        title_string = f"{'===' * 3} Results for file '{source_filename}' {'===' * 3}"
        file.write(title_string + "\n\n")
        
        # Use a stylized output to the text file, as opposed to the default "dump" of the JSON status
        # report objects. This is a more user-friendly format.
        if style=='text':
            # Iterate of the nested record dicts (i.e., iterates over the dict keys/names) and 
            # access the nested data by reference/key/value pairs in each iterated item
            for record in data_object:
                # Summary of changes made or not made (skipped due to errors)
                summary_title = " "*10 + f" Summary ('{record}'): " + " "*10
                
                file.write("-"*len(summary_title) + "\n") # separating lines                
                file.write(f"Function/mode: '{record}'. Lines scanned: {data_object[record]["lines"]}\n")
                file.write("\nERROR REPORT:\n")
                # iterate over each record's keys & values for the error stats, write all errors in the value
                # (list of strings) out for each error number (key string)
                # If no errors are found, print a "no errors" type message
                if len(data_object[record]["error_stats"].items()) == 0:
                    file.write("(No errors)\n")
                else:
                    for k,v in data_object[record]["error_stats"].items():
                        # Output as <error num>: <error string, error string, ...>
                        file.write(f"{k:>2}: {'\n    '.join(v)}\n")
                    
                file.write("\n")

                file.write(summary_title)
                file.write("\n")
                file.write(f"{data_object[record]["changes"]} replacement(s) made out of"
                          f" {data_object[record]["lines"]} lines.\n")
                file.write(f"{data_object[record]["skipped"]} invalid terms skipped.\n")
                file.write("-"*len(summary_title) + "\n") # separating lines 
                file.write("\n\n")
        else: # Output each record object in JSON style format + a short summary of stats at the end
            for record in data_object:
                # Summary of changes made or not made (skipped due to errors)
                summary_title = "-"*10 + f" Summary ('{record}'): " + "-"*10
                file.write(summary_title)              
                file.write("\n")               
                json.dump(data_object[record], file, indent=2)

                file.write("\n\n")
                file.write(f"{data_object[record]["changes"]} replacement(s) made out of"
                          f" {data_object[record]["lines"]} lines.\n")
                file.write(f"{data_object[record]["skipped"]} invalid terms skipped.\n")
                file.write("-"*len(summary_title) + "\n") # separating lines 
                file.write("\n\n")
            
        file.write("\n")
        
            
def append_log_files(logfile_namepaths, output_dir, logfile_name="logs_all.txt"):
    '''
    Given a list of filepaths/filenames, creates a consolidated single log file
    containing all in the list. Saved in output_dir location.
    
    Returns optional path to the output file.
    '''
    output_namepath = output_dir / logfile_name
    
    # Loop and for each source log file, open output file for appending,
    # then write all lines in source file. Follow by closing source file
    # (with )
    for logfile_path in logfile_namepaths:
        if os.path.exists(logfile_path):
            with open(output_namepath, "a+") as newfile:
                src_file = open(logfile_path, "r")
                for line in src_file:
                    newfile.write(line)
                newfile.write("\n")
                
                src_file.close()
    
    return output_dir / logfile_name


def cleanup_files(dir_path, files: list = None, ext_types: list = None):
    '''
    Given a target directory, deletes specified files and/or types of files
    (based on file extensions supplied).
    
    If neither are specified, deletes all all files in directory.
    '''
    # Deletes files of a given file name
    if files and len(files):
        for file in files:
            if os.path.exists():
                os.remove(dir_path / file)
                
    # Deletes all files of a given extension type
    if ext_types and len(ext_types):
        for ext in ext_types:
            for file_path in glob.glob(dir_path / f"*.{ext}"):
                if os.path.exists(file_path):
                    os.remove(file_path)
                    
    # Deletes all files in directory
    # gets all items in the dir, then checks if each is a file
    # If true, file is removed
    for item in os.listdir(dir_path):
        # for each item in dir, get filepath
        path = os.path.join(dir_path, item)
        
        # Delete if a file (not a dir)
        if os.path.isfile(path):
            os.remove(path)
            print("Deleted:", f"{path}")
            
            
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