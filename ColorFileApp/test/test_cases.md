# Test planning for the ColorFile API

## Endpoint test cases:
### GET endpoints

** /messages **

1. HTTP 200 code, check return string

** /activate **

1. Valid & inactive key
2. Same key, upper case
3. < 8, > 8 chars
4. empty key
5. Already active key
6. Non-existent key

** /check-apikey **

1. Valid & active API key
2. same key, upper case
3. < 8 chars, > 8 chars
4. empty key
5. Inactive key
6. Non-existent key


### POST endpoints

** /get-apikey **

1. New email address
2. Existing email address
3. Address > 40 chars
4. address w/ invalid chars
5. Empty email address field

** /upload/options **

1. Full JSON options
2. Reduced JSON
3. JSON w/ duplicate options (different values) & duplicate w/ same values
4. Empty JSON
5. Missing "options" key

** /upload/files **

1. (same test for options JSON)
2. Single text file
3. Single file, invalid type
4. Multiple files
5. Multiple files, duplicate file names
6. (same test for API key(s))

- Check HTTP code
- Check return string?

