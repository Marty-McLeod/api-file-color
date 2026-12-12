# ---------------------------------------------------

# @app.exception_handler(RequestValidationError)
# async def validation_exception_handler(request: Request, exc: RequestValidationError):
#     errors = {}
#     for err in exc.errors():
#         loc = [p for p in err["loc"] if p not in ("body", "query", "path", "header", "cookie")]
#         field = ".".join(str(p) for p in loc) or "__root__"
#         # first error per field wins; keep it simple for the UI
#         errors.setdefault(field, err["msg"])
#     return JSONResponse(
#         status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
#         content={"errors": errors},
#     )


# -----------------------------------------------------

# ==== FASTAPI COURSE EXAMPLE CODE HERE ====
# example DB query in endpoing
# @app.get("/", status_code=status.HTTP_200_OK)
# async def read_all(db: db_dependency):
#     return db.query(Users).all()

# Read a single user record from active Users DB, with explicit HTTP response
# code and only a valid integer
# @app.get("/user/{user_id}", status_code=status.HTTP_200_OK)
# async def read_user(db: db_dependency, user_id: int = Path(gt=0)):
#     user_model = db.query(Users).filter(Users.id == user_id).first()

#     if user_model is not None:
#         return user_model
#     raise HTTPException(status_code=404, detail="No active User record found.")

# POST (create) a single new User record
# @app.post("/user", status_code=status.HTTP_200_OK)
# async def create_user(db: db_dependency, user_request: UserRequest):
#     user_model = Users(**user_request.model_dump())
#     db.add(user_model)
#     db.commit()
    
# PATCH (PUT, update) a single User record
# @app.put("/user/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
# async def update_user(db: db_dependency, 
#                       user_request: UserRequest,
#                       user_id: int = Path(gt=0)):
#     user_model = db.query(Users).filter(Users.id == user_id).first()
#     if user_model is None:
#         raise HTTPException(status_code=404, detail="User not found.")
    
#     user_model.api_key = user_request.api_key
#     user_model.email = user_request.email
#     user_model.auth_level = user_request.auth_level
#     user_model.active = user_request.active
    
#     db.add(user_model)
#     db.commit()



# 
# @app.delete("/user/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
# async def delete_user(db: db_dependency, user_id: int = Path(gt=0)):
#     user_model = db.query(Users).filter(Users.id == user_id).first()
#     if user_model is None:
#         raise HTTPException(status_code=404, detail="User not found.")
    
#     db.query(Users).filter(Users.id == user_id).delete()
#     db.commit()
# ==== END FASTAPI COURSE EXAMPLE CODE ====



# ===========================================================
# ==== Old POST endpoints


# # Accepts a request and body contains a file upload + JSON option parameters
# @app.post("/upload/eval-file")
# async def upload_file_and_options(options: Options, file: UploadFile = File(...)):
#     option_params = options
#     # .... insert code here...
    
#     content = await file.read()
    
#     return {
#         "option_params": {
#                     "hex_rgb": options.hex_rgb,
#                     "hex_hsl": options.hex_hsl,
#                     "lightdark_hex": options.lightdark_hex,
#                     "colorswap_hex": options.colorswap_hex
#         },
#         "file_params": {
#             "name": file.filename,
#             "content": content
#         }
#     }



# Accepts a request with supplied data in the body:
# 1. Stringified JSON structure 'options' containing user options for color functions
# 2. A file containing text w/ color codes to be affected by the functions
# @app.post("/upload/file")
# async def upload_single_file(options_payload: str = Form(...), file: UploadFile = File(...)):
#     """
#     Uploads color task options (JSON object) and a single file.
#     The uploaded file is validated as the correct type and that its content is accessible.
    
#     NOTE!: JSON cannot be sent alongside a file/files in the body as the FastAPI uses the
#     standard HTTP form structure. There are work-arounds, including here where the JSON
#     object is stringified (converted to a single string) on the client side, then sent as
#     form data to be extracted here. 
    
#     The Pydantic model 'Options' is still used to validate data,
#     just that it is no longer immediately done.
#     """
    
#     # As the JSON options data is sent as a string, validate it (parsed) as JSON for the
#     # Pydantic model, Options
#     try:
#         PayloadWrapperListType.model_validate_json(options_payload)
#     except ValidationError as e:
#         raise HTTPException(
#             status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
#             detail=jsonable_encoder(e.errors())
#         )
        
#     options_dict = json.loads(options_payload)
#     # logger.info("options_valid:", str(options_dict))
    
#     # Validate the file sent via the body of the request
#     if file:
#         validation = await doc_validator.validate_file(file)

#         # # Raise/return HTTP error if an error condition exists for the file. validation()
#         # # supplies error messages which are returned to the client/user.
#         if not validation["valid"]:
#             raise HTTPException(
#                 status_code=400,
#                 detail={
#                         "message": f"File validation failed for '{file.filename}'", 
#                         "errors": validation["errors"]
#                         }
#             )

#     # # == Validation has passed ==
#     # # Create unique temp filename to prevent conflicts
#     file_ext = plb.Path(file.filename).suffix # NOTE: Includes '.'!
#     file_prefix = file.filename[:-4]
    
#     # unique_filename = f"{uuid.uuid4()}{file_ext}"
#     temp_filename = f"{file_prefix}{format(random.randrange(9999), "04d")}{file_ext}"
#     output_filename = f"{file_prefix}_output{file_ext}"
        
#     file_path = UPLOAD_DIR / temp_filename
    
#     try:
#         with open(file_path, "wb") as buffer:
#             shutil.copyfileobj(file.file, buffer)
            
#     except Exception as e:
#         raise HTTPException(
#             status_code = 400,
#             detail = f"Failed to save file: {str(e)}"
#         )
        
#     # Call color functions as needed; iterate through options object
#     # & determine tasks needed
#     logfile_path = f"{UPLOAD_DIR}/{file_prefix}_logfile.txt"
    
#     # logger.info("logfile_path:", logfile_path)
#     # logger.info("output_filename:", output_filename)
#     # Calls the top color processing function for the following parameters:
#     # target filename: the original filename received, file_path: current file (source) file location/name,
#     # JSON options object (dictionary), path to create a logfile/name
    
#     file_color_processor(output_filename, file_path, options_dict, logfile_path, white_filename="", black_filename="", color_name_dict=COLOR_NAME_DICT)
    
#     # Delete the source file
#     try:
#         os.remove(file_path)
#     except:
#         raise FileNotFoundError(f"{file_path} was not found.")
        
        
    
#     # return {
#     #     "success": True,
#     #     "original_filename": file.filename,
#     #     "stored_filename": temp_filename,
#     #     "content_type": file.content_type,
#     #     "size": file.size,
#     #     "upload_time": datetime.utcnow().isoformat(),
#     #     "location": str(file_path)
#     # }
    
#     # return FileResponse(
#     #     path=output_filename,
#     #     filename=os.path.basename(output_filename),
#     #     media_type="text/plain"
#     # )