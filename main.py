import os
import uuid
import base64
import json
from datetime import datetime
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import aiofiles
from dotenv import load_dotenv

from services.orchestrator import OrchestratorService
from services.preprocessing import PreprocessingService
from services.ocr import OCRService
from services.entity_extraction import EntityExtractionService
from services.post_processing import PostProcessingService
from services.response_builder import ResponseBuilderService
from services.db_logger import DatabaseLogger
from config.config import Config
from logging_setup import log_with_txn, log_start, log_success, log_failure, main_logger

# Load environment variables
load_dotenv()

app = FastAPI(title="Document AI Service", version="1.0.0")

# Global variables for services
config = None
orchestrator = None
preprocessing = None
ocr_service = None
entity_extraction = None
post_processing = None
response_builder = None
db_logger = None

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global config, orchestrator, preprocessing, ocr_service, entity_extraction, post_processing, response_builder, db_logger
    
    try:
        log_start("STARTUP", "INITIALIZATION", "Starting Document AI Service initialization")
        
        # Initialize configuration
        config = Config()
        log_success("STARTUP", "CONFIG", "Configuration loaded successfully")
        
        # Initialize services
        orchestrator = OrchestratorService(config)
        preprocessing = PreprocessingService(config)
        ocr_service = OCRService(config)
        entity_extraction = EntityExtractionService(config)
        post_processing = PostProcessingService(config)
        response_builder = ResponseBuilderService(config)
        db_logger = DatabaseLogger(config)
        
        log_success("STARTUP", "INITIALIZATION", "Document AI Service initialized successfully")
        
    except Exception as e:
        log_failure("STARTUP", "INITIALIZATION", f"Failed to initialize services: {str(e)}")
        raise

class DocumentRequest(BaseModel):
    txnId: str
    docType: str  # .pdf, .jpeg, .png, .tiff, .jpg (case insensitive)
    type: str = "sync"
    documentBlob: str  # Base64 encoded document
    source: str
    documentName: str
    caseNo: Optional[str] = ""
    documentId: Optional[str] = ""

class DocumentResponse(BaseModel):
    caseNo: str = ""
    caseProcessingRemarks: str = ""
    caseProcessingStatus: bool = False
    documentBlob: str = ""
    documentId: str = ""
    documentName: str = ""
    errorMessage: str = ""
    results: List[Dict] = []
    statusCode: int = 200
    txnId: str = ""

