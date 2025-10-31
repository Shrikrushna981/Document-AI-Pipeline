import os
import json
from typing import Dict, List
from dotenv import load_dotenv
from logging_setup import log_with_txn, log_start, log_success, log_failure, config_logger

load_dotenv()

class Config:
    def __init__(self):
        try:
            log_start("CONFIG", "INIT", "Starting configuration initialization", "config")
            
            # Google Cloud Configuration
            self.google_cloud_project_id = os.getenv("GOOGLE_CLOUD_PROJECT_ID", "your-project-id")
            self.google_cloud_location = os.getenv("GOOGLE_CLOUD_LOCATION", "us")
            
            # Document AI Processor IDs
            self.processor_ids = {
                "E-DEPOSIT": os.getenv("E_DEPOSIT_PROCESSOR_ID", "your-pan-card-processor-id"),
                "AADHAR_CARD": os.getenv("AADHAR_CARD_PROCESSOR_ID", "your-aadhar-card-processor-id")
            }
            
            self.ocr_processor_id = os.getenv("OCR_PROCESSOR_ID", "your-ocr-processor-id")
            self.processor_ids["OCR"] = self.ocr_processor_id
            

            # Logging Configuration
            self.log_level = os.getenv("LOG_LEVEL", "INFO")
            
            # Source and supporting documents mapping - read from environment variable
            source_supporting_docs_str = os.getenv("SOURCE_SUPPORTING_DOCS", "{}")
            try:
                self.source_supporting_docs = json.loads(source_supporting_docs_str)
                log_success("CONFIG", "SOURCE_DOCS", f"Loaded source supporting docs: {len(self.source_supporting_docs)} sources", "config")
            except json.JSONDecodeError as e:
                log_failure("CONFIG", "SOURCE_DOCS", f"Failed to parse SOURCE_SUPPORTING_DOCS: {str(e)}", "config")

            # Document type keywords for classification - read from environment variable
            document_type_keywords_str = os.getenv("DOCUMENT_TYPE_KEYWORDS", "{}")
            try:
                self.document_type_keywords = json.loads(document_type_keywords_str)
                log_success("CONFIG", "DOC_TYPE_KEYWORDS", f"Loaded document type keywords: {len(self.document_type_keywords)} document types", "config")
            except json.JSONDecodeError as e:
                log_failure("CONFIG", "DOC_TYPE_KEYWORDS", f"Failed to parse DOCUMENT_TYPE_KEYWORDS: {str(e)}", "config")
                
            # OCR response field mapping - read from environment variable
            ocr_text_fields_str = os.getenv("OCR_TEXT_FIELDS", "{}")
            try:
                self.ocr_text_fields = json.loads(ocr_text_fields_str)
                log_success("CONFIG", "OCR_FIELDS", f"Loaded OCR text fields: {len(self.ocr_text_fields)} fields", "config")
            except json.JSONDecodeError as e:
                log_failure("CONFIG", "OCR_FIELDS", f"Failed to parse OCR_TEXT_FIELDS: {str(e)}", "config")
                # Fallback to default configuration
            
            # Supported file formats - read from environment variable
            supported_formats_str = os.getenv("SUPPORTED_FORMATS", "{}")
            try:
                self.supported_formats = json.loads(supported_formats_str)
                log_success("CONFIG", "SUPPORTED_FORMATS", f"Loaded supported formats: {len(self.supported_formats)} categories", "config")
            except json.JSONDecodeError as e:
                log_failure("CONFIG", "SUPPORTED_FORMATS", f"Failed to parse SUPPORTED_FORMATS: {str(e)}", "config")
                # Fallback to default configuration
                self.supported_formats = {
                    "images": [".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"],
                    "documents": [".pdf", ".tiff", ".tif"]
                }
            
            # Entity mapping for document types - read from environment variable
            entity_mapping_str = os.getenv("ENTITY_MAPPING", "{}")
            try:
                self.entity_mapping = json.loads(entity_mapping_str)
                log_success("CONFIG", "ENTITY_MAPPING", f"Loaded entity mapping: {len(self.entity_mapping)} document types", "config")
            except json.JSONDecodeError as e:
                log_failure("CONFIG", "ENTITY_MAPPING", f"Failed to parse ENTITY_MAPPING: {str(e)}", "config")
                    
            # File paths - read from environment variables
            logs_dir = os.getenv("LOGS_DIRECTORY", "logs")
            temp_dir = os.getenv("TEMP_DIRECTORY", "temp")
            self.logs_directory = os.path.abspath(logs_dir)
            self.temp_directory = os.path.abspath(temp_dir)
            
            log_success("CONFIG", "PATHS", f"Logs directory: {self.logs_directory}, Temp directory: {self.temp_directory}", "config")
            log_success("CONFIG", "INIT", "Configuration initialization completed successfully", "config")
            
        except Exception as e:
            log_failure("CONFIG", "INIT", f"Failed to initialize configuration: {str(e)}", "config")
            raise
    
    def get_processor_id(self, document_type: str) -> str:
        """Get processor ID for a given document type"""
        try:
            processor_id = self.processor_ids.get(document_type.upper(), "")
            log_success("CONFIG", "GET_PROCESSOR", f"Retrieved processor ID for {document_type}: {processor_id}", "config")
            return processor_id
        except Exception as e:
            log_failure("CONFIG", "GET_PROCESSOR", f"Error getting processor ID for {document_type}: {str(e)}", "config")
            return ""
    
    def is_source_valid(self, source: str, document_type: str) -> bool:
        """Check if source supports the given document type"""
        try:
            supported_docs = self.source_supporting_docs.get(source.upper(), [])
            is_valid = document_type.upper() in supported_docs
            log_success("CONFIG", "SOURCE_VALIDATION", f"Source {source} validation for {document_type}: {is_valid}", "config")
            return is_valid
        except Exception as e:
            log_failure("CONFIG", "SOURCE_VALIDATION", f"Error validating source {source} for {document_type}: {str(e)}", "config")
            return False
        
    def get_supported_formats(self) -> Dict[str, List[str]]:
        """Get all supported file formats"""
        try:
            log_success("CONFIG", "GET_FORMATS", f"Retrieved {len(self.supported_formats)} format categories", "config")
            return self.supported_formats
        except Exception as e:
            log_failure("CONFIG", "GET_FORMATS", f"Error getting supported formats: {str(e)}", "config")
            return {}
    
    def get_entity_mapping(self, document_type: str) -> Dict[str, str]:
        """Get entity mapping for specific document types"""
        try:
            entity_mapping = self.entity_mapping.get(document_type.upper(), {})
            log_success("CONFIG", "GET_ENTITY_MAPPING", f"Retrieved entity mapping for {document_type}: {len(entity_mapping)} fields", "config")
            return entity_mapping
        except Exception as e:
            log_failure("CONFIG", "GET_ENTITY_MAPPING", f"Error getting entity mapping for {document_type}: {str(e)}", "config")
            return {} 
