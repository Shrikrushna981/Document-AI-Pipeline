import os
import json
import logging
from typing import Dict, Any, Optional
import aiofiles
from google.cloud import documentai_v1 as documentai
from google.cloud import storage
from google.oauth2 import service_account

logger = logging.getLogger(__name__)

class EntityExtractionService:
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
    
    async def extract_entities(self, image_path: str, document_type: str, subtype: str, transaction_id: str) -> Dict[str, Any]:
        """
        Extract entities from document using Google Document AI
        """
        try:
            if not self.client:
                raise Exception("Document AI client not initialized")
            
            # Create entity extraction directory
            entity_dir = f"{self.config.logs_directory}/{transaction_id}/entity_extraction"
            os.makedirs(entity_dir, exist_ok=True)
            
            # Get processor ID for document type
            processor_id = self.config.get_processor_id(document_type)
            if not processor_id:
                raise Exception(f"No processor ID found for document type: {document_type}")
            
            # Extract entities using Document AI
            entities = await self._process_with_document_ai(image_path, processor_id)
            
            # Save entity extraction result
            page_name = os.path.basename(image_path).replace('.jpg', '')
            entity_file = f"{entity_dir}/{page_name}_entities.json"
            
            result_data = {
                "page_path": image_path,
                "document_type": document_type,
                "subtype": subtype,
                "processor_id": processor_id,
                "entities": entities["entities"],
                "confidence": entities["confidence"],
                "raw_response": entities.get("raw_response", {})
            }
            
            async with aiofiles.open(entity_file, 'w') as f:
                await f.write(json.dumps(result_data, indent=2))
            
            logger.info(f"Entity extraction completed for {image_path}. Found {len(entities['entities'])} entities")
            
            return result_data
            
        except Exception as e:
            logger.error(f"Error in entity extraction: {str(e)}")
            return {
                "page_path": image_path,
                "document_type": document_type,
                "subtype": subtype,
                "entities": {},
                "confidence": 0.0,
                "error": str(e)
            }
    
    async def _process_with_document_ai(self, image_path: str, processor_id: str) -> Dict[str, Any]:
        """Process document with Google Document AI"""
        try:
            if not self.client:
                raise Exception("Document AI client not initialized")
                
            # Read image file
            with open(image_path, 'rb') as image_file:
                image_content = image_file.read()
                        
            processor_name=f"projects/{self.config.google_cloud_project_id}/locations/{self.config.google_cloud_location}/processors/{processor_id}"

            #log_with_txn(transaction_id,"OCR",f"Using processor:{processor_name}")
            request = documentai.ProcessRequest(
                name=processor_name,
                raw_document=documentai.RawDocument(
                    content=image_content,
                    mime_type='image/jpeg'
                )
            ) 
            # Process document
            result = self.client.process_document(request=request)
            document = result.document
            
            # Extract entities
            entities = {}
            confidence_scores = []
            
            for entity in document.entities:
                entity_type = entity.type_
                entity_text = entity.mention_text
                entity_confidence = entity.confidence
                
                if entity_type not in entities:
                    entities[entity_type] = []
                
                entities[entity_type].append({
                    "text": entity_text,
                    "confidence": entity_confidence,
                    "normalized_value": entity.normalized_value.text if entity.normalized_value else None
                })
                
                confidence_scores.append(entity_confidence)
            
            # Calculate average confidence
            avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
            
            return {
                "entities": entities,
                "confidence": avg_confidence,
                "raw_response": {
                    "text": document.text,
                    "pages": len(document.pages),
                    "total_entities": len(document.entities)
                }
            }
            
        except Exception as e:
            logger.error(f"Document AI processing failed: {str(e)}")
            raise e
    
    def _extract_bounding_poly(self, bounding_poly) -> Optional[Dict]:
        """Extract bounding polygon coordinates"""
        if not bounding_poly:
            return None
        
        vertices = []
        for vertex in bounding_poly.vertices:
            vertices.append({
                "x": vertex.x,
                "y": vertex.y
            })
        
        return {
            "vertices": vertices
        }
    
    async def save_entity_summary(self, transaction_id: str, entity_results: list):
        """Save entity extraction summary for the transaction"""
        try:
            entity_dir = f"{self.config.logs_directory}/{transaction_id}/entity_extraction"
            summary_file = f"{entity_dir}/entity_summary.json"
            
            summary = {
                "total_pages": len(entity_results),
                "document_types": {},
                "entity_types": {},
                "confidence_scores": [],
                "errors": []
            }
            
            for result in entity_results:
                doc_type = result.get("document_type")
                if doc_type:
                    summary["document_types"][doc_type] = summary["document_types"].get(doc_type, 0) + 1
                
                entities = result.get("entities", {})
                for entity_type, entity_list in entities.items():
                    if entity_type not in summary["entity_types"]:
                        summary["entity_types"][entity_type] = 0
                    summary["entity_types"][entity_type] += len(entity_list)
                
                summary["confidence_scores"].append(result.get("confidence", 0.0))
                
                if "error" in result:
                    summary["errors"].append(result["error"])
            
            if summary["confidence_scores"]:
                summary["average_confidence"] = sum(summary["confidence_scores"]) / len(summary["confidence_scores"])
            
            async with aiofiles.open(summary_file, 'w') as f:
                await f.write(json.dumps(summary, indent=2))
                
        except Exception as e:
            logger.error(f"Error saving entity summary: {str(e)}")
    
    def get_entity_mapping(self, document_type: str) -> Dict[str, str]:
        """Get entity mapping for specific document types"""
        entity_mappings = {
            "PAN_CARD": {
                "name": "person_name",
                "pan_number": "pan_number",
                "father_name": "father_name",
                "date_of_birth": "date_of_birth",
                "address": "address"
            },
            "AADHAR_CARD": {
                "name": "person_name",
                "aadhaar_number": "aadhaar_number",
                "date_of_birth": "date_of_birth",
                "address": "address",
                "gender": "gender"
            },
            "DRIVING_LICENSE": {
                "name": "person_name",
                "license_number": "license_number",
                "date_of_birth": "date_of_birth",
                "address": "address",
                "validity": "validity_date",
                "vehicle_classes": "vehicle_classes"
            },
            "PASSPORT": {
                "name": "person_name",
                "passport_number": "passport_number",
                "date_of_birth": "date_of_birth",
                "nationality": "nationality",
                "issue_date": "issue_date",
                "expiry_date": "expiry_date"
            }
        }
        
        return entity_mappings.get(document_type.upper(), {}) 
