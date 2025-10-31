import os
import pyodbc
from dotenv import load_dotenv

# Load environment variables from env

load_dotenv()


# Fetch credentials from environment
MSSQL_SERVER = os.getenv("MSSQL_SERVER")
MSSQL_USERNAME = os.getenv("MSSQL_USERNAME")
MSSQL_PASSWORD = os.getenv("MSSQL_PASSWORD")

def get_connection(database):
   """
   Returns a connection object to the specified MS SQL database.
   """



   try:
       conn_str = (
           f"DRIVER={{ODBC Driver 18 for SQL Server}};"
           f"SERVER={MSSQL_SERVER};"
           f"DATABASE={database};"
           f"UID={MSSQL_USERNAME};"
           f"PWD={MSSQL_PASSWORD};"
           f"Encrypt=yes;"
           f"TrustServerCertificate=yes;"
       )
       print(conn_str)
       conn = pyodbc.connect(conn_str)
       return conn
   except Exception as e:
       print(f"Connection failed: {e}")
       return None

def execute_query(database, query, params=None):
   """
   Executes a SQL query (SELECT/INSERT/UPDATE/DELETE).
   Returns results for SELECT queries and row count for others.
   """
   conn = get_connection(database)
   if not conn:
       return None

   cursor = None
   try:
       cursor = conn.cursor()
       if query.strip().lower().startswith("select"):
           #cursor = conn.cursor(dictionary=True)
           if params:
                cursor.execute(query, params)
           else:
                cursor.execute(query)
           result = cursor.fetchall()
           return result
       else:
           cursor = conn.cursor()
           if params:
                cursor.execute(query, params)
           else:
                cursor.execute(query)
           conn.commit()
           return cursor.rowcount
   except Exception as e:
       print(f"Query execution failed: {e}")
       return None
   finally:
       if cursor:
           cursor.close()
       if conn:
           conn.close()