import os
import json
from datetime import datetime
from typing import Dict, Any
from db import execute_query
from queries import INSERT_REQUEST_QUERY, INSERT_RESPONSE_QUERY
from logging_setup import log_with_txn, log_start, log_success, log_failure, db_logger

class DatabaseLogger:
    def __init__(self, config):
        self.config = config
        self.database = os.getenv("MSSQL_DATABASE", "your_database_name")
        self.created_by = os.getenv("CREATED_BY", "DocumentAI")
        self.updated_by = os.getenv("UPDATED_BY", "DocumentAI")
        
    def _get_current_timestamp(self) -> datetime:
        """Get current timestamp as datetime object"""
        return datetime.now()
    
    def _get_current_time(self) -> str:
        """Get current time in the required format (HH:MM:SS)"""
        return datetime.now().strftime("%H:%M:%S")
    
    async def store_request_packet(self, txn_id: str, request_data: Dict[str, Any], start_time: str) -> bool:
        """
        Store request packet in MAIN_REQUEST table
        
        Args:
            txn_id: Transaction ID
            request_data: Request data dictionary
            start_time: Start time in HH:MM:SS format
            
        Returns:
            bool: True if stored successfully, False otherwise
        """
        try:
            log_start(txn_id, "DB_STORE", "Storing request packet in database", "db_logger")
            
            # Convert time string to datetime object
            current_date = datetime.now().date()
            start_datetime = datetime.strptime(start_time, "%H:%M:%S").replace(
                year=current_date.year, 
                month=current_date.month, 
                day=current_date.day
            )
            
            # Prepare parameters for database insertion
            params = (
                txn_id,                                    # TXN_ID
                request_data.get('type', 'sync'),          # TYPE
                'DOCUMENT_AI_PROCESSING',                  # TASK
                'application/json',                        # MIMETYPE
                request_data.get('source', ''),            # SOURCE
                request_data.get('caseNo', ''),            # CASENO
                json.dumps(request_data),                  # PAYLOAD_DATA
                start_datetime,                            # START_TIME
                start_datetime,                            # END_TIME (same as start for request)
                self._get_current_timestamp(),             # CREATED_AT
                self.created_by,                           # CREATED_BY
                self._get_current_timestamp(),             # UPDATED_AT
                self.updated_by,                           # UPDATED_BY
                '/process-document'                        # APINAME
            )
            
            # Execute the insert query
            result = execute_query(self.database, INSERT_REQUEST_QUERY, params)
            
            if result is not None:
                log_success(txn_id, "DB_STORE", f"Request packet stored successfully, rows affected: {result}", "db_logger")
                return True
            else:
                log_failure(txn_id, "DB_STORE", "Failed to store request packet in database", "db_logger")
                return False
                
        except Exception as e:
            log_failure(txn_id, "DB_STORE", f"Error storing request packet in database: {str(e)}", "db_logger")
            return False
    
    async def store_response_packet(self, txn_id: str, response_data: Dict[str, Any], 
                                   start_time: str, end_time: str) -> bool:
        """
        Store response packet in MAIN_RESPONSE table
        
        Args:
            txn_id: Transaction ID
            response_data: Response data dictionary
            start_time: Start time in HH:MM:SS format
            end_time: End time in HH:MM:SS format
            
        Returns:
            bool: True if stored successfully, False otherwise
        """
        try:
            log_start(txn_id, "DB_STORE", "Storing response packet in database", "db_logger")
            
            # Convert time strings to datetime objects
            current_date = datetime.now().date()
            start_datetime = datetime.strptime(start_time, "%H:%M:%S").replace(
                year=current_date.year, 
                month=current_date.month, 
                day=current_date.day
            )
            end_datetime = datetime.strptime(end_time, "%H:%M:%S").replace(
                year=current_date.year, 
                month=current_date.month, 
                day=current_date.day
            )
            
            # Prepare parameters for database insertion
            params = (
                txn_id,                                    # TXN_ID
                'sync',                                    # TYPE
                'DOCUMENT_AI_PROCESSING',                  # TASK
                'application/json',                        # MIMETYPE
                response_data.get('source', ''),           # SOURCE
                response_data.get('caseNo', ''),           # CASENO
                json.dumps(response_data),                 # PAYLOAD_DATA
                start_datetime,                            # START_TIME
                end_datetime,                              # END_TIME
                self._get_current_timestamp(),             # CREATED_AT
                self.created_by,                           # CREATED_BY
                self._get_current_timestamp(),             # UPDATED_AT
                self.updated_by,                           # UPDATED_BY
                '/process-document'                        # APINAME
            )
            
            # Execute the insert query
            result = execute_query(self.database, INSERT_RESPONSE_QUERY, params)
            
            if result is not None:
                log_success(txn_id, "DB_STORE", f"Response packet stored successfully, rows affected: {result}", "db_logger")
                return True
            else:
                log_failure(txn_id, "DB_STORE", "Failed to store response packet in database", "db_logger")
                return False
                
        except Exception as e:
            log_failure(txn_id, "DB_STORE", f"Error storing response packet in database: {str(e)}", "db_logger")
            return False 