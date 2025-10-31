import os
import json
import logging
import requests
from typing import Dict, Any, Optional, Tuple
import aiofiles
from google.cloud import documentai_v1 as documentai
from google.oauth2 import service_account

logger = logging.getLogger(__name__)

def log_with_txn(txn_id: str, stage: str, message: str, level: str = "INFO"):
    """Log message with transaction ID and stage for easy tracing"""
    log_message = f"{{txn_id: {txn_id}}} {{stage: {stage}}} {message}"
    if level.upper() == "ERROR":
        logger.error(log_message)
    elif level.upper() == "WARNING":
        logger.warning(log_message)
    elif level.upper() == "DEBUG":
        logger.debug(log_message)
    else:
        logger.info(log_message)

class OCRService:
    def __init__(self, config):
        self.config = config
        self.client = None
        self._initialize_client()

    def _initialize_client(self):
        """Initialize Google Document AI client with service account credentials"""
        try:
            credentials = service_account.Credentials.from_service_account_file(
                os.path.join(os.path.dirname(__file__), "service_account/key.json")
            )
            self.client = documentai.DocumentProcessorServiceClient(credentials=credentials,client_options = {"api_endpoint":f"{self.config.google_cloud_location}-documentai.googleapis.com"})
            logger.info("Google Document AI client initialized successfully with service account")
        except Exception as e:
            logger.error(f"Failed to initialize Document AI client: {str(e)}")
            self.client = None

    async def extract_text(self, image_path: str, transaction_id: str, source: str = "") -> Dict[str, Any]:
        """
        Extract text from image using Document AI OCR and classify document type
        """
        try:
            log_with_txn(transaction_id, "OCR", f"Starting OCR extraction for: {image_path}")

            # Create OCR directory
            ocr_dir = f"{self.config.logs_directory}/{transaction_id}/ocr"
            try:
                os.makedirs(ocr_dir, exist_ok=True)
                log_with_txn(transaction_id, "OCR", f"Created OCR directory: {ocr_dir}")
            except Exception as e:
                log_with_txn(transaction_id, "OCR", f"Failed to create OCR directory: {str(e)}", "ERROR")
                raise

            # Extract text using Document AI OCR
            try:
                ocr_result = await self._perform_documentai_ocr(image_path, transaction_id)
                log_with_txn(transaction_id, "OCR", f"OCR extraction completed, confidence: {ocr_result.get('confidence', 0.0)}")
            except Exception as e:
                log_with_txn(transaction_id, "OCR", f"OCR extraction failed: {str(e)}", "ERROR")
                raise

            # Classify document type using word list
            try:
                document_type, subtype = self._classify_document_by_words(ocr_result["words"], transaction_id)
                log_with_txn(transaction_id, "OCR", f"Document classification: {document_type}, subtype: {subtype}")

                # Validate document type against source
                if source and document_type and document_type != "OTHER":
                    if not self.config.is_source_valid(source, document_type):
                        log_with_txn(transaction_id, "OCR",f"Document type '{document_type}' not supported by source '{source}', setting as 'OTHER'","WARNING")
                        document_type="OTHER"
                        subtype=None
                    else:
                        log_with_txn(transaction_id, "OCR",f"Document type '{document_type}' validated for source '{source}'")
            except Exception as e:
                log_with_txn(transaction_id, "OCR", f"Document classification failed: {str(e)}", "WARNING")
                document_type, subtype = None, None

            # Save OCR result
            try:
                page_name = os.path.basename(image_path).replace('.jpg', '')
                ocr_file = f"{ocr_dir}/{page_name}_ocr_result.json"

                result_data = {
                    "page_path": image_path,
                    "text": ocr_result["text"],
                    "confidence": ocr_result["confidence"],
                    "document_type": document_type,
                    "subtype": subtype,
                    "words": ocr_result.get("words", []),
                    "lines": ocr_result.get("lines", [])
                }

                async with aiofiles.open(ocr_file, 'w') as f:
                    await f.write(json.dumps(result_data, indent=2))

                log_with_txn(transaction_id, "OCR", f"OCR result saved: {ocr_file}")
            except Exception as e:
                log_with_txn(transaction_id, "OCR", f"Failed to save OCR result: {str(e)}", "WARNING")
                # Continue with result_data even if saving fails

            log_with_txn(transaction_id, "OCR", f"OCR processing completed successfully for {image_path}")

            return result_data

        except Exception as e:
            log_with_txn(transaction_id, "OCR", f"Critical error in OCR service: {str(e)}", "ERROR")
            return {
                "page_path": image_path,
                "text": "",
                "confidence": 0.0,
                "document_type": None,
                "subtype": None,
                "error": str(e)
            }

    async def _perform_documentai_ocr(self, image_path: str, transaction_id: str) -> Dict[str, Any]:
        """Perform OCR using Google Document AI OCR processor"""
        try:
            if not self.client:
                raise Exception("Document AI client not initialized")

            processor_id = self.config.ocr_processor_id
            if not processor_id:
                raise Exception("OCR_PROCESSOR_ID not set in config")

            with open(image_path, 'rb') as image_file:
                image_content = image_file.read()

            processor_name=f"projects/{self.config.google_cloud_project_id}/locations/{self.config.google_cloud_location}/processors/{processor_id}"
            
            log_with_txn(transaction_id,"OCR",f"Using processor:{processor_name}")
            request = documentai.ProcessRequest(
                name=processor_name,
                raw_document=documentai.RawDocument(
                    content=image_content,
                    mime_type='image/jpeg'
                )
            )

            result = self.client.process_document(request=request)
            doc = result.document

            # Extract raw text
            text = doc.text or ""
            # Split into words (simple whitespace split)
            words = text.split()
            # Optionally, extract lines if needed
            lines = [p.layout.text for p in doc.pages for p in getattr(p, 'paragraphs', []) if hasattr(p.layout, 'text')]
            # Confidence: average of all page confidence scores if available
            confidences = [p.confidence for p in doc.pages if hasattr(p, 'confidence')]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

            return {
                "text": text,
                "confidence": avg_confidence,
                "words": words,
                "lines": lines
            }
        except Exception as e:
            log_with_txn(transaction_id, "OCR", f"Document AI OCR failed: {str(e)}", "ERROR")
            raise

    def _classify_document_by_words(self, words: list, transaction_id: str):
        """Classify document type and subtype by matching word list with config keywords using percentage-based approach"""
        try:
            text_lower = " ".join(words).lower()
            # Step 1: Determine main document type based on highest matching percentage
            doc_type_scores = {}
            for doc_type, config in self.config.document_type_keywords.items():
                main_keywords = config["keywords"]
                matches = sum(1 for keyword in main_keywords if keyword in text_lower)
                percentage = (matches / len(main_keywords)) * 100 if main_keywords else 0
                doc_type_scores[doc_type] = percentage
                log_with_txn(transaction_id, "OCR", f"Document type {doc_type} matching percentage: {percentage:.2f}%")
            # Find document type with highest percentage
            if not doc_type_scores:
                log_with_txn(transaction_id, "OCR", "Document classification failed - no document type matches found", "ERROR")
                return None, None
            best_doc_type = max(doc_type_scores, key=lambda x: doc_type_scores[x])
            best_percentage = doc_type_scores[best_doc_type]
            if best_percentage == 0:
                log_with_txn(transaction_id, "OCR", "Document classification failed - no keyword matches found", "ERROR")
                return None, None
            # Apply 50% threshold for document type
            if best_percentage <= 50:
                log_with_txn(transaction_id, "OCR", f"Best document type '{best_doc_type}' only matched {best_percentage:.2f}%, below or equal to threshold. Setting as 'OTHER'.", "WARNING")
                return "OTHER", None
            log_with_txn(transaction_id, "OCR", f"Selected main document type: {best_doc_type} with {best_percentage:.2f}% match")
            # Step 2: Determine sub-document type based on highest matching percentage
            doc_config = self.config.document_type_keywords[best_doc_type]
            subtype_scores = {}
            for subtype, subtype_keywords in doc_config["subtypes"].items():
                matches = sum(1 for keyword in subtype_keywords if keyword in text_lower)
                percentage = (matches / len(subtype_keywords)) * 100 if subtype_keywords else 0
                subtype_scores[subtype] = percentage
                log_with_txn(transaction_id, "OCR", f"Subtype {subtype} matching percentage: {percentage:.2f}%")
            # Find subtype with highest percentage (if any subtypes exist)
            if subtype_scores:
                best_subtype = max(subtype_scores, key=lambda x: subtype_scores[x])
                best_subtype_percentage = subtype_scores[best_subtype]
                if best_subtype_percentage > 0:
                    log_with_txn(transaction_id, "OCR", f"Selected subtype: {best_subtype} with {best_subtype_percentage:.2f}% match")
                    return best_doc_type, best_subtype
                else:
                    log_with_txn(transaction_id, "OCR", f"No subtype matches found for {best_doc_type}, returning main type only")
                    return best_doc_type, None
            else:
                log_with_txn(transaction_id, "OCR", f"No subtypes defined for {best_doc_type}, returning main type only")
                return best_doc_type, None
        except Exception as e:
            log_with_txn(transaction_id, "OCR", f"Error during document classification: {str(e)}", "ERROR")
            return None, None

    def validate_document_for_source(self, document_type: str, source: str) -> bool:
        """Validate if the document type is supported by the source"""
        if not document_type:
            return False
        
        return self.config.is_source_valid(source, document_type)
    
    async def save_ocr_summary(self, transaction_id: str, ocr_results: list):
        """Save OCR summary for the transaction"""
        try:
            ocr_dir = f"{self.config.logs_directory}/{transaction_id}/ocr"
            summary_file = f"{ocr_dir}/ocr_summary.json"
            
            summary = {
                "total_pages": len(ocr_results),
                "document_types": {},
                "confidence_scores": [],
                "errors": []
            }
            
            for result in ocr_results:
                doc_type = result.get("document_type")
                if doc_type:
                    summary["document_types"][doc_type] = summary["document_types"].get(doc_type, 0) + 1
                
                summary["confidence_scores"].append(result.get("confidence", 0.0))
                
                if "error" in result:
                    summary["errors"].append(result["error"])
            
            if summary["confidence_scores"]:
                summary["average_confidence"] = sum(summary["confidence_scores"]) / len(summary["confidence_scores"])
            
            async with aiofiles.open(summary_file, 'w') as f:
                await f.write(json.dumps(summary, indent=2))
                
        except Exception as e:
            logger.error(f"Error saving OCR summary: {str(e)}") 
