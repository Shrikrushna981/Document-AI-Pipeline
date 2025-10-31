# SQL Queries for Document AI Service Database Storage

# Query to insert request packet into MAIN_REQUEST table
INSERT_REQUEST_QUERY = """
INSERT INTO MAIN_REQUEST (
    TXN_ID, TYPE, TASK, MIMETYPE, SOURCE, CASENO, PAYLOAD_DATA, 
    START_TIME, END_TIME, CREATED_AT, CREATED_BY, UPDATED_AT, UPDATED_BY, APINAME
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

# Query to insert response packet into MAIN_RESPONSE table
INSERT_RESPONSE_QUERY = """
INSERT INTO MAIN_RESPONSE (
    TXN_ID, TYPE, TASK, MIMETYPE, SOURCE, CASENO, PAYLOAD_DATA, 
    START_TIME, END_TIME, CREATED_AT, CREATED_BY, UPDATED_AT, UPDATED_BY, APINAME
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""" 