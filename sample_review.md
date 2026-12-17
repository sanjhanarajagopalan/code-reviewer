# Code Review Report

## examples\bad_code.py

**Score:** 3/10

The code contains serious security vulnerabilities including SQL injection and a hardcoded password, as well as a potential zero-division bug.

### 1. [CRITICAL] SQL Injection vulnerability
- Category: security
- Where: line 6

Concatenating user input directly into the SQL query string allows attackers to manipulate the query and access or destroy the database.

**Suggested fix:** Use parameterized queries instead, e.g., cur.execute("SELECT * FROM users WHERE name = ?", (name,))

### 2. [HIGH] Potential ZeroDivisionError
- Category: bug
- Where: line 13

If an empty list is passed to the average function, len(nums) will be 0, causing a ZeroDivisionError.

**Suggested fix:** Check if the list is empty before dividing, or handle the exception appropriately.

### 3. [HIGH] Hardcoded password
- Category: security
- Where: line 15

Storing passwords in plain text within the source code is a major security risk.

**Suggested fix:** Retrieve sensitive credentials from environment variables or a secure configuration manager.
