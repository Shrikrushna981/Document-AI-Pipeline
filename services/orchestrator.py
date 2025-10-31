import os
import base64
import json
import uuid
import string
import random
from typing import Dict, Any
import aiofiles
from pydantic import BaseModel
from logging_setup import log_with_txn, log_start, log_success, log_failure, orchestrator_logger

class OrchestratorService:
    def __init__(self, config):
        self.config = config
        
    async def process_request(self, request, transaction_id: str) -> Dict[str, Any]:
        """
        Process the initial request:
        1. Validate source
        2. Decode base64 document
        3. Create transaction directory
        4. Save files and request
        """
        try:
            log_with_txn(transaction_id, "ORCHESTRATOR", "Starting request processing")
            
            # Generate unique transaction ID by appending 6-character string
            unique_transaction_id = self._generate_unique_transaction_id(transaction_id)
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Generated unique transaction ID: {unique_transaction_id}")
            
            # Create transaction directory
            transaction_dir = f"{self.config.logs_directory}/{unique_transaction_id}"
            try:
                os.makedirs(transaction_dir, exist_ok=True)
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Created transaction directory: {transaction_dir}")
            except Exception as e:
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Failed to create transaction directory: {str(e)}", "ERROR")
                raise
            
            # Save original request
            try:
                await self._save_request(request, transaction_dir)
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", "Original request saved successfully")
            except Exception as e:
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Failed to save original request: {str(e)}", "ERROR")
                raise
            
            # Validate document type
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Validating document type: {request.docType}")
            if not self._validate_document_type(request.docType):
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Unsupported document type: {request.docType}", "ERROR")
                return {
                    "valid": False,
                    "message": f"Unsupported document type: {request.docType}"
                }
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", "Document type validation passed")
            
            # Decode base64 document
            try:
                file_path = await self._decode_and_save_document(
                    request.documentBlob, 
                    transaction_dir,
                    request.docType,
                    unique_transaction_id
                )
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Document decoded and saved: {file_path}")
            except Exception as e:
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Failed to decode and save document: {str(e)}", "ERROR")
                raise
            
            # Validate source (basic validation - will be enhanced in OCR stage)
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Validating source: {request.source}")
            if not self._validate_source(request.source):
                log_with_txn(unique_transaction_id, "ORCHESTRATOR", f"Invalid source: {request.source}", "ERROR")
                return {
                    "valid": False,
                    "message": f"Invalid source: {request.source}"
                }
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", "Source validation passed")
            
            log_with_txn(unique_transaction_id, "ORCHESTRATOR", "Request processing completed successfully")
            
            return {
                "valid": True,
                "file_path": file_path,
                "transaction_dir": transaction_dir,
                "unique_transaction_id": unique_transaction_id
            }
            
        except Exception as e:
            log_with_txn(transaction_id, "ORCHESTRATOR", f"Critical error in orchestrator: {str(e)}", "ERROR")
            return {
                "valid": False,
                "message": f"Orchestrator error: {str(e)}"
            }
    
    async def _save_request(self, request, transaction_dir: str):
        """Save the original request to transaction directory"""
        try:
            request_file = f"{transaction_dir}/original_request.json"
            request_data = {
                "txnId": request.txnId,
                "docType": request.docType,
                "type": request.type,
                "documentBlob": request.documentBlob[:100] + "..." if len(request.documentBlob) > 100 else request.documentBlob,
                "source": request.source,
                "documentName": request.documentName
            }
            
            async with aiofiles.open(request_file, 'w') as f:
                await f.write(json.dumps(request_data, indent=2))
        except Exception as e:
            raise Exception(f"Failed to save request: {str(e)}")
    
    async def _decode_and_save_document(self, base64_blob: str, transaction_dir: str, doc_type: str, txn_id: str) -> str:
        """Decode base64 document and save to file"""
        try:
            log_with_txn(txn_id, "ORCHESTRATOR", "Starting base64 document decoding")
            
            # Decode base64
            try:
                document_bytes = base64.b64decode(base64_blob)
                log_with_txn(txn_id, "ORCHESTRATOR", f"Base64 decoded successfully, size: {len(document_bytes)} bytes")
            except Exception as e:
                log_with_txn(txn_id, "ORCHESTRATOR", f"Base64 decoding failed: {str(e)}", "ERROR")
                raise Exception(f"Invalid base64 encoding: {str(e)}")
            
            # Use provided document type as file extension
            file_extension = self._normalize_document_type(doc_type)
            file_path = f"{transaction_dir}/original_document{file_extension}"
            
            # Save file
            try:
                async with aiofiles.open(file_path, 'wb') as f:
                    await f.write(document_bytes)
                log_with_txn(txn_id, "ORCHESTRATOR", f"Document saved successfully: {file_path}")
            except Exception as e:
                log_with_txn(txn_id, "ORCHESTRATOR", f"Failed to save document file: {str(e)}", "ERROR")
                raise Exception(f"Failed to save document: {str(e)}")
            
            return file_path
            
        except Exception as e:
            log_with_txn(txn_id, "ORCHESTRATOR", f"Document decoding and saving failed: {str(e)}", "ERROR")
            raise
    
    def _validate_document_type(self, doc_type: str) -> bool:
        """Validate if document type is supported"""
        supported_types = ['.pdf', '.jpeg', '.png', '.tiff', '.jpg']
        normalized_type = self._normalize_document_type(doc_type)
        return normalized_type in supported_types
    
    def _normalize_document_type(self, doc_type: str) -> str:
        """Normalize document type to lowercase with dot prefix"""
        # Remove any existing dot prefix and convert to lowercase
        normalized = doc_type.lower().lstrip('.')
        return f".{normalized}"
    
    def _detect_file_extension(self, document_bytes: bytes) -> str:
        """Detect file extension from document bytes (fallback method)"""
        # Check for PDF
        if document_bytes.startswith(b'%PDF'):
            return '.pdf'
        
        # Check for PNG
        if document_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
            return '.png'
        
        # Check for JPEG
        if document_bytes.startswith(b'\xff\xd8\xff'):
            return '.jpg'
        
        # Check for TIFF
        if document_bytes.startswith(b'II*\x00') or document_bytes.startswith(b'MM\x00*'):
            return '.tiff'
        
        # Default to .bin if unknown
        return '.bin'
    
    def _generate_unique_transaction_id(self, original_txn_id: str) -> str:
        """Generate unique transaction ID by appending 6-character random string"""
        # Generate 6-character random string (alphanumeric)
        random_chars = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        return f"{original_txn_id}--{random_chars}"
    
    def _validate_source(self, source: str) -> bool:
        """Validate if source is supported"""
        supported_sources = list(self.config.source_supporting_docs.keys())
        return source.upper() in supported_sources
    
    async def save_transaction_info(self, transaction_id: str, info: Dict[str, Any]):
        """Save transaction information"""
        try:
            transaction_dir = f"{self.config.logs_directory}/{transaction_id}"
            info_file = f"{transaction_dir}/transaction_info.json"
            
            async with aiofiles.open(info_file, 'w') as f:
                await f.write(json.dumps(info, indent=2))
            
            log_with_txn(transaction_id, "ORCHESTRATOR", "Transaction info saved successfully")
        except Exception as e:
            log_with_txn(transaction_id, "ORCHESTRATOR", f"Failed to save transaction info: {str(e)}", "ERROR")
            raise Exception(f"Failed to save transaction info: {str(e)}") 