@app.post("/api/documentai", response_model=DocumentResponse)
async def process_document(request: DocumentRequest, background_tasks: BackgroundTasks):
    """
    Main endpoint to process documents through the complete pipeline
    """
    transaction_id = request.txnId or str(uuid.uuid4())
    start_time = datetime.now().strftime("%H:%M:%S")
    
    try:
        log_start(transaction_id, "MAIN", "Starting document processing pipeline")
        
        # Store request packet in database
        try:
            request_data = {
                'txnId': request.txnId,
                'docType': request.docType,
                'type': request.type,
                'documentBlob': request.documentBlob,
                'source': request.source,
                'documentName': request.documentName,
                'caseNo': request.caseNo,
                'documentId': request.documentId
            }
            if db_logger:
                await db_logger.store_request_packet(transaction_id, request_data, start_time)
                log_success(transaction_id, "DB_STORE", "Request packet stored in database successfully")
        except Exception as e:
            log_failure(transaction_id, "DB_STORE", f"Failed to store request packet in database: {str(e)}")
        
        # 1. Orchestrator - Validate and save initial request
        log_with_txn(transaction_id, "ORCHESTRATOR", "Starting orchestrator validation")
        if not orchestrator:
            raise Exception("Orchestrator service not initialized")
        orchestrator_result = await orchestrator.process_request(request, transaction_id)
        
        if not orchestrator_result["valid"]:
            log_with_txn(transaction_id, "ORCHESTRATOR", f"Validation failed: {orchestrator_result['message']}", "ERROR")
            
            # Prepare error response
            end_time = datetime.now().strftime("%H:%M:%S")
            error_response = DocumentResponse(
                caseNo=request.caseNo or "",
                caseProcessingRemarks="Document processing failed",
                caseProcessingStatus=False,
                documentBlob="",
                documentId=request.documentId or "",
                documentName=request.documentName,
                errorMessage=orchestrator_result["message"],
                results=[],
                statusCode=400,
                txnId=transaction_id
            )
            
            # Store error response packet in database
            try:
                response_data = {
                    'caseNo': error_response.caseNo,
                    'caseProcessingRemarks': error_response.caseProcessingRemarks,
                    'caseProcessingStatus': error_response.caseProcessingStatus,
                    'documentBlob': error_response.documentBlob,
                    'documentId': error_response.documentId,
                    'documentName': error_response.documentName,
                    'errorMessage': error_response.errorMessage,
                    'results': error_response.results,
                    'statusCode': error_response.statusCode,
                    'txnId': error_response.txnId,
                    'source': request.source
                }
                if db_logger:
                    await db_logger.store_response_packet(transaction_id, response_data, start_time, end_time)
                    log_with_txn(transaction_id, "DB_STORE", "Error response packet stored in database successfully")
            except Exception as e:
                log_with_txn(transaction_id, "DB_STORE", f"Failed to store error response packet in database: {str(e)}", "ERROR")
            
            return error_response
        
        # Use unique transaction ID for all subsequent processing
        unique_transaction_id = orchestrator_result["unique_transaction_id"]
        log_with_txn(unique_transaction_id, "ORCHESTRATOR", "Validation successful, proceeding to preprocessing")
        
        # 2. Preprocessing - Convert and split documents
        log_with_txn(unique_transaction_id, "PREPROCESSING", "Starting document preprocessing")
        if not preprocessing:
            raise Exception("Preprocessing service not initialized")
        preprocessing_result = await preprocessing.process_document(
            orchestrator_result["file_path"], 
            unique_transaction_id
        )
        log_with_txn(unique_transaction_id, "PREPROCESSING", f"Preprocessing completed, {len(preprocessing_result['page_paths'])} pages generated")
        
        # 3. OCR - Extract text from each page
        log_with_txn(unique_transaction_id, "OCR", "Starting OCR processing")
        if not ocr_service:
            raise Exception("OCR service not initialized")
        ocr_results = []
        for i, page_path in enumerate(preprocessing_result["page_paths"]):
            log_with_txn(unique_transaction_id, "OCR", f"Processing page {i+1}/{len(preprocessing_result['page_paths'])}")
            try:
                ocr_result = await ocr_service.extract_text(page_path, unique_transaction_id,request.source)
                ocr_results.append(ocr_result)
                log_with_txn(unique_transaction_id, "OCR", f"Page {i+1} OCR completed successfully")
            except Exception as e:
                log_with_txn(unique_transaction_id, "OCR", f"Page {i+1} OCR failed: {str(e)}", "ERROR")
                ocr_results.append({
                    "page_path": page_path,
                    "text": "",
                    "confidence": 0.0,
                    "document_type": None,
                    "subtype": None,
                    "error": str(e)
                })
        
        # 4. Entity Extraction - Extract entities using Document AI
        log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", "Starting entity extraction")
        if not entity_extraction:
            raise Exception("Entity extraction service not initialized")
        entity_results = []
        for i, ocr_result in enumerate(ocr_results):
            doc_type = ocr_result.get("document_type")
            subtype = ocr_result.get("subtype")
            # Skip entity extraction for OTHER document type
            if doc_type=="OTHER":
                log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", f"Page {i+1} skipped - document type OTHER")
                entity_results.append({
                    "page_path":ocr_result["page_path"],
                    "entities":{},
                    "confidence": 0.0,
                    "error":"Document type not supported by source"
                })
            elif doc_type and subtype:
                log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", f"Extracting entities for page {i+1}")
                try:
                    entity_result = await entity_extraction.extract_entities(
                        ocr_result["page_path"],
                        doc_type,
                        subtype,
                        unique_transaction_id
                    )
                    entity_results.append(entity_result)
                    log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", f"Page {i+1} entity extraction completed")
                except Exception as e:
                    log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", f"Page {i+1} entity extraction failed: {str(e)}", "ERROR")
                    entity_results.append({
                        "page_path": ocr_result["page_path"],
                        "entities": {},
                        "confidence": 0.0,
                        "error": str(e)
                    })
            else:
                log_with_txn(unique_transaction_id, "ENTITY_EXTRACTION", f"Page {i+1} skipped - document type not identified")
                entity_results.append({
                    "page_path": ocr_result["page_path"],
                    "entities": {},
                    "confidence": 0.0,
                    "error": "Document type not identified"
                })
        
        # 5. Post Processing - Apply custom processing to entities
        log_with_txn(unique_transaction_id, "POST_PROCESSING", "Starting entity post-processing")
        if not post_processing:
            raise Exception("Post-processing service not initialized")
        processed_entity_results = await post_processing.process_entities(entity_results, unique_transaction_id)
        log_with_txn(unique_transaction_id, "POST_PROCESSING", "Entity post-processing completed")
        
        # 6. Response Builder - Build final response
        log_with_txn(unique_transaction_id, "RESPONSE_BUILDER", "Building final response")
        if not response_builder:
            raise Exception("Response builder service not initialized")
        final_response = response_builder.build_response(
            unique_transaction_id,
            ocr_results,
            processed_entity_results,
            request.source,
            request
        )
        log_with_txn(unique_transaction_id, "RESPONSE_BUILDER", "Response built successfully")
        
        log_with_txn(unique_transaction_id, "MAIN", "Document processing pipeline completed successfully")
        
        # Prepare final response
        end_time = datetime.now().strftime("%H:%M:%S")
        final_response_obj = DocumentResponse(
            caseNo=request.caseNo or "",
            caseProcessingRemarks="Document processed successfully",
            caseProcessingStatus=True,
            documentBlob="",
            documentId=request.documentId or "",
            documentName=request.documentName,
            errorMessage="",
            results=final_response["results"],
            statusCode=200,
            txnId=unique_transaction_id
        )
        
        # Store response packet in database
        try:
            response_data = {
                'caseNo': final_response_obj.caseNo,
                'caseProcessingRemarks': final_response_obj.caseProcessingRemarks,
                'caseProcessingStatus': final_response_obj.caseProcessingStatus,
                'documentBlob': final_response_obj.documentBlob,
                'documentId': final_response_obj.documentId,
                'documentName': final_response_obj.documentName,
                'errorMessage': final_response_obj.errorMessage,
                'results': final_response_obj.results,
                'statusCode': final_response_obj.statusCode,
                'txnId': final_response_obj.txnId,
                'source': request.source
            }
            if db_logger:
                await db_logger.store_response_packet(unique_transaction_id, response_data, start_time, end_time)
                log_with_txn(unique_transaction_id, "DB_STORE", "Response packet stored in database successfully")
        except Exception as e:
            log_with_txn(unique_transaction_id, "DB_STORE", f"Failed to store response packet in database: {str(e)}", "ERROR")
        
        return final_response_obj
        
    except Exception as e:
        log_with_txn(transaction_id, "MAIN", f"Critical error in document processing: {str(e)}", "ERROR")
        
        # Prepare critical error response
        end_time = datetime.now().strftime("%H:%M:%S")
        critical_error_response = DocumentResponse(
            caseNo=request.caseNo or "",
            caseProcessingRemarks="Document processing failed",
            caseProcessingStatus=False,
            documentBlob="",
            documentId=request.documentId or "",
            documentName=request.documentName,
            errorMessage=f"Internal server error: {str(e)}",
            results=[],
            statusCode=500,
            txnId=transaction_id
        )
        
        # Store critical error response packet in database
        try:
            response_data = {
                'caseNo': critical_error_response.caseNo,
                'caseProcessingRemarks': critical_error_response.caseProcessingRemarks,
                'caseProcessingStatus': critical_error_response.caseProcessingStatus,
                'documentBlob': critical_error_response.documentBlob,
                'documentId': critical_error_response.documentId,
                'documentName': critical_error_response.documentName,
                'errorMessage': critical_error_response.errorMessage,
                'results': critical_error_response.results,
                'statusCode': critical_error_response.statusCode,
                'txnId': critical_error_response.txnId,
                'source': request.source
            }
            if db_logger:
                await db_logger.store_response_packet(transaction_id, response_data, start_time, end_time)
                log_with_txn(transaction_id, "DB_STORE", "Critical error response packet stored in database successfully")
        except Exception as db_error:
            log_with_txn(transaction_id, "DB_STORE", f"Failed to store critical error response packet in database: {str(db_error)}", "ERROR")
        
        return critical_error_response

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        log_with_txn("HEALTH", "HEALTH_CHECK", "Health check requested")
        return {"status": "healthy", "service": "Document AI Service"}
    except Exception as e:
        log_with_txn("HEALTH", "HEALTH_CHECK", f"Health check failed: {str(e)}", "ERROR")
        raise HTTPException(status_code=500, detail="Service unhealthy")

@app.get("/transaction/{transaction_id}")
async def get_transaction_status(transaction_id: str):
    """Get status of a specific transaction"""
    try:
        log_with_txn(transaction_id, "TRANSACTION_STATUS", "Transaction status requested")
        
        transaction_dir = f"logs/{transaction_id}"
        if not os.path.exists(transaction_dir):
            log_with_txn(transaction_id, "TRANSACTION_STATUS", "Transaction directory not found", "WARNING")
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        # Read transaction info
        info_file = f"{transaction_dir}/transaction_info.json"
        if os.path.exists(info_file):
            async with aiofiles.open(info_file, 'r') as f:
                content = await f.read()
                result = json.loads(content)
                log_with_txn(transaction_id, "TRANSACTION_STATUS", "Transaction info retrieved successfully")
                return result
        
        log_with_txn(transaction_id, "TRANSACTION_STATUS", "Transaction info file not found, returning processing status")
        return {"transactionId": transaction_id, "status": "processing"}
        
    except HTTPException:
        raise
    except Exception as e:
        log_with_txn(transaction_id, "TRANSACTION_STATUS", f"Error getting transaction status: {str(e)}", "ERROR")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8442) 